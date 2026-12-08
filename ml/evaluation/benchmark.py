"""Benchmark any layout generator on the project's metrics (same hard rules for every generator).

A generator is a function (requirements, n, seed) -> list[Layout]. The procedural baseline is built in;
a trained GAN / diffusion model only has to return room polygons (see ml/datasets/raster.to_rectangles)
and is then judged by exactly the same validation, openings and scoring code.

    python ml/evaluation/benchmark.py --seeds 3 --n 150 --out docs/baseline_benchmark.md
"""
import argparse
import itertools
import os
import statistics as st
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "packages"))
sys.path.insert(0, ROOT)

import numpy as np

from design_core.brief import from_brief
from geometry.ops import MIN_SHARED, shared_length
from ml.datasets.raster import rasterize
from optimization.generator import generate
from optimization.pipeline import run

BRIEFS = {
    "20x15, 2 bed / 2 bath": dict(plot_width=20, plot_depth=15, bedrooms=2, bathrooms=2),
    "15x12, 2 bed / 1 bath": dict(plot_width=15, plot_depth=12, bedrooms=2, bathrooms=1),
    "24x17, 3 bed / 2 bath": dict(plot_width=24, plot_depth=17, bedrooms=3, bathrooms=2),
}
GENERATORS = {"procedural": generate}


def diversity(layouts, k=20):
    """Mean pixel disagreement between rasterised layouts (0 = identical, 1 = completely different)."""
    maps = [rasterize(l, 32) for l in layouts[:k]]
    if len(maps) < 2:
        return float("nan")
    d = [float(np.mean(a != b)) for a, b in itertools.combinations(maps, 2)]
    return sum(d) / len(d)


def adjacency_satisfaction(layout):
    rules = [r for r in layout.req.adjacency if r.kind in ("required", "preferred")]
    ok = sum(shared_length(layout.polygons[r.a], layout.polygons[r.b]) >= MIN_SHARED for r in rules)
    return ok / len(rules) if rules else 1.0


def evaluate(gen_name, brief_name, kw, seeds, n):
    req = from_brief(**kw)
    rows = []
    for s in range(seeds):
        ranked, cands, stats = run(req, n=n, seed=s, generator=GENERATORS[gen_name])
        valid = [c.layout for c in ranked]
        rows.append({
            "generated": stats.generated, "valid": stats.valid, "validity": stats.validity_rate,
            "area_err": st.mean(c.scores["area_error"] for c in ranked) if ranked else float("nan"),
            "adj": st.mean(adjacency_satisfaction(l) for l in valid) if valid else float("nan"),
            "div": diversity(valid), "sec_per_valid": stats.seconds / stats.valid if stats.valid else float("nan"),
            "top_S": ranked[0].S if ranked else float("nan")})
    f = lambda k: st.mean(r[k] for r in rows)
    sd = lambda k: st.pstdev([r[k] for r in rows]) if len(rows) > 1 else 0.0
    return (f"| {gen_name} | {brief_name} | {f('validity'):.1%} ± {sd('validity'):.1%} | {f('area_err'):.1%} | "
            f"{f('adj'):.2f} | {f('div'):.2f} | {f('sec_per_valid'):.2f} | {f('top_S'):.3f} |")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--n", type=int, default=150)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    head = ["| Generator | Brief | Validity rate (mean ± sd over seeds) | Mean room-area error (valid) | Adjacency satisfaction | "
            "Diversity | s per valid layout | Best score S |", "|---|---|---|---|---|---|---|---|"]
    rows = []
    t0 = time.time()
    for g in GENERATORS:
        for bn, kw in BRIEFS.items():
            rows.append(evaluate(g, bn, kw, a.seeds, a.n))
            print(rows[-1], flush=True)
    text = (f"# Baseline benchmark (measured)\n\nseeds={a.seeds}, candidates per run n={a.n}; total {time.time()-t0:.0f} s on the "
            f"machine that produced this file.\n\n" + "\n".join(head + rows) +
            "\n\nValidity = share of generated candidates passing all hard rules H1-H9. Diversity = mean pixel disagreement of "
            "32x32 semantic maps among valid candidates. These numbers describe the **procedural baseline only**; GAN / diffusion "
            "models have not been trained.\n")
    if a.out:
        open(os.path.join(ROOT, a.out) if not os.path.isabs(a.out) else a.out, "w").write(text)


if __name__ == "__main__":
    main()
