"""Procedural baseline: random guillotine subdivision + OR-Tools CP-SAT room assignment.

1. Recursively split the buildable envelope into one rectangle per room, with
   random split ratios around the target-area weights (gives diversity).
2. Solve a small CP-SAT problem that assigns rooms to rectangles, trading off
   area fit, adjacency rules, exterior access and the street-side entrance.
The result is only a set of polygons; validation and scoring are separate.
"""
from __future__ import annotations

import random

from ortools.sat.python import cp_model
from shapely.geometry import LineString, box

from design_core.models import Layout, Requirements
from geometry.ops import MIN_SHARED, common_edges, shared_length

SPLIT_NOISE = 0.12
LONG_SIDE_PROB = 0.9
BIG = 4000


def _subdivide(items, rect, rng):
    if len(items) == 1:
        return [rect]
    total = sum(w for _, w in items)
    cum, ks = 0.0, []
    for k in range(1, len(items)):
        cum += items[k - 1][1]
        ks.append((k, cum / total))
    balanced = [k for k, f in ks if 0.3 <= f <= 0.7]
    k = rng.choice(balanced) if balanced else min(ks, key=lambda kf: abs(kf[1] - 0.5))[0]
    left, right = items[:k], items[k:]
    wl, wr = sum(w for _, w in left), sum(w for _, w in right)
    frac = wl / (wl + wr) * rng.uniform(1 - SPLIT_NOISE, 1 + SPLIT_NOISE)
    frac = min(0.85, max(0.15, frac))
    x0, y0, x1, y1 = rect
    W, H = x1 - x0, y1 - y0
    vertical = (W >= H) if rng.random() < LONG_SIDE_PROB else (W < H)
    if vertical:
        xs = round(x0 + frac * W, 4)
        rl, rr = (x0, y0, xs, y1), (xs, y0, x1, y1)
    else:
        ys = round(y0 + frac * H, 4)
        rl, rr = (x0, y0, x1, ys), (x0, ys, x1, y1)
    return _subdivide(left, rl, rng) + _subdivide(right, rr, rng)


def _assign(req: Requirements, polys: list, rng: random.Random, seed: int) -> dict[str, int] | None:
    rooms, L = req.rooms, len(polys)
    x0, y0, x1, _ = req.envelope_bounds
    front = LineString([(x0, y0), (x1, y0)])
    env = req.envelope
    m = cp_model.CpModel()
    x = {(r, l): m.NewBoolVar(f"x{r}_{l}") for r in range(len(rooms)) for l in range(L)}
    for r in range(len(rooms)):
        m.AddExactlyOne(x[r, l] for l in range(L))
    for l in range(L):
        m.AddExactlyOne(x[r, l] for r in range(len(rooms)))

    adj = {(a, b) for a in range(L) for b in range(a + 1, L)
           if shared_length(polys[a], polys[b]) >= MIN_SHARED}
    ext = [any(e.length >= MIN_SHARED for e in common_edges(p, env)) for p in polys]
    on_front = [any(e.length >= MIN_SHARED for e in common_edges(p, front)) for p in polys]

    cost = []
    for r, s in enumerate(rooms):
        for l in range(L):
            c = int(1000 * abs(polys[l].area - s.target_area) / s.target_area) + rng.randint(0, 80)
            if s.type in ("living", "kitchen", "bedroom") and not ext[l]:
                c += BIG
            if s.type == "living" and "living_front" in req.preferences and not on_front[l]:
                c += 1500
            cost.append(c * x[r, l])

    idx = {s.id: i for i, s in enumerate(rooms)}
    for rule in req.adjacency:
        a, b = idx[rule.a], idx[rule.b]
        for (l1, l2) in adj:
            for (la, lb) in ((l1, l2), (l2, l1)):
                z = m.NewBoolVar("z")
                if rule.kind == "prohibited":
                    m.Add(z >= x[a, la] + x[b, lb] - 1)
                    cost.append(int(1500 * rule.weight) * z)
                else:
                    m.Add(z <= x[a, la])
                    m.Add(z <= x[b, lb])
                    cost.append(-int((3000 if rule.kind == "required" else 1000) * rule.weight) * z)
    m.Minimize(sum(cost))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 1.0
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = int(seed) % 2_147_483_647  # CP-SAT needs a 32-bit seed
    st = solver.Solve(m)
    if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None
    return {rooms[r].id: l for r in range(len(rooms)) for l in range(L) if solver.Value(x[r, l])}


def generate(req: Requirements, n: int = 200, seed: int = 0) -> list[Layout]:
    """Return up to n distinct candidate layouts (not yet validated)."""
    rng = random.Random(seed)
    out, seen = [], set()
    for i in range(n):
        items = [(s.id, s.target_area) for s in req.rooms]
        rng.shuffle(items)
        rects = _subdivide(items, req.envelope_bounds, rng)
        polys = [box(*r) for r in rects]
        assign = _assign(req, polys, rng, seed * 100003 + i)
        if assign is None:
            continue
        P = {rid: polys[l] for rid, l in assign.items()}
        sig = tuple(sorted((rid, tuple(round(v, 2) for v in p.bounds)) for rid, p in P.items()))
        if sig in seen:
            continue
        seen.add(sig)
        out.append(Layout(req=req, polygons=P, meta={"generator": "procedural", "index": i}))
    return out
