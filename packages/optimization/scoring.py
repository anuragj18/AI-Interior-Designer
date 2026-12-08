"""Soft quality scoring: S = w1 V + w2 A + w3 C + w4 F + w5 B + w6 P (all in [0, 1])."""
from __future__ import annotations

from design_core.models import Layout
from geometry.ops import MIN_SHARED, aspect_ratio, common_edges, shared_length
from spatial_graph.graph import door_depths
from constraints.rules import MAX_ASPECT, ValidationReport

WEIGHTS = {"V": 0.10, "A": 0.25, "C": 0.20, "F": 0.20, "B": 0.10, "P": 0.15}
# Relative cost units per m2 (placeholders; replace with real rate tables in docs/rulebook).
RATE = {"living": 1.0, "bedroom": 1.0, "kitchen": 1.4, "bathroom": 1.8, "hall": 0.8}
WALL_RATE = 0.15  # per metre of interior wall


def _clip(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def estimate_cost(layout: Layout) -> float:
    req = layout.req
    area_cost = sum(layout.area(r) * RATE[req.room(r).type] for r in layout.polygons)
    perimeter = sum(p.length for p in layout.polygons.values())
    envelope_perimeter = req.envelope.length
    interior_walls = max(0.0, (perimeter - envelope_perimeter) / 2)
    return area_cost + WALL_RATE * interior_walls


def score(layout: Layout, report: ValidationReport) -> dict:
    req, P = layout.req, layout.polygons
    V = 1.0 if report.valid else 0.0

    # A: preferred adjacency satisfied, prohibited adjacency penalised
    pos = tot = neg = 0.0
    for r in req.adjacency:
        if r.a not in P or r.b not in P:
            continue
        L = shared_length(P[r.a], P[r.b])
        if r.kind == "preferred":
            tot += r.weight
            pos += r.weight * (L >= MIN_SHARED)
        elif r.kind == "prohibited":
            neg += r.weight * (L > 1e-6)
    A = 1.0 if tot == 0 else _clip((pos - neg) / tot)

    # C: shallow door depth + sensible hall share
    depths = door_depths(layout)
    reach = [depths[r] for r in P if r in depths and req.room(r).type != "hall"]
    avg_depth = sum(reach) / len(reach) if reach else 9
    hall_ids = req.ids_of("hall")
    total = sum(p.area for p in P.values())
    hall_share = sum(P[h].area for h in hall_ids if h in P) / total if total else 0
    if 0.06 <= hall_share <= 0.15:
        hall_score = 1.0
    elif hall_share < 0.06:
        hall_score = hall_share / 0.06
    else:
        hall_score = _clip(1 - (hall_share - 0.15) / 0.15)
    C = 0.6 * _clip(1 - (avg_depth - 1) / 4) + 0.4 * hall_score

    # F: area fit + shape
    errs = [abs(P[r].area - req.room(r).target_area) / req.room(r).target_area for r in P]
    area_error = sum(errs) / len(errs)
    shape = [1 / max(1.0, aspect_ratio(P[r])) for r in P]
    F = 0.7 * _clip(1 - area_error / 0.5) + 0.3 * (sum(shape) / len(shape))

    # B: budget
    cost = estimate_cost(layout)
    B = 1.0 if cost <= req.budget else _clip(1 - (cost - req.budget) / req.budget)

    # P: stated preferences
    met, asked = 0, 0
    for pref in req.preferences:
        asked += 1
        if pref == "ensuite_master":
            bed = (req.ids_of("bedroom") or [None])[0]
            met += any(d.kind == "interior" and bed in (d.a, d.b)
                       and "bathroom" in (req.room(d.a).type, req.room(d.b).type) for d in layout.doors)
        elif pref == "open_kitchen":
            k, l = (req.ids_of("kitchen") or [None])[0], (req.ids_of("living") or [None])[0]
            met += bool(k and l and k in P and l in P and shared_length(P[k], P[l]) >= 2.5)
        elif pref == "living_front":
            l = (req.ids_of("living") or [None])[0]
            x0, y0, x1, _ = req.envelope_bounds
            from shapely.geometry import LineString
            met += bool(l in P and any(e.length >= MIN_SHARED
                                       for e in common_edges(P[l], LineString([(x0, y0), (x1, y0)]))))
        else:
            asked -= 1
    Pf = 1.0 if asked == 0 else met / asked

    comp = {"V": V, "A": A, "C": C, "F": F, "B": B, "P": Pf}
    S = sum(WEIGHTS[k] * v for k, v in comp.items())
    return {"S": round(S, 4), **{k: round(v, 4) for k, v in comp.items()},
            "area_error": round(area_error, 4), "cost": round(cost, 2), "avg_door_depth": round(avg_depth, 2)}
