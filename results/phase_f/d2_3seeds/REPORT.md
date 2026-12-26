# D2 three-seed completion — final (2026-12-26)

**Coverage.** 1,558 questions per model (GSM8K 200, MATH-500 500, GPQA 198, AIME 60, OlympiadBench 300, MMLU-Pro 300).
- Each fixed prefix has 3 continuation seeds: f = 0, and .25 / .75 from both source depths, at both continuation depths.
- Total 46,740 paired continuations, all complete (`coverage.csv`: q_complete3 = all).
- New generations: about 53,700; 0 failures.
- Earlier runs were reused only on an exact key match.
- Two shards hit a thermally throttled GPU and were re-split into sub-shards with identical keys; no rows were dropped
  or regenerated.

**Primary contrast R(.25) − R(.75)**, complete three-seed grid.
- 5,000 paired question draws.
- Two-sided p from the centered bootstrap; Holm correction across all 24 cells.

| dataset | TML src 1 | TML src 5 | Dory src 1 | Dory src 4 |
|---|---|---|---|---|
| GPQA | **+0.22 [0.13, 0.32], Holm 0.005** | +0.05 | **+0.10 [0.05, 0.15], Holm 0.014** | +0.03 |
| OlympiadBench | +0.08 [0.03, 0.13], Holm 0.07 | −0.01 | +0.06 [0.01, 0.11], Holm 0.46 | +0.04 |
| AIME | +0.15 [0.03, 0.27], Holm 0.30 | −0.04 | +0.06 | +0.02 |
| MMLU-Pro | +0.13 [0.03, 0.22], Holm 0.15 | +0.09 | +0.02 | +0.05 [0.00, 0.11], Holm 0.70 |
| MATH-500 | +0.09 | +0.13 [−0.00, 0.27] | +0.05 | +0.12 [0.02, 0.22], Holm 0.35 |
| GSM8K | +0.17 (unstable denominator) | −0.01 (unstable) | +0.13 [0.04, 0.24], Holm 0.30 | +0.04 |

- 23 of 24 point estimates are ≥ −0.05, and 19 are positive.
- Two cells survive Holm: GPQA with a shallow source, in both models.
- Three seeds narrow the CIs by about 30–45% relative to seed 0 on the identical questions (`interim_tml_complete/ratio.csv`,
  population `seed0`). These are repeated measurements of the same prefixes; question-level uncertainty dominates
  (`variance.csv`).
- Sensitivity checks: the all-pairs and source-complete populations are in `ratio.csv`. Equal-horizon and truncation
  decompositions are in F1 and the Phase D v2 reanalysis.
