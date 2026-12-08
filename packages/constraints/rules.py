"""Hard-constraint evaluation with explicit diagnostic messages.

Every rule works on any Layout, whichever generator produced it. Hard rules
reject a design; soft quality measures live in optimization.scoring.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from design_core.models import HABITABLE, Layout
from geometry.ops import MIN_SHARED, aspect_ratio, overlap_area, shared_length, side_lengths
from spatial_graph.graph import door_depths

MIN_AREA = {"living": 12.0, "kitchen": 6.0, "bedroom": 9.5, "bathroom": 3.5, "hall": 3.0}
MAX_ASPECT = {"hall": 6.0, "default": 3.5}
MIN_HALL_WIDTH = 1.0
OVERLAP_TOL = 1e-6


@dataclass
class Violation:
    rule: str
    message: str
    rooms: tuple[str, ...] = ()


@dataclass
class ValidationReport:
    violations: list[Violation] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return not self.violations

    def by_rule(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for v in self.violations:
            out[v.rule] = out.get(v.rule, 0) + 1
        return out

    def messages(self) -> list[str]:
        return [f"[{v.rule}] {v.message}" for v in self.violations]


RULES = {
    "H1": "Room inside buildable envelope (plot minus setbacks)",
    "H2": "No overlap between rooms",
    "H3": "Minimum room area",
    "H4": "Maximum aspect ratio",
    "H5": "Required adjacency has a usable shared wall",
    "H6": "Every room reachable from the entrance through doors",
    "H7": "Habitable rooms have a feasible window",
    "H8": "Hall / circulation minimum width",
    "H9": "All requested rooms present; entrance exists",
}


def validate(layout: Layout) -> ValidationReport:
    req, P = layout.req, layout.polygons
    rep = ValidationReport()
    add = rep.violations.append

    for spec in req.rooms:  # H9 presence
        if spec.id not in P:
            add(Violation("H9", f"Room '{spec.name}' is missing from the layout", (spec.id,)))
    present = [s for s in req.rooms if s.id in P]

    env = req.envelope
    for s in present:  # H1 containment
        outside = P[s.id].difference(env.buffer(1e-6)).area
        if outside > 1e-6:
            add(Violation("H1", f"{s.name} extends {outside:.2f} m2 outside the buildable envelope", (s.id,)))

    ids = [s.id for s in present]
    for i, a in enumerate(ids):  # H2 overlap
        for b in ids[i + 1:]:
            ov = overlap_area(P[a], P[b])
            if ov > OVERLAP_TOL:
                add(Violation("H2", f"{req.room(a).name} and {req.room(b).name} overlap by {ov:.2f} m2", (a, b)))

    for s in present:  # H3 area, H4 aspect
        area = P[s.id].area
        if area < MIN_AREA[s.type]:
            add(Violation("H3", f"{s.name} area {area:.1f} m2 is below the {MIN_AREA[s.type]:.1f} m2 minimum", (s.id,)))
        ar, lim = aspect_ratio(P[s.id]), MAX_ASPECT.get(s.type, MAX_ASPECT["default"])
        if ar > lim:
            add(Violation("H4", f"{s.name} aspect ratio {ar:.1f} exceeds {lim:.1f}", (s.id,)))

    for rule in req.adjacency:  # H5 required adjacency
        if rule.kind == "required" and rule.a in P and rule.b in P:
            L = shared_length(P[rule.a], P[rule.b])
            if L < MIN_SHARED:
                add(Violation("H5", f"{req.room(rule.a).name} and {req.room(rule.b).name} must share a wall of at least "
                                    f"{MIN_SHARED} m (found {L:.2f} m)", (rule.a, rule.b)))

    if not any(d.kind == "entrance" for d in layout.doors):  # H9 entrance
        add(Violation("H9", "No room can host an entrance door on the street-side wall"))
    depths = door_depths(layout)
    for s in present:  # H6 access
        if s.id not in depths:
            add(Violation("H6", f"{s.name} cannot be reached from the entrance through doors", (s.id,)))

    have_window = {w.room for w in layout.windows}
    for s in present:  # H7 windows
        if s.type in HABITABLE and s.id not in have_window:
            add(Violation("H7", f"{s.name} has no exterior wall that can host a window", (s.id,)))

    for rid in req.ids_of("hall"):  # H8 circulation width
        if rid in P:
            w = side_lengths(P[rid])[0]
            if w < MIN_HALL_WIDTH:
                add(Violation("H8", f"{req.room(rid).name} is {w:.2f} m wide; minimum is {MIN_HALL_WIDTH} m", (rid,)))
    return rep
