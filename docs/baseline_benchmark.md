# Baseline benchmark (measured)

seeds=3, candidates per run n=150; total 40 s on the machine that produced this file.

| Generator | Brief | Validity rate (mean ± sd over seeds) | Mean room-area error (valid) | Adjacency satisfaction | Diversity | s per valid layout | Best score S |
|---|---|---|---|---|---|---|---|
| procedural | 20x15, 2 bed / 2 bath | 22.2% ± 3.0% | 26.0% | 0.92 | 0.39 | 0.13 | 0.894 |
| procedural | 15x12, 2 bed / 1 bath | 20.9% ± 3.6% | 22.0% | 0.90 | 0.31 | 0.08 | 0.903 |
| procedural | 24x17, 3 bed / 2 bath | 10.4% ± 1.6% | 26.5% | 0.94 | 0.34 | 0.43 | 0.880 |

Validity = share of generated candidates passing all hard rules H1-H9. Diversity = mean pixel disagreement of 32x32 semantic maps among valid candidates. These numbers describe the **procedural baseline only**; GAN / diffusion models have not been trained.
