"""Convert an approved layout (plus furniture / light positions) into a Three.js scene description.

Walls are extruded from the shared room edges with real openings: doors get a lintel, windows get
a sill, a lintel and a glass pane. All dimensions in metres; plan (x, y) maps to Three.js (x, -z).
"""
from __future__ import annotations

from design_core.models import Layout

WALL_H, DOOR_H, SILL, WIN_TOP = 2.8, 2.1, 0.9, 2.1
T_EXT, T_INT = 0.23, 0.12
ROOM_COLORS = {"living": "#F6E7C8", "kitchen": "#FBD9C9", "bedroom": "#D6E6F5", "bathroom": "#CFE8E3",
               "hall": "#E9E9E9"}


def _merge(ivs, eps=1e-6):
    out = []
    for a, b in sorted(ivs):
        if out and a <= out[-1][1] + eps:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _wall_pieces(layout: Layout):
    req = layout.req
    ex0, ey0, ex1, ey1 = req.envelope_bounds
    lines: dict[tuple, list] = {}
    for poly in layout.polygons.values():
        c = list(poly.exterior.coords)
        for (x0, y0), (x1, y1) in zip(c, c[1:]):
            if abs(x0 - x1) < 1e-9:
                lines.setdefault(("v", round(x0, 4)), []).append((min(y0, y1), max(y0, y1)))
            elif abs(y0 - y1) < 1e-9:
                lines.setdefault(("h", round(y0, 4)), []).append((min(x0, x1), max(x0, x1)))
    openings: dict[tuple, list] = {}
    for d in layout.doors:
        _add_opening(openings, d.p0, d.p1, "door")
    for w in layout.windows:
        _add_opening(openings, w.p0, w.p1, "window")

    pieces, glass = [], []

    def add(key, a, b, z0, z1, t):
        if b - a < 1e-4 or z1 - z0 < 1e-4:
            return
        o, c = key
        if o == "v":
            pieces.append({"x0": c, "y0": a, "x1": c, "y1": b, "z0": z0, "z1": z1, "t": t})
        else:
            pieces.append({"x0": a, "y0": c, "x1": b, "y1": c, "z0": z0, "z1": z1, "t": t})

    for key, ivs in lines.items():
        o, c = key
        exterior = (o == "v" and (abs(c - ex0) < 1e-3 or abs(c - ex1) < 1e-3)) or \
                   (o == "h" and (abs(c - ey0) < 1e-3 or abs(c - ey1) < 1e-3))
        t = T_EXT if exterior else T_INT
        for a, b in _merge(ivs):
            ops = sorted((max(a, o0), min(b, o1), kind) for o0, o1, kind in openings.get(key, [])
                         if o1 > a and o0 < b)
            cur = a
            for o0, o1, kind in ops:
                add(key, cur, o0, 0, WALL_H, t)
                if kind == "door":
                    add(key, o0, o1, DOOR_H, WALL_H, t)
                else:
                    add(key, o0, o1, 0, SILL, t)
                    add(key, o0, o1, WIN_TOP, WALL_H, t)
                    if o == "v":
                        glass.append({"x0": c, "y0": o0, "x1": c, "y1": o1, "z0": SILL, "z1": WIN_TOP})
                    else:
                        glass.append({"x0": o0, "y0": c, "x1": o1, "y1": c, "z0": SILL, "z1": WIN_TOP})
                cur = o1
            add(key, cur, b, 0, WALL_H, t)
    return pieces, glass


def _add_opening(store, p0, p1, kind):
    if abs(p0[0] - p1[0]) < 1e-6:
        store.setdefault(("v", round(p0[0], 4)), []).append((min(p0[1], p1[1]), max(p0[1], p1[1]), kind))
    elif abs(p0[1] - p1[1]) < 1e-6:
        store.setdefault(("h", round(p0[1], 4)), []).append((min(p0[0], p1[0]), max(p0[0], p1[0]), kind))


def build_scene(layout: Layout, sheets: dict | None = None) -> dict:
    req = layout.req
    walls, glass = _wall_pieces(layout)
    scene = {
        "plot": {"w": req.plot_width, "d": req.plot_depth},
        "wall_height": WALL_H,
        "floors": [{"id": rid, "name": req.room(rid).name, "type": req.room(rid).type,
                    "color": ROOM_COLORS[req.room(rid).type],
                    "polygon": [[round(x, 4), round(y, 4)] for x, y in p.exterior.coords][:-1],
                    "cx": round(p.centroid.x, 3), "cy": round(p.centroid.y, 3)}
                   for rid, p in layout.polygons.items()],
        "walls": walls, "glass": glass, "furniture": [], "lights": [],
        "doors": [{"x": (d.p0[0] + d.p1[0]) / 2, "y": (d.p0[1] + d.p1[1]) / 2, "kind": d.kind} for d in layout.doors],
    }
    if sheets:
        for it in sheets["furniture"].items:
            x0, y0, x1, y1 = it.geom.bounds
            scene["furniture"].append({"type": it.meta["type"], "x0": round(x0, 3), "y0": round(y0, 3),
                                       "x1": round(x1, 3), "y1": round(y1, 3), "h": it.meta["height"],
                                       "color": it.color})
        for it in sheets["lighting"].items:
            if it.r > 0.01:
                scene["lights"].append({"x": round(it.geom.x, 3), "y": round(it.geom.y, 3), "z": 2.75})
    return scene
