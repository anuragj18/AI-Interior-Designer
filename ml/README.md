# ML workspace (data + evaluation ready; GAN / diffusion models NOT trained yet)

What exists and is tested:
- `datasets/raster.py`: layout -> 64x64 semantic label map (0 outside, 1 living, 2 kitchen, 3 bedroom, 4 bathroom, 5 hall) and a crude
  map -> rectangles conversion for bringing model output back into editable geometry.
- `datasets/make_synthetic.py`: builds a synthetic training set from the procedural baseline (valid layouts only).
- `evaluation/benchmark.py`: runs any generator through the same hard rules, opening placement and scoring and prints a metrics table.
  Results for the baseline are in `docs/baseline_benchmark.md`.

What does not exist:
- Conditional GAN and diffusion models, and any training results. They need PyTorch, a GPU for reasonable training time and a
  properly licensed floor-plan dataset (e.g. RPLAN / CubiCasa5K after checking their licences). Synthetic data from the baseline can
  smoke-test a training loop but cannot show that a model beats the baseline.

How a trained model plugs in: write `generate(req, n, seed) -> list[Layout]` (use `to_rectangles` to turn a sampled label map into room
polygons), register it in `GENERATORS` in `benchmark.py`, and call `optimization.pipeline.run(req, generator=...)`. Openings,
validation, ranking, sheets, 3D and exports then work unchanged, and generated pixels are never used as final CAD geometry.
