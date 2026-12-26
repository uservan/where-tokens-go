# F / E2 expansion — failure recovery at identical pre-cap prefixes (conditional, 2026-12-26)

**Design.** Selection frozen before any follow-up results (`src/f_e2_select.py`, manifests here, seed 42) from the
seed-0 replicate of the six-dataset D2 grid.
- **New primary cohort.** One pair per distinct case qid. No qid is reused across roles or pairs, and none overlaps the
  legacy 40 pairs.
  - TML: 80 pairs.
  - Dory: 66 pairs, because only 87 eligible case qids remained; the shortfall of 14 is reported, not refilled.
- **Secondary cohort** (shallow cap regardless of the deep outcome): TML 40 pairs; Dory 15 (shortfall 25).
- **Sensitivity control** per primary pair: the nearest control on prefix length + remaining budget.
- **Continuations.** Each prefix is continued at depth 1 and at depth D with 2 fresh paired seeds.
  - New continuations: TML 1,280, Dory 912; 0 failures.
  - Raw token ids are saved locally.

**Primary statistic** (per model, intact pairs, 5,000 bootstrap draws, Holm over the two models): the difference in
correctness between deep and shallow continuations on the case, minus the same difference on its control.

| model | cohort | pairs | Δcorrect case | Δcorrect control | case − control | p (Holm) |
|---|---|---|---|---|---|---|
| TML | new primary | 80 | +14.4 pp [6.9, 21.9] | +3.1 [−1.9, 8.8] | **+11.3 [1.3, 21.3]** | 0.036 (0.071) |
| TML | legacy | 40 | +33.8 | +17.5 | +16.3 [−3.8, 36.3] | 0.13 |
| TML | cumulative | 120 | +20.8 | +7.9 | +12.9 [3.3, 22.1] | 0.007 (not Holm-tested) |
| TML | secondary | 40 | +13.8 | +7.5 | +6.3 [−6.3, 18.8] | 0.37 |
| TML | primary, sensitivity control | 80 | +14.4 | **+29.4 [21.9, 37.5]** | **−15.0 [−25.6, −4.4]** | 0.005 |
| Dory | new primary | 66 | +6.1 [0.8, 12.9] | +0.8 | +5.3 [−0.8, 12.1] | 0.13 (0.13) |
| Dory | cumulative | 106 | +5.2 | +0.9 | +4.3 [−1.4, 10.4] | 0.20 |
| Dory | primary, sensitivity control | 66 | +6.1 | +4.5 | +1.5 [−6.1, 9.1] | 0.76 |

**Secondary outcomes, TML new primary.**
- On cases, depth lowers the cap rate by 18 pp and repetition (rep8) by 0.05.
- It shortens restricted tokens to answer by 1,437; the case − control difference in this is null.

**Breakdown by baseline repetition** (rep8 of the replayed half, before the intervention; legacy + primary pooled).
TML gains are concentrated in cases that were *not* yet repetitive:

| baseline rep8 | pairs | case Δcorrect |
|---|---|---|
| < 0.10 | 70 | +34 pp |
| 0.10–0.50 | 27 | 0 |
| ≥ 0.50 | 23 | +4 |

Dory has few repetitive cases: 85 of 105 have baseline rep8 < 0.10. So TML and Dory differ in baseline overlap, and
the architecture comparison is confounded by case mix (`balance.csv`, `by_baseline.csv`).

## Reading
- With the original matching (same dataset, source and site), TML shows a positive case − control difference. It is
  borderline after Holm (p 0.071) and clearer cumulatively.
- The original controls are near ceiling (79–94% correct, about 2k-token prefixes), which leaves little room for depth to
  help them. Controls matched on prefix length and remaining budget gain *more* from depth than the cases (+29 pp).
  So the TML "failure-specific" benefit is not robust: it is at least partly a long-prefix / remaining-budget effect.
- Depth helps TML cases that have run long but are not yet looping, not those already deep in repetition. This is
  inconsistent with "depth breaks existing loops" as the main mechanism. It is consistent with depth helping long
  traces finish within budget.
- For Dory, nothing is significant at n = 66 pairs.
- All of this is conditional on the original shallow failure. It is not a prospective causal estimate; see F3.
