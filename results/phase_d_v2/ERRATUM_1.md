# Erratum 1 to the Phase D v2 report (9dd9095), 2026-12-26

The original `REPORT.md` and `e1/REPORT.md` are kept unchanged. This note corrects two reporting issues.

## 1. E1 arm definitions and compute
- **Correct definition** (`src/e1_text.py`, unchanged code): SS = shallow 128-token window, then shallow reader. DS = **deep
  128-token window, then shallow reader**. DD = deep window, then deep reader.
- **What the report got wrong:** `REPORT.md` described DS as "handing the reasoning to a deep reader after a short shallow
  segment". That is not what DS is.
- **What the comparison actually shows:** DD − SS is not an equal-compute comparison. The DD reader runs every remaining
  token at depth 5, so DD uses far more realized compute than DS or SS: about +32k to +38k loop passes per question on
  AIME (`e1_w2/e1_paired.csv`, metric `passes`). DS − SS is close to equal compute (one deep window). The statement "the
  benefit comes from computing at depth throughout" therefore compares unequal budgets. It should read: a single deep
  128-token window (DS) gives no detectable benefit; sustained depth (DD) helps, at a much larger realized cost.

## 2. D2 truncation percentages
**Source of the reported shares.** The shares in `REPORT.md` ("TML 57–81%, Dory 0–59%") were computed under these
conditions:
- table: `reanalysis_fullnew/truncation.csv`, site f = 0, shallow source only;
- data: non-pilot questions only (`--subset full_new`);
- raw dirs: `outputs/phase_d/d2`, `outputs/phase_d_v2/{d2,d2_smoke,d2_seeds}` as of commit d172447;
- formula: share = saving contributed by shallow-only-truncation pairs ÷ total mean saving.

**Denominator.** Pairs are attempts, not question means, and every pair has weight 1/N:
- N counts the extra seeds on the wave-1 new items, so GPQA has N = 248 pairs from 148 questions;
- the percentages are therefore not question-weighted.

**Reconciliation with `reanalysis_all/truncation.csv`** (all questions including the pilot, same weighting):

| cell (f = 0, src 1) | full_new share / acc pp from shallow-only | all share / acc pp from shallow-only |
|---|---|---|
| TML GPQA | 0.70 / 15.7 of 21.0 (N 248) | 0.71 / 19.8 of 26.6 (N 338) |
| TML OlympiadBench | 0.72 / 8.6 of 9.7 (N 350) | 0.78 / 9.5 of 11.4 (N 440) |
| TML MATH-500 | 0.57 / 2.2 of 4.9 (N 550) | 0.51 / 2.0 of 4.5 (N 640) |
| TML AIME, GSM8K, MMLU-Pro | identical (no pilot items) | identical |
| Dory GPQA | 0.45 (N 248) | 0.44 (N 352) |
| Dory OlympiadBench | 0.59 (N 350) | 0.62 (N 440) |
| Dory MATH-500 | 0.27 (N 550) | 0.21 (N 644) |

The qualitative statements stand. The question-weighted, three-seed version is produced in Phase F
(`results/phase_f/decomposition`).
