# AI-Powered Interior Design Automation System

Hybrid pipeline: **procedural generation -> exact geometry -> hard constraints -> ranking -> coordinated 2D sheets and 3D**,
with a FastAPI backend and a browser UI. Machine-learning generators (GAN / diffusion) are not trained yet; see `ml/README.md`.

## Quick start
```bash
pip install -r requirements.txt
python scripts/serve.py            # then open http://127.0.0.1:8000/
python scripts/run_demo.py         # command-line demo: writes ./outputs
python -m pytest -q tests          # 26 tests
```
Run all commands from the folder that contains `requirements.txt`.

## What you get
1. **Brief -> layouts**: plot size, bedrooms, bathrooms, budget level, preferences -> ranked candidates (hard rules H1-H9, score S).
2. **Eight coordinated sheets** from the same layout: furniture, lighting, reflected ceiling, electrical, HVAC, plumbing, fire safety, CCTV.
3. **3D view** (Three.js): extruded walls with real door / window openings, floors, furniture, lights, cut-away mode.
4. **Exports**: PDF (all sheets), layered DXF (A-WALL, A-FURN, E-LITE, E-POWR, M-HVAC, P-WATR, F-ALRM, S-CCTV, ...), JSON.

## Layout
| Path | Role |
|------|------|
| `packages/design_core` | Pydantic requirements, brief builder, canonical Layout / Door / Window |
| `packages/geometry` | Shapely operations, door / window / entrance placement |
| `packages/spatial_graph` | NetworkX adjacency and door-connectivity graphs |
| `packages/constraints` | Hard rules H1-H9 with diagnostic messages (`docs/rulebook.md`) |
| `packages/optimization` | Procedural generator (subdivision + OR-Tools CP-SAT), scoring, pipeline |
| `packages/drawing_generator` | Annotated plan, 8 technical sheets, PNG / PDF / DXF / JSON output |
| `rendering/` | Layout -> 3D scene description |
| `apps/api` | FastAPI service (`/api/generate`, sheets, scene, exports) |
| `apps/web` | Browser UI (plain HTML / JS, Three.js vendored locally, works offline) |
| `ml/` | Raster utilities, synthetic dataset exporter, generator benchmark harness |
| `tests/` | 26 unit / integration / API tests |

## Honest status
| Item | State |
|------|-------|
| Geometry, graph, constraints, scoring, procedural baseline | Working, tested |
| Furniture, lighting, RCP, electrical, HVAC, plumbing, fire, CCTV sheets | Working, **conceptual / rule-based**, tested for placement rules |
| 3D scene | Scene data tested in Node with real Three.js; wall openings verified in Python. Browser rendering not visually tested in the build environment |
| API + web UI | Working over HTTP (tested with a real server and API tests); UI is plain JS, not React / TypeScript |
| Editable 2D workspace (drag rooms, re-validate) | Not built |
| GAN / diffusion models, real datasets | Not built (see `ml/README.md`) |

## Limits
- Rectangular rooms only; layouts come from a guillotine-style baseline.
- Sheets are indicative: no electrical load, HVAC capacity, pipe sizing, lux, fire-code or structural calculation.
- Cost uses relative placeholder units (`optimization/scoring.py`); thresholds are generic defaults, not building codes.
- Everything is design assistance and needs review by qualified professionals.
