"""Conceptual technical sheets derived from the canonical layout.

Furniture, lighting, reflected ceiling, electrical, HVAC, plumbing, fire-safety and CCTV
sheets are all computed from the same Layout, so a change to the layout propagates to every
sheet. Placement is rule-based and INDICATIVE ONLY: no load, flow, illuminance, sizing or
code-compliance calculation is performed.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import networkx as nx
import numpy as np
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import nearest_points, unary_union

from design_core.models import Layout
from geometry.ops import common_edges
from spatial_graph.graph import door_graph

NOTE = ("CONCEPTUAL ONLY - not for construction. Requires review and approval by qualified "
        "professionals and checks against applicable local codes.")


@dataclass
class Item:
    layer: str
    geom: object            # shapely geometry (Polygon, Point or LineString)
    kind: str               # "rect" | "point" | "line" | "wedge"
    color: str = "#000000"
    legend: str = ""
    label: str = ""
    r: float = 0.12         # radius for points
    dashed: bool = False
    meta: dict = field(default_factory=dict)


@dataclass
class Sheet:
    name: str
    title: str
    items: list[Item] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    stats: dict = field(default_factory=dict)


SHEET_TITLES = {
    "furniture": "Furniture Layout", "lighting": "Lighting Layout", "rcp": "Reflected Ceiling Plan",
    "electrical": "Electrical Socket and Board Plan", "hvac": "HVAC Layout", "plumbing": "Plumbing Layout",
    "fire": "Fire-Safety Plan", "cctv": "CCTV / Security Coverage Plan",
}


# ----------------------------------------------------------------------------- helpers
def _unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 0 else v


def door_normal(layout: Layout, d, rid: str):
    """Unit vector perpendicular to the door, pointing into room `rid`."""
    p0, p1 = np.array(d.p0), np.array(d.p1)
    along = _unit(p1 - p0)
    n = np.array([-along[1], along[0]])
    mid = (p0 + p1) / 2
    if not layout.polygons[rid].contains(Point(*(mid + n * 0.2))):
        n = -n
    return along, n


def door_zone(layout: Layout, d, rid: str) -> Polygon:
    p0, p1 = np.array(d.p0), np.array(d.p1)
    _, n = door_normal(layout, d, rid)
    w = d.width
    return Polygon([p0, p1, p1 + n * w, p0 + n * w])


def room_doors(layout: Layout, rid: str):
    return [d for d in layout.doors if rid in (d.a, d.b)]


def room_zones(layout: Layout, rid: str) -> list[Polygon]:
    return [door_zone(layout, d, rid) for d in room_doors(layout, rid)]


def room_windows(layout: Layout, rid: str):
    return [w for w in layout.windows if w.room == rid]


def is_rect(poly: Polygon) -> bool:
    return abs(poly.area - poly.envelope.area) < 1e-6


def _conflict(rect: Polygon, placed: list[Polygon], gap: float) -> bool:
    for p in placed:
        if rect.intersection(p).area > 1e-9 or rect.distance(p) < gap - 1e-9:
            return True
    return False


def _wall_rects(room: Polygon, w: float, dp: float, step: float = 0.25):
    """Candidate rects of width w (along the wall) and depth dp, backed onto each wall."""
    x0, y0, x1, y1 = room.bounds
    for wall in ("S", "N", "W", "E"):
        horizontal = wall in ("S", "N")
        L = (x1 - x0) if horizontal else (y1 - y0)
        t = 0.0
        while t <= L - w + 1e-9:
            if wall == "S":
                r = box(x0 + t, y0, x0 + t + w, y0 + dp)
            elif wall == "N":
                r = box(x0 + t, y1 - dp, x0 + t + w, y1)
            elif wall == "W":
                r = box(x0, y0 + t, x0 + dp, y0 + t + w)
            else:
                r = box(x1 - dp, y0 + t, x1, y0 + t + w)
            yield r, wall, t + w / 2, L
            t += step


def _place(room, w, dp, zones, placed, gap=0.0, score=None, walls=None, tall_lines=(), step=0.25,
           foot=0.0):
    """Best wall-backed rectangle that avoids door zones and other furniture."""
    best = None
    x0, y0, x1, y1 = room.bounds
    for rect, wall, pos, L in _wall_rects(room, w, dp, step):
        if walls and wall not in walls:
            continue
        if any(rect.intersects(z) and rect.intersection(z).area > 1e-9 for z in zones):
            continue
        if _conflict(rect, placed, gap):
            continue
        if any(rect.distance(ln) < 0.08 for ln in tall_lines):
            continue
        if foot > 0:  # keep a free strip in front of the item (e.g. foot of a bed)
            rx0, ry0, rx1, ry1 = rect.bounds
            ext = {"S": box(rx0, ry1, rx1, ry1 + foot), "N": box(rx0, ry0 - foot, rx1, ry0),
                   "W": box(rx1, ry0, rx1 + foot, ry1), "E": box(rx0 - foot, ry0, rx0, ry1)}[wall]
            if not room.buffer(1e-6).contains(ext):
                continue
        s = score(rect, wall, pos, L) if score else 0.0
        if best is None or s > best[0]:
            best = (s, rect, wall)
    return (best[1], best[2]) if best else (None, None)


def _dist_to_zones(rect, zones):
    return min((rect.distance(z) for z in zones), default=5.0)


def _fit_check(room: Polygon, furniture: list[Polygon], zones: list[Polygon], clear=0.25) -> bool:
    """Every door zone must stay connected through free floor (furniture inflated by `clear`)."""
    if not zones:
        return True
    free = room.difference(unary_union(furniture).buffer(clear)) if furniture else room
    comps = list(free.geoms) if free.geom_type == "MultiPolygon" else [free]
    hit = set()
    for z in zones:
        idx = [i for i, c in enumerate(comps) if c.buffer(1e-6).intersects(z.centroid.buffer(0.15))]
        if not idx:
            return False
        hit.add(idx[0])
    return len(hit) == 1


COLORS = {"bed": "#8D6E63", "bedside": "#A1887F", "wardrobe": "#6D4C41", "sofa": "#5C7AA3",
          "table": "#B08968", "tv": "#444444", "chair": "#C9A27E", "counter": "#9A9A9A",
          "fridge": "#78909C", "sink": "#4FA3C7", "hob": "#333333", "wc": "#2A9D8F",
          "basin": "#2A9D8F", "shower": "#7FC8C0", "console": "#8D6E63", "coffee": "#C9A27E"}
HEIGHT = {"bed": 0.5, "bedside": 0.5, "wardrobe": 2.1, "sofa": 0.8, "table": 0.75, "tv": 0.5,
          "chair": 0.45, "counter": 0.9, "fridge": 1.8, "sink": 0.9, "hob": 0.9, "wc": 0.4,
          "basin": 0.85, "shower": 0.05, "console": 0.8, "coffee": 0.4}
LEGEND = {"bed": "Bed", "bedside": "Bedside table", "wardrobe": "Wardrobe", "sofa": "Sofa", "table": "Dining table",
          "tv": "TV unit", "chair": "Chair", "counter": "Kitchen counter", "fridge": "Refrigerator",
          "sink": "Sink", "hob": "Hob", "wc": "WC", "basin": "Wash basin", "shower": "Shower tray",
          "console": "Console", "coffee": "Coffee table"}


def _fur(kind: str, rect: Polygon, rid: str, optional: bool = False) -> Item:
    return Item("A-FURN", rect, "rect", COLORS[kind], LEGEND[kind], "", meta={
        "type": kind, "room": rid, "height": HEIGHT[kind], "optional": optional})


# ----------------------------------------------------------------------------- furniture
def furniture_sheet(layout: Layout) -> Sheet:
    sh = Sheet("furniture", SHEET_TITLES["furniture"])
    req = layout.req
    unplaced: list[str] = []
    per_room: dict[str, list[Item]] = {}
    for rid, room in layout.polygons.items():
        spec = req.room(rid)
        if not is_rect(room):
            sh.notes.append(f"{spec.name}: non-rectangular room, furniture skipped.")
            continue
        zones = room_zones(layout, rid)
        wins = [LineString([w.p0, w.p1]) for w in room_windows(layout, rid)]
        items: list[Item] = []
        placed = lambda: [i.geom for i in items]

        def add(kind, rect, optional=False):
            items.append(_fur(kind, rect, rid, optional))

        if spec.type == "bedroom":
            master = rid == (req.ids_of("bedroom") or [None])[0]
            for bw in ((1.8, 1.5) if master else (1.5, 1.2)):
                rect, wall = _place(
                    room, bw, 2.0, zones, [], gap=0, foot=0.8,
                    score=lambda r, w, p, L: _dist_to_zones(r, zones) - 0.4 * abs(p - L / 2))
                if rect is not None:
                    add("bed", rect)
                    break
            if not items:
                unplaced.append(f"{spec.name}: bed")
            else:
                bx0, by0, bx1, by1 = items[0].geom.bounds
                for side in (-1, 1):
                    if wall in ("S", "N"):
                        x = bx0 - 0.45 if side < 0 else bx1
                        r = box(x, by0, x + 0.45, by0 + 0.4) if wall == "S" else box(x, by1 - 0.4, x + 0.45, by1)
                    else:
                        y = by0 - 0.45 if side < 0 else by1
                        r = box(bx0, y, bx0 + 0.4, y + 0.45) if wall == "W" else box(bx1 - 0.4, y, bx1, y + 0.45)
                    if room.buffer(1e-6).contains(r) and not _conflict(r, placed(), 0) \
                            and not any(r.intersects(z) for z in zones):
                        add("bedside", r)
            wr, _ = None, None
            for ww in (1.8, 1.2):
                wr, _w = _place(room, ww, 0.6, zones, placed(), gap=0.7, tall_lines=wins,
                                score=lambda r, w, p, L: _dist_to_zones(r, zones))
                if wr is not None:
                    add("wardrobe", wr)
                    break
            if wr is None:
                unplaced.append(f"{spec.name}: wardrobe")

        elif spec.type == "living":
            tv, twall = None, None
            for tw in (1.6, 1.2):
                tv, twall = _place(room, tw, 0.4, zones, [], gap=0,
                                   score=lambda r, w, p, L: L - 3 * (1 if any(r.distance(z) < 1.5 for z in zones) else 0))
                if tv is not None:
                    break
            if tv is not None:
                add("tv", tv)
            opp = {"S": "N", "N": "S", "E": "W", "W": "E"}.get(twall) if twall else None
            sofa, swall = _place(room, 2.0, 0.9, zones, placed(), gap=0.5 if tv else 0, walls=[opp] if opp else None,
                                 score=lambda r, w, p, L: -abs(p - L / 2))
            if sofa is None:
                sofa, swall = _place(room, 2.0, 0.9, zones, placed(), gap=0.5)
            if sofa is not None:
                add("sofa", sofa)
                sx0, sy0, sx1, sy1 = sofa.bounds
                cx, cy = (sx0 + sx1) / 2, (sy0 + sy1) / 2
                vec = {"S": (0, 1), "N": (0, -1), "W": (1, 0), "E": (-1, 0)}[swall]
                ct = box(cx + vec[0] * 0.95 - 0.5, cy + vec[1] * 0.95 - 0.3, cx + vec[0] * 0.95 + 0.5, cy + vec[1] * 0.95 + 0.3)
                if vec[0] != 0:
                    ct = box(cx + vec[0] * 0.95 - 0.3, cy - 0.5, cx + vec[0] * 0.95 + 0.3, cy + 0.5)
                if room.contains(ct) and not _conflict(ct, placed(), 0.3) and not any(ct.intersects(z) for z in zones):
                    add("coffee", ct, optional=True)
            else:
                unplaced.append(f"{spec.name}: sofa")
            if room.area >= 32:
                x0, y0, x1, y1 = room.bounds
                best = None
                gx = np.arange(x0 + 1.5, x1 - 1.5 + 1e-9, 0.5)
                gy = np.arange(y0 + 1.5, y1 - 1.5 + 1e-9, 0.5)
                for cx in gx:
                    for cy in gy:
                        t = box(cx - 0.8, cy - 0.45, cx + 0.8, cy + 0.45)
                        if _conflict(t.buffer(0.8), placed(), 0.0) or any(t.buffer(0.6).intersects(z) for z in zones):
                            continue
                        d = min([t.distance(p) for p in placed()] + [9])
                        if best is None or d > best[0]:
                            best = (d, t, cx, cy)
                if best:
                    _, t, cx, cy = best
                    add("table", t, optional=True)
                    for dx in (-0.4, 0.4):
                        add("chair", box(cx + dx - 0.225, cy + 0.5, cx + dx + 0.225, cy + 0.95), optional=True)
                        add("chair", box(cx + dx - 0.225, cy - 0.95, cx + dx + 0.225, cy - 0.5), optional=True)

        elif spec.type == "kitchen":
            def _fridge_for(run, kwall):
                rx0, ry0, rx1, ry1 = run.bounds
                horizontal = kwall in ("S", "N")
                for end in (0, 1):
                    if horizontal:
                        fx = rx1 if end else rx0 - 0.7
                        fy0, fy1 = (ry0, ry0 + 0.7) if kwall == "S" else (ry1 - 0.7, ry1)
                        fr = box(fx, fy0, fx + 0.7, fy1)
                    else:
                        fy = ry1 if end else ry0 - 0.7
                        fx0, fx1 = (rx0, rx0 + 0.7) if kwall == "W" else (rx1 - 0.7, rx1)
                        fr = box(fx0, fy, fx1, fy + 0.7)
                    if room.buffer(1e-6).contains(fr) and not any(fr.intersection(z).area > 1e-9 for z in zones) \
                            and not _conflict(fr, [run], 0):
                        return fr
                return None

            choice = None
            for ln in (3.6, 3.0, 2.4, 1.8):
                run, kwall = _place(room, ln, 0.6, zones, [], gap=0,
                                    score=lambda r, w, p, L: _dist_to_zones(r, zones))
                if run is None:
                    continue
                fr = _fridge_for(run, kwall)
                if fr is not None:
                    choice = (run, kwall, fr)
                    break
                if choice is None:
                    choice = (run, kwall, None)
            if choice is None:
                unplaced.append(f"{spec.name}: counter")
            else:
                run, kwall, fr = choice
                add("counter", run)
                rx0, ry0, rx1, ry1 = run.bounds
                horizontal = kwall in ("S", "N")
                length = (rx1 - rx0) if horizontal else (ry1 - ry0)
                for frac, kind, sz in ((0.3, "sink", (0.8, 0.5)), (0.72, "hob", (0.6, 0.5))):
                    if horizontal:
                        cx = rx0 + frac * length
                        r = box(cx - sz[0] / 2, ry0 + 0.05, cx + sz[0] / 2, ry1 - 0.05)
                    else:
                        cy = ry0 + frac * length
                        r = box(rx0 + 0.05, cy - sz[0] / 2, rx1 - 0.05, cy + sz[0] / 2)
                    items.append(_fur(kind, r, rid))
                if fr is not None:
                    add("fridge", fr)
                else:
                    unplaced.append(f"{spec.name}: refrigerator")

        elif spec.type == "bathroom":
            x0, y0, x1, y1 = room.bounds
            corners = [box(x0, y0, x0 + 0.9, y0 + 0.9), box(x1 - 0.9, y0, x1, y0 + 0.9),
                       box(x0, y1 - 0.9, x0 + 0.9, y1), box(x1 - 0.9, y1 - 0.9, x1, y1)]
            corners = [c for c in corners if room.buffer(1e-6).contains(c) and not any(c.intersection(z).area > 1e-9 for z in zones)]
            corners.sort(key=lambda c: -_dist_to_zones(c, zones))
            if corners:
                add("shower", corners[0])
            else:
                unplaced.append(f"{spec.name}: shower")
            for kind, (w, dp) in (("wc", (0.4, 0.7)), ("basin", (0.5, 0.45))):
                r, _w = _place(room, w, dp, zones, placed(), gap=0.15,
                               score=lambda r, w_, p, L: _dist_to_zones(r, zones))
                if r is not None:
                    add(kind, r)
                else:
                    unplaced.append(f"{spec.name}: {LEGEND[kind]}")

        elif spec.type == "hall":
            if min(room.bounds[2] - room.bounds[0], room.bounds[3] - room.bounds[1]) >= 1.6:
                r, _w = _place(room, 1.0, 0.3, zones, [], gap=0,
                               score=lambda r, w, p, L: L - 5 * (1 if any(r.distance(z) < 1.0 for z in zones) else 0))
                if r is not None and all(r.distance(z) >= 0.9 for z in zones):
                    add("console", r, optional=True)

        # circulation safeguard: drop optional items until all doors stay connected
        while items and not _fit_check(room, [i.geom for i in items], zones):
            opt = [i for i in items if i.meta.get("optional")]
            if not opt:
                break
            items.remove(opt[-1])
        per_room[rid] = items
        sh.items.extend(items)

    sh.stats = {
        "pieces": len(sh.items),
        "unplaced": unplaced,
        "circulation_ok": all(
            _fit_check(layout.polygons[rid], [i.geom for i in its], room_zones(layout, rid))
            for rid, its in per_room.items()),
    }
    if unplaced:
        sh.notes.append("Could not place: " + "; ".join(unplaced) + ".")
    sh.notes.append("Furniture sizes are typical catalogue defaults; walkways of at least 0.25 m around pieces are kept "
                    "and every door must stay connected through free floor.")
    return sh


# ----------------------------------------------------------------------------- shared positions
def _light_positions(room: Polygon, rtype: str) -> list[tuple[float, float]]:
    x0, y0, x1, y1 = room.bounds
    w, d = x1 - x0, y1 - y0
    if rtype == "bathroom":
        return [(room.centroid.x, room.centroid.y)]
    if rtype == "hall":
        long_x = w >= d
        L = w if long_x else d
        n = max(1, round(L / 2.4))
        pts = [((x0 + (i + 0.5) * w / n, (y0 + y1) / 2) if long_x else ((x0 + x1) / 2, y0 + (i + 0.5) * d / n))
               for i in range(n)]
        return pts
    cols, rows = max(1, round(w / 2.7)), max(1, round(d / 2.7))
    return [(x0 + (i + 0.5) * w / cols, y0 + (j + 0.5) * d / rows) for i in range(cols) for j in range(rows)]


def _exterior_edges(layout: Layout, rid: str):
    return common_edges(layout.polygons[rid], layout.req.envelope)


def _inward(layout: Layout, rid: str, edge: LineString):
    """Unit normal of a wall edge pointing into room rid."""
    (ax, ay), (bx, by) = edge.coords[0], edge.coords[-1]
    along = _unit((bx - ax, by - ay))
    n = np.array([-along[1], along[0]])
    mid = np.array(edge.interpolate(0.5, normalized=True).coords[0])
    if not layout.polygons[rid].contains(Point(*(mid + n * 0.2))):
        n = -n
    return along, n


def _on_edge(edge: LineString, frac: float):
    p = edge.interpolate(frac, normalized=True)
    return np.array([p.x, p.y])


def _switch_pos(layout: Layout, d, rid: str, skip: int = 0):
    room = layout.polygons[rid]
    along, n = door_normal(layout, d, rid)
    p0, p1 = np.array(d.p0), np.array(d.p1)
    cands = [p1 + along * 0.35, p0 - along * 0.35, p1 + along * 1.25, p0 - along * 1.25]
    ok = []
    for base in cands:
        pt = base + n * 0.12
        if room.buffer(-0.05).contains(Point(*pt)) and room.exterior.distance(Point(*pt)) < 0.3:
            ok.append(pt)
    return ok[skip] if len(ok) > skip else (ok[0] if ok else np.array([room.centroid.x, room.centroid.y]))


def _manhattan(a, b) -> LineString:
    return LineString([tuple(a), (b[0], a[1]), tuple(b)])


def _furn(layout, fur: Sheet, rid: str, kind: str):
    return [i for i in fur.items if i.meta.get("room") == rid and i.meta.get("type") == kind]


# ----------------------------------------------------------------------------- lighting + RCP
def lighting_sheet(layout: Layout) -> Sheet:
    sh = Sheet("lighting", SHEET_TITLES["lighting"])
    counts = {}
    for rid, room in layout.polygons.items():
        spec = layout.req.room(rid)
        pts = _light_positions(room, spec.type)
        counts[spec.name] = len(pts)
        for x, y in pts:
            sh.items.append(Item("E-LITE", Point(x, y), "point", "#D4A017", "Recessed downlight", r=0.14,
                                 meta={"room": rid, "z": 2.75}))
        c = room.centroid
        sh.items.append(Item("E-LITE", Point(c.x, c.y - 0.9), "point", "#D4A017", "", label=f"{len(pts)} pts", r=0.001))
    sh.stats = {"lights_by_room": counts, "total": sum(counts.values())}
    sh.notes += ["Grid spacing about 2.7 m for habitable rooms, about 2.4 m along halls, one point in bathrooms.",
                 "Indicative point layout only; illuminance (lux) targets and fixture selection are not calculated.",
                 "Suggested circuits: LTG-1 living, kitchen and hall; LTG-2 bedrooms and bathrooms."]
    return sh


def rcp_sheet(layout: Layout, lighting: Sheet) -> Sheet:
    sh = Sheet("rcp", SHEET_TITLES["rcp"])
    fans = []
    for rid, room in layout.polygons.items():
        spec = layout.req.room(rid)
        sh.items.append(Item("A-CLNG", room, "rect", "#777777", "Ceiling boundary", meta={"outline": True}))
        if spec.type in ("living", "bedroom"):
            inner = room.buffer(-0.4)
            if not inner.is_empty and inner.geom_type == "Polygon":
                sh.items.append(Item("A-CLNG", inner, "rect", "#8E6BBF", "False-ceiling drop (peripheral)",
                                     dashed=True, meta={"outline": True}))
            c = room.centroid
            sh.items.append(Item("E-FAN", Point(c.x, c.y), "point", "#2E7D32", "Ceiling fan", r=0.55, label="F"))
            fans.append((rid, c.x, c.y))
    for it in lighting.items:
        if it.r > 0.01:
            near = any(Point(it.geom.x, it.geom.y).distance(Point(fx, fy)) < 0.8 for r_, fx, fy in fans
                       if r_ == it.meta.get("room"))
            if not near:
                sh.items.append(Item("E-LITE", it.geom, "point", "#D4A017", "Recessed downlight", r=0.14))
    exh = 0
    for rid, room in layout.polygons.items():
        if layout.req.room(rid).type in ("kitchen", "bathroom"):
            c = room.centroid
            sh.items.append(Item("M-EXHS", box(c.x - 0.17, c.y - 0.17, c.x + 0.17, c.y + 0.17), "rect", "#1565C0",
                                 "Exhaust fan", label="EX"))
            exh += 1
    sh.stats = {"fans": len(fans), "exhaust_fans": exh}
    sh.notes += ["Peripheral false-ceiling drop of about 0.4 m is a placeholder for cove / services space.",
                 "Ceiling height assumed 2.8 m for the 3D scene; finished heights are not designed here."]
    return sh


# ----------------------------------------------------------------------------- electrical
def electrical_sheet(layout: Layout, fur: Sheet) -> Sheet:
    sh = Sheet("electrical", SHEET_TITLES["electrical"])
    target = {"living": 6, "kitchen": 6, "bedroom": 4, "bathroom": 1, "hall": 1}
    sockets = {}
    for rid, room in layout.polygons.items():
        spec = layout.req.room(rid)
        zones = [z.buffer(0.3) for z in room_zones(layout, rid)]
        ring = room.buffer(-0.1).exterior
        chosen: list[Point] = []

        def proj(p: Point) -> Point:
            return nearest_points(ring, p)[0]

        for it in _furn(layout, fur, rid, "bedside"):
            chosen.append(proj(it.geom.centroid))
        for it in _furn(layout, fur, rid, "counter"):
            b = it.geom.bounds
            for f in (0.2, 0.5, 0.8):
                chosen.append(proj(Point(b[0] + f * (b[2] - b[0]), b[1] + f * (b[3] - b[1]))))
        cands = []
        for k in range(int(ring.length / 0.25)):
            p = ring.interpolate(k * 0.25)
            if any(z.contains(p) for z in zones):
                continue
            if min(p.distance(Point(c)) for c in ring.coords) < 0.4:
                continue
            cands.append(p)
        while len(chosen) < target[spec.type] and cands:
            best = max(cands, key=lambda c: min([c.distance(q) for q in chosen] + [9]))
            if min([best.distance(q) for q in chosen] + [9]) < 1.0:
                break
            chosen.append(best)
        sockets[spec.name] = len(chosen)
        for p in chosen:
            sh.items.append(Item("E-POWR", p, "point", "#C62828", "Power socket", r=0.1, meta={"room": rid}))
        # switchboard at each door (latch side) inside the room
        for d in room_doors(layout, rid):
            pt = _switch_pos(layout, d, rid)
            sh.items.append(Item("E-SWCH", box(pt[0] - 0.12, pt[1] - 0.12, pt[0] + 0.12, pt[1] + 0.12), "rect",
                                 "#6A1B9A", "Switchboard (SB)", label="SB"))
    for d in layout.doors:
        if d.kind == "entrance":
            pt = _switch_pos(layout, d, d.a, skip=2)
            sh.items.append(Item("E-DB", box(pt[0] - 0.2, pt[1] - 0.15, pt[0] + 0.2, pt[1] + 0.15), "rect",
                                 "#000000", "Distribution board (DB)", label="DB"))
    # dedicated points: geyser in baths, AC from HVAC sheet (added in build_all)
    for rid in layout.req.ids_of("bathroom"):
        sh_items = _furn(layout, fur, rid, "shower")
        if sh_items:
            c = sh_items[0].geom.centroid
            sh.items.append(Item("E-POWR", Point(c.x, c.y), "point", "#EF6C00", "Water-heater point", r=0.13, label="G"))
    sh.stats = {"sockets_by_room": sockets, "total_sockets": sum(sockets.values())}
    sh.notes += ["Suggested circuits: LTG-1/2 lighting, PWR-1 living and hall, PWR-2 bedrooms, PWR-3 kitchen (dedicated), "
                 "AC-n one per air conditioner, GEY-n one per water heater.",
                 "Socket and switch positions are indicative; loads, cable and protection sizing are not calculated."]
    return sh


# ----------------------------------------------------------------------------- HVAC
def hvac_sheet(layout: Layout, fur: Sheet) -> Sheet:
    sh = Sheet("hvac", SHEET_TITLES["hvac"])
    units = 0
    ac_points = []
    for rid, room in layout.polygons.items():
        spec = layout.req.room(rid)
        if spec.type not in ("living", "bedroom"):
            continue
        edges = [e for e in _exterior_edges(layout, rid) if e.length >= 1.6]
        if not edges:
            sh.notes.append(f"{spec.name}: no exterior wall long enough for a split unit.")
            continue
        n_units = 2 if (spec.type == "living" and room.area > 36) else 1
        win_lines = [LineString([w.p0, w.p1]) for w in room_windows(layout, rid)]
        for u in range(n_units):
            placed = False
            for e in (edges if u == 0 else edges[::-1]):
                along, n = _inward(layout, rid, e)
                for frac in (0.2, 0.8, 0.5):
                    c = _on_edge(e, frac)
                    seg = LineString([tuple(c - along * 0.45), tuple(c + along * 0.45)])
                    if any(seg.distance(wl) < 0.15 for wl in win_lines):
                        continue
                    ind = Polygon([tuple(c - along * 0.45), tuple(c + along * 0.45),
                                   tuple(c + along * 0.45 + n * 0.25), tuple(c - along * 0.45 + n * 0.25)])
                    if not room.buffer(1e-6).contains(ind):
                        continue
                    out_c = c - n * 0.45
                    outd = Polygon([tuple(out_c - along * 0.4 - n * 0.2), tuple(out_c + along * 0.4 - n * 0.2),
                                    tuple(out_c + along * 0.4 + n * 0.2), tuple(out_c - along * 0.4 + n * 0.2)])
                    sh.items.append(Item("M-HVAC", ind, "rect", "#1565C0", "Split AC indoor unit", label="AC",
                                         meta={"room": rid, "height": 0.3, "z": 2.1}))
                    sh.items.append(Item("M-HVAC", outd, "rect", "#0D47A1", "Outdoor unit (setback zone)",
                                         meta={"room": rid}))
                    sh.items.append(Item("M-HVAC", LineString([tuple(c + n * 0.12), tuple(out_c)]), "line", "#1565C0",
                                         "Refrigerant / drain line", dashed=True))
                    ac_points.append((rid, c + n * 0.3))
                    units += 1
                    placed = True
                    break
                if placed:
                    break
    for rid, room in layout.polygons.items():
        spec = layout.req.room(rid)
        if spec.type in ("kitchen", "bathroom"):
            c = room.centroid
            pt = nearest_points(layout.req.envelope.exterior, Point(c.x, c.y))[1]
            sh.items.append(Item("M-EXHS", box(c.x - 0.17, c.y - 0.17, c.x + 0.17, c.y + 0.17), "rect", "#2E7D32",
                                 "Exhaust fan", label="EX"))
            sh.items.append(Item("M-EXHS", LineString([(c.x, c.y), (pt.x, pt.y)]), "line", "#2E7D32",
                                 "Exhaust duct (indicative route)", dashed=True))
    sh.stats = {"split_units": units, "ac_points": [(r, tuple(map(float, p))) for r, p in ac_points]}
    sh.notes += ["Split-AC positions only; cooling load, capacity, refrigerant sizing and fresh-air requirements are not calculated.",
                 "Duct routes are straight indicative lines and may cross other rooms; to be coordinated with structure."]
    return sh


# ----------------------------------------------------------------------------- plumbing
def plumbing_sheet(layout: Layout, fur: Sheet) -> Sheet:
    sh = Sheet("plumbing", SHEET_TITLES["plumbing"])
    env = layout.req.envelope
    stacks: dict[str, np.ndarray] = {}
    fixtures: list[tuple[str, str, np.ndarray]] = []
    for rid in layout.req.ids_of("bathroom"):
        room = layout.polygons[rid]
        wcs = _furn(layout, fur, rid, "wc")
        anchor = wcs[0].geom.centroid if wcs else room.centroid
        w = nearest_points(room.exterior, anchor)[0]
        c = room.centroid
        st = np.array([w.x, w.y]) + _unit((c.x - w.x, c.y - w.y)) * 0.12
        stacks[rid] = st
        sh.items.append(Item("P-SANR", Point(*st), "point", "#6D4C41", "Soil / waste stack", r=0.12, label="SS"))
        for kind in ("wc", "basin", "shower"):
            for it in _furn(layout, fur, rid, kind):
                fixtures.append((rid, kind, np.array([it.geom.centroid.x, it.geom.centroid.y])))
    for rid in layout.req.ids_of("kitchen"):
        for it in _furn(layout, fur, rid, "sink"):
            fixtures.append((rid, "sink", np.array([it.geom.centroid.x, it.geom.centroid.y])))
    if not stacks:
        sh.notes.append("No bathroom present: no stack placed.")
    x0, y0, x1, _ = layout.req.envelope_bounds
    xs = [f[2][0] for f in fixtures] or [(x0 + x1) / 2]
    entry = np.array([min(max(float(np.mean(xs)), x0 + 0.5), x1 - 0.5), y0 - 0.4])
    sh.items.append(Item("P-WATR", box(entry[0] - 0.15, entry[1] - 0.15, entry[0] + 0.15, entry[1] + 0.15), "rect",
                         "#1565C0", "Water main / meter", label="WM"))
    geysers = {}
    for rid, kind, pos in fixtures:
        sh.items.append(Item("P-FIXT", Point(*pos), "point", "#2A9D8F" if kind != "sink" else "#4FA3C7",
                             "Fixture", r=0.15, label={"wc": "WC", "basin": "WB", "shower": "SH", "sink": "SK"}[kind]))
        sh.items.append(Item("P-WATR", _manhattan(entry, pos), "line", "#1565C0", "Cold water supply (indicative)"))
        if kind == "shower":
            geysers[rid] = pos
        if kind in ("shower", "basin") and rid in geysers:
            sh.items.append(Item("P-HOTW", _manhattan(geysers[rid], pos + np.array([0.12, 0.12])), "line", "#C62828",
                                 "Hot water (from water heater)", dashed=True))
        if kind == "sink":
            gp = nearest_points(env.exterior, Point(*pos))[1]
            sh.items.append(Item("P-SANR", LineString([tuple(pos), (gp.x, gp.y)]), "line", "#6D4C41",
                                 "Drain (indicative)", dashed=True))
            sh.items.append(Item("P-SANR", Point(gp.x, gp.y), "point", "#6D4C41", "External gully", r=0.1, label=""))
        elif stacks:
            target = stacks[rid] if rid in stacks else min(stacks.values(), key=lambda s: np.linalg.norm(s - pos))
            sh.items.append(Item("P-SANR", _manhattan(pos + np.array([-0.12, -0.12]), target), "line", "#6D4C41",
                                 "Drain (indicative)", dashed=True))
    sh.stats = {"stacks": len(stacks), "fixtures": len(fixtures)}
    sh.notes += ["Routes are orthogonal indicative lines; they may cross rooms and walls. Pipe sizing, slopes, venting and "
                 "fixture-unit calculations are not done.",
                 "Kitchen sink drains to an external gully and is shown with cold supply only; add a local water heater if hot water is required."]
    return sh


# ----------------------------------------------------------------------------- fire safety
def fire_sheet(layout: Layout, fur: Sheet) -> Sheet:
    sh = Sheet("fire", SHEET_TITLES["fire"])
    req = layout.req
    for rid, room in layout.polygons.items():
        spec = req.room(rid)
        c = room.centroid
        if spec.type in ("living", "bedroom", "hall"):
            sh.items.append(Item("F-ALRM", Point(c.x + 0.6, c.y + 0.6), "point", "#B71C1C", "Smoke detector", r=0.13, label="S"))
        elif spec.type == "kitchen":
            sh.items.append(Item("F-ALRM", Point(c.x + 0.6, c.y + 0.6), "point", "#E65100", "Heat detector", r=0.13, label="H"))
    ent = next((d for d in layout.doors if d.kind == "entrance"), None)
    G = door_graph(layout)
    egress = {}
    if ent is not None:
        pt = _switch_pos(layout, ent, ent.a, skip=1)
        sh.items.append(Item("F-ALRM", box(pt[0] - 0.1, pt[1] - 0.1, pt[0] + 0.1, pt[1] + 0.1), "rect", "#B71C1C",
                             "Manual call point", label="MCP"))
        sh.items.append(Item("F-ALRM", box(pt[0] + 0.3, pt[1] - 0.12, pt[0] + 0.6, pt[1] + 0.12), "rect", "#B71C1C",
                             "Alarm panel", label="AP"))
        along, n = door_normal(layout, ent, ent.a)
        mid = (np.array(ent.p0) + np.array(ent.p1)) / 2
        sh.items.append(Item("F-SIGN", Point(*(mid + n * 0.35)), "point", "#2E7D32", "Exit sign", r=0.15, label="EXIT"))
        ext_pt = mid - n * 0.8
        for rid in layout.polygons:
            spec = req.room(rid)
            if spec.type == "kitchen" or spec.type == "living":
                for d in room_doors(layout, rid)[:1]:
                    p = _switch_pos(layout, d, rid, skip=1)
                    sh.items.append(Item("F-EXT", Point(*p), "point", "#D32F2F", "Fire extinguisher", r=0.11, label="FE"))
                    break
        # egress paths from bedrooms
        for rid in req.ids_of("bedroom"):
            if rid not in G or "outside" not in G or not nx.has_path(G, rid, "outside"):
                continue
            path = nx.shortest_path(G, rid, "outside")
            pts = [np.array([layout.polygons[rid].centroid.x, layout.polygons[rid].centroid.y])]
            for a, b in zip(path, path[1:]):
                d = next(dd for dd in layout.doors if {dd.a, dd.b} == {a, b})
                pts.append((np.array(d.p0) + np.array(d.p1)) / 2)
                if b != "outside":
                    pts.append(np.array([layout.polygons[b].centroid.x, layout.polygons[b].centroid.y]))
            pts.append(ext_pt)
            ln = LineString([tuple(p) for p in pts])
            egress[req.room(rid).name] = round(ln.length, 1)
            sh.items.append(Item("F-EGRS", ln, "line", "#2E7D32", "Egress route (indicative)", dashed=True))
    sh.stats = {"egress_travel_m": egress}
    sh.notes += ["Detector, call-point and extinguisher positions are indicative; coverage, spacing and system type "
                 "(addressable / conventional) must follow the applicable fire code and a qualified fire engineer.",
                 "Egress distances are centroid-to-exit path lengths through doors, shown for comparison only."]
    return sh


# ----------------------------------------------------------------------------- CCTV
def _wedge(pos, direction, fov_deg, rng, n=24) -> Polygon:
    base = math.atan2(direction[1], direction[0])
    half = math.radians(fov_deg) / 2
    pts = [tuple(pos)] + [(pos[0] + rng * math.cos(base + a), pos[1] + rng * math.sin(base + a))
                          for a in np.linspace(-half, half, n)]
    return Polygon(pts)


def cctv_sheet(layout: Layout) -> Sheet:
    sh = Sheet("cctv", SHEET_TITLES["cctv"])
    req, P = layout.req, layout.polygons
    building = unary_union(list(P.values()))
    yard = req.plot.difference(building)
    cams = []  # (pos, dir, clip_geom, label)
    ent = next((d for d in layout.doors if d.kind == "entrance"), None)
    if ent is not None:
        along, n = door_normal(layout, ent, ent.a)
        mid = (np.array(ent.p0) + np.array(ent.p1)) / 2
        cams.append((mid - n * 0.2, -n, yard, "C1 entrance"))
    for tname, label in (("living", "C2 living"), ("hall", "C3 hall")):
        for rid in req.ids_of(tname):
            room = P[rid]
            door_c = [(np.array(d.p0) + np.array(d.p1)) / 2 for d in room_doors(layout, rid)]
            x0, y0, x1, y1 = room.bounds
            corners = [(x0 + .25, y0 + .25), (x1 - .25, y0 + .25), (x0 + .25, y1 - .25), (x1 - .25, y1 - .25)]
            corner = max(corners, key=lambda c: min([np.linalg.norm(np.array(c) - d) for d in door_c] + [9]))
            cen = np.array([room.centroid.x, room.centroid.y])
            cams.append((np.array(corner), cen - np.array(corner), room, label))
            break
    cover = {}
    for pos, direction, clip, label in cams:
        w = _wedge(pos, direction, 90, 7.0).intersection(clip)
        sh.items.append(Item("S-CCTV", w, "wedge", "#7B1FA2", "Camera field of view (approx., no occlusion)"))
        sh.items.append(Item("S-CCTV", Point(*pos), "point", "#4A148C", "Camera", r=0.18, label=label.split()[0]))
        cover[label] = w
    stats = {}
    for tname, key in (("living", "C2 living"), ("hall", "C3 hall")):
        for rid in req.ids_of(tname):
            if key in cover:
                stats[f"{req.room(rid).name} coverage %"] = round(100 * cover[key].area / P[rid].area, 0)
    sh.stats = stats
    sh.notes += ["No cameras in bedrooms or bathrooms (privacy). Fields of view are 90 degrees, 7 m range, shown without wall "
                 "or furniture occlusion; lens, resolution and recorder sizing are not designed here.",
                 "Check local rules on recording, signage and data retention before installing cameras."]
    return sh


# ----------------------------------------------------------------------------- orchestration
def build_all(layout: Layout) -> dict[str, Sheet]:
    fur = furniture_sheet(layout)
    light = lighting_sheet(layout)
    rcp = rcp_sheet(layout, light)
    elec = electrical_sheet(layout, fur)
    hvac = hvac_sheet(layout, fur)
    for rid, pt in hvac.stats["ac_points"]:  # dedicated AC points go on the electrical sheet
        elec.items.append(Item("E-POWR", Point(*pt), "point", "#6A1B9A", "AC point", r=0.12, label="AC"))
    return {"furniture": fur, "lighting": light, "rcp": rcp, "electrical": elec, "hvac": hvac,
            "plumbing": plumbing_sheet(layout, fur), "fire": fire_sheet(layout, fur), "cctv": cctv_sheet(layout)}
