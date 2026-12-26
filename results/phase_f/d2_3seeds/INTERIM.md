# D2 three-seed completion — interim, TML grid complete (2026-12-26 16:00)

**Coverage.**
- TML: all 1,558 questions have 3 paired continuation seeds at both f = .25 and .75, both source depths
  (`interim_tml_complete/coverage.csv`); generation 0 failures.
- Dory: still running (≈ 90–95% of questions complete), so the Holm adjustment over the 24 cells is provisional.

**R(.25) − R(.75), TML, three-seed complete grid**

5,000 paired question draws. In each cell the single-seed estimate (seed 0) is computed on the identical questions.

| dataset (n) | src 1: 3 seeds | src 1: seed 0 | src 5: 3 seeds |
|---|---|---|---|
| GPQA (198) | **+0.22 [0.13, 0.32], Holm p 0.005** | +0.20 [0.06, 0.36] | +0.05 [−0.04, 0.16] |
| AIME (60) | +0.15 [0.03, 0.27], Holm 0.28 | +0.25 [0.07, 0.45] | −0.04 [−0.16, 0.07] |
| OlympiadBench (300) | +0.08 [0.03, 0.13], Holm 0.07 | +0.07 [−0.02, 0.17] | −0.01 [−0.09, 0.07] |
| MMLU-Pro (300) | +0.13 [0.03, 0.22], Holm 0.15 | +0.13 [−0.03, 0.29] | +0.09 [−0.05, 0.23] |
| MATH-500 (500) | +0.09 [−0.04, 0.22] | +0.11 [−0.06, 0.31] | +0.13 [−0.00, 0.27] |
| GSM8K (200) | +0.17 [−0.09, 0.39] (unstable denominator) | +0.00 | −0.01 (unstable) |

**Reading.**
- Three seeds narrow the CIs by roughly 30–45% (`ci_width`, three seeds vs seed 0). The extra seeds are repeated
  measurements of the same prefixes, not independent replication.
- With a shallow source, R(.25) − R(.75) is positive in every TML dataset.
- It survives Holm only on GPQA.
- With a deep source, TML shows no effect.
- The final table follows when Dory completes.
