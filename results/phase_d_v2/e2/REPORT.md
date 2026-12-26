# E2 — failure recovery (TML), exploratory, 2026-12-26

Selection (`src/e2_run.py --select`, frozen on pilot + wave-1 D2 rows, seed 42): 40 shallow-only truncations
(shallow continuation hit the 32k cap, deep did not; 619 available; 26 GPQA / 13 OlympiadBench / 1 MATH) and 40
matched complete controls (same dataset, source depth and site; shallow continuation ended naturally). Both are
continued from an identical pre-cap prefix (original D2 prefix + first half of the shallow continuation) at depth 1
and depth 5 with new seeds (2 replicates, averaged). Conditional on the original failure; not a causal estimate of
depth on unselected traces. Tables: `e2_summary.csv`, `e2_paired.csv`; code `src/e2_stats.py`.

| role | depth | answered | correct | capped | tokens to answer* | repeated 8-grams |
|---|---|---|---|---|---|---|
| truncation | 1 | 0.04 | 0.01 | 0.96 | 14,519 | 0.57 |
| truncation | 5 | 0.38 | 0.35 | 0.63 | 11,930 | 0.43 |
| control | 1 | 0.79 | 0.53 | 0.16 | 6,433 | 0.08 |
| control | 5 | 0.94 | 0.70 | 0.01 | 3,623 | 0.02 |

*censored at the remaining budget when no answer is produced.

- From the middle of a runaway shallow trace (57% of 8-grams already seen), a deep continuation reaches an answer in
  38% of items (shallow 4%) and is correct in 35% (deep − shallow +34 pp [21, 48]), with less repetition (−0.14 [−0.24, −0.07]).
- On complete controls deep also helps (+17.5 pp correct [6, 29], −2,810 tokens to answer). The difference between
  the two (+16 pp [−4, 36]) is not significant at n = 40.
- So depth can partly rescue a trace that is already looping, and the D2 advantage on hard sets is concentrated in
  avoiding or escaping runaway traces (`reanalysis_*/truncation.csv`). Whether depth also improves reasoning on traces
  that never loop is only weakly supported (control effect, neither-truncated D2 pairs).
- Dory: see `e2_summary.csv` and `../REPORT.md` (no rescue at depth 4).
