"""Deterministic placement of doors, windows and the entrance on a layout.

Generators (procedural, GAN, diffusion) only need to supply room polygons;
openings are always derived here so every output uses the same rules.
"""
from __future__ import annotations

from shapely.geometry import LineString

from design_core.models import HABITABLE, Door, Layout, Window
from .ops import MIN_SHARED, common_edges, segment_on, shared_edge, shared_length

DOOR_W = {"interior": 0.9, "bathroom": 0.8, "entrance": 1.0}
# which room types a room's door should lead to, in order of preference
DOOR_PRIORITY = {
    "bedroom": ["hall", "living"],
    "bathroom": ["hall", "living"],
    "kitchen": ["living", "hall"],
    "living": ["hall"],
    "hall": [],
}


def _ensuite_partner(layout: Layout, rid: str) -> str | None:
    for rule in layout.req.adjacency:
        if rule.kind != "preferred":
            continue
        other = rule.b if rule.a == rid else rule.a if rule.b == rid else None
        if other and layout.req.room(other).type == "bedroom":
            return other
    return None


def place_openings(layout: Layout) -> Layout:
    req, P = layout.req, layout.polygons
    doors: list[Door] = []
    windows: list[Window] = []

    # --- interior doors
    for spec in req.rooms:
        if spec.id not in P:
            continue
        order: list[str] = []
        if spec.type == "bathroom":
            partner = _ensuite_partner(layout, spec.id)
            if partner:
                order.append(partner)
        for t in DOOR_PRIORITY[spec.type]:
            ids = [i for i in req.ids_of(t) if i in P and i != spec.id]
            ids.sort(key=lambda i: -shared_length(P[spec.id], P[i]))
            order.extend(ids)
        for n in order:
            if n not in P:
                continue
            edge = shared_edge(P[spec.id], P[n])
            if edge is not None and edge.length >= MIN_SHARED:
                w = DOOR_W["bathroom"] if "bathroom" in (spec.type, req.room(n).type) else DOOR_W["interior"]
                p0, p1 = segment_on(edge, 0.5, w)
                doors.append(Door(a=spec.id, b=n, p0=p0, p1=p1, width=w))
                break

    # --- entrance on the street (front) edge: living first, then hall
    x0, y0, x1, _ = req.envelope_bounds
    front = LineString([(x0, y0), (x1, y0)])
    entrance_room, entrance_edge = None, None
    for t in ("living", "hall"):
        for rid in req.ids_of(t):
            if rid in P:
                edges = common_edges(P[rid], front)
                if edges and edges[0].length >= MIN_SHARED:
                    entrance_room, entrance_edge = rid, edges[0]
                    break
        if entrance_room:
            break
    if entrance_room:
        p0, p1 = segment_on(entrance_edge, 0.3, DOOR_W["entrance"])
        doors.append(Door(a=entrance_room, b="outside", p0=p0, p1=p1,
                          width=DOOR_W["entrance"], kind="entrance"))

    # --- windows on exterior walls (habitable rooms; baths if possible)
    env = req.envelope
    for spec in req.rooms:
        if spec.id not in P:
            continue
        for e in common_edges(P[spec.id], env):
            on_entrance_edge = (entrance_room == spec.id and entrance_edge is not None
                                and e.equals_exact(entrance_edge, 1e-6))
            if spec.type in HABITABLE:
                need = 3.0 if on_entrance_edge else MIN_SHARED
                if e.length >= need:
                    frac = 0.78 if on_entrance_edge else 0.5
                    wid = min(1.8, 0.35 * e.length) if on_entrance_edge else min(1.8, 0.6 * e.length)
                    p0, p1 = segment_on(e, frac, wid)
                    windows.append(Window(spec.id, p0, p1))
                    break
            elif spec.type == "bathroom" and e.length >= 1.0:
                p0, p1 = segment_on(e, 0.5, 0.6)
                windows.append(Window(spec.id, p0, p1))
                break

    layout.doors, layout.windows = doors, windows
    return layout
