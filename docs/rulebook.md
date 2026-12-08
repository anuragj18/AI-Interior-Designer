# Design rulebook (baseline v0.1)

Hard rules reject a layout and produce an explicit diagnostic message. Thresholds
are configurable constants in `packages/constraints/rules.py` and are general
geometric / functional defaults, **not** local building-code requirements.

| ID | Rule | Default |
|----|------|---------|
| H1 | Room inside buildable envelope (plot minus setbacks) | setbacks 3 m front, 2 m other sides |
| H2 | No overlap between rooms | tolerance 1e-6 m2 |
| H3 | Minimum room area | living 12, kitchen 6, bedroom 9.5, bathroom 3.5, hall 3 (m2) |
| H4 | Maximum aspect ratio | 3.5 (hall 6.0) |
| H5 | Required adjacency has a usable shared wall | shared wall >= 1.2 m |
| H6 | Every room reachable from the entrance through doors | door graph (NetworkX) |
| H7 | Habitable rooms have a feasible window | exterior wall >= 1.2 m |
| H8 | Hall minimum width | 1.0 m |
| H9 | All requested rooms present; entrance exists | entrance on street-side wall |

Soft scoring: `S = 0.10 V + 0.25 A + 0.20 C + 0.20 F + 0.10 B + 0.15 P`
(validity, adjacency, circulation, functional fit, budget, preferences), each in [0, 1].
Cost uses **relative placeholder units** (`RATE`, `WALL_RATE` in `optimization/scoring.py`);
replace them with real rate tables before using the budget score for anything but ranking.

Safety boundary: HVAC, plumbing, electrical and fire plans are preliminary and require
qualified professional approval. Nothing here certifies code compliance.
