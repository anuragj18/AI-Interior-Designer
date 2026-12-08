"""First demonstration: 20 m x 15 m plot -> ranked, validated, editable candidate layouts."""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "packages"))

from design_core.examples import demo_20x15
from drawing_generator.plan2d import save_dxf, save_json, save_png, save_sheet
from drawing_generator.sheet_render import dxf_bytes, pdf_bytes, sheet_png
from drawing_generator.sheets import build_all
from optimization.pipeline import run


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=300, help="candidates to generate")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--top", type=int, default=3, help="how many ranked candidates to export")
    ap.add_argument("--out", default="outputs")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    req = demo_20x15()
    ranked, cands, st = run(req, n=a.n, seed=a.seed)
    print(f"generated={st.generated} valid={st.valid} validity_rate={st.validity_rate:.1%} "
          f"time={st.seconds:.1f}s rejections_by_rule={st.rejections}")
    if len(ranked) < 2:
        sys.exit("fewer than two valid candidates; increase --n")

    top = ranked[: a.top]
    lines = ["| Rank | S | A | C | F | B | P | Area error | Cost |", "|---|---|---|---|---|---|---|---|---|"]
    for c in ranked[:10]:
        s = c.scores
        lines.append(f"| {c.layout.meta['rank']} | {s['S']:.3f} | {s['A']:.2f} | {s['C']:.2f} | {s['F']:.2f} | "
                     f"{s['B']:.2f} | {s['P']:.2f} | {s['area_error']:.1%} | {s['cost']:.1f} |")
    with open(os.path.join(a.out, "ranking.md"), "w") as f:
        f.write(f"# Ranked candidates (top 10 of {st.valid} valid, {st.generated} generated)\n\n")
        f.write("\n".join(lines) + "\n")
    with open(os.path.join(a.out, "run_summary.json"), "w") as f:
        json.dump({"generated": st.generated, "valid": st.valid, "validity_rate": round(st.validity_rate, 4),
                   "seconds": round(st.seconds, 2), "rejections_by_rule": st.rejections,
                   "seed": a.seed}, f, indent=2)
    for c in top:
        r = c.layout.meta["rank"]
        title = f"Rank {r}   S = {c.scores['S']:.3f}"
        save_png(c.layout, os.path.join(a.out, f"candidate_{r}.png"), title)
        save_dxf(c.layout, os.path.join(a.out, f"candidate_{r}.dxf"))
        save_json(c, os.path.join(a.out, f"candidate_{r}.json"))
    save_sheet(top, os.path.join(a.out, "demo_summary.png"))

    # coordinated technical sheets for the best candidate (all derived from the same layout)
    best = top[0]
    sheets = build_all(best.layout)
    os.makedirs(os.path.join(a.out, "sheets"), exist_ok=True)
    for name, sh in sheets.items():
        with open(os.path.join(a.out, "sheets", f"{name}.png"), "wb") as f:
            f.write(sheet_png(best.layout, sh))
    with open(os.path.join(a.out, "candidate_1_all_sheets.pdf"), "wb") as f:
        f.write(pdf_bytes(best, sheets))
    with open(os.path.join(a.out, "candidate_1_all_layers.dxf"), "wb") as f:
        f.write(dxf_bytes(best.layout, sheets))
    print("exported:", sorted(os.listdir(a.out)))


if __name__ == "__main__":
    main()
