"""AI/procedural proposes -> geometry validates -> rules constrain -> optimization ranks."""
from __future__ import annotations

import time
from dataclasses import dataclass

from constraints.rules import ValidationReport, validate
from design_core.models import Layout, Requirements
from geometry.openings import place_openings
from .generator import generate
from .scoring import score


@dataclass
class Candidate:
    layout: Layout
    report: ValidationReport
    scores: dict

    @property
    def S(self) -> float:
        return self.scores["S"]


@dataclass
class RunStats:
    generated: int
    valid: int
    seconds: float
    rejections: dict[str, int]  # rule -> number of candidates violating it

    @property
    def validity_rate(self) -> float:
        return self.valid / self.generated if self.generated else 0.0


def run(req: Requirements, n: int = 200, seed: int = 0, generator=generate):
    """Return (valid candidates ranked best-first, all candidates, stats)."""
    t0 = time.perf_counter()
    layouts = generator(req, n=n, seed=seed)
    cands, rej = [], {}
    for lay in layouts:
        place_openings(lay)
        rep = validate(lay)
        for rule in rep.by_rule():
            rej[rule] = rej.get(rule, 0) + 1
        cands.append(Candidate(lay, rep, score(lay, rep)))
    ranked = sorted((c for c in cands if c.report.valid), key=lambda c: -c.S)
    for i, c in enumerate(ranked, 1):
        c.layout.meta["rank"] = i
    stats = RunStats(len(cands), len(ranked), time.perf_counter() - t0, dict(sorted(rej.items())))
    return ranked, cands, stats
