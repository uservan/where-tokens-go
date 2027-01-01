# Phase Q primary contract (lane QA assembles; frozen 2027-01-01 before any Q outcome)

Six predeclared synthetic contrasts, two per model, on the **final native interval** a->b of that model:

| test | model | contrast | measure |
|---|---|---|---|
| Q3-H-tml | tml | final native interval | mean historical release H = M(b,b) - M(b,a) |
| Q3-R-tml | tml | final native interval | mean remaining change R = M(b,a) - M(a,a) |
| Q3-H-dory | dory | 2->4 (two-pass interval) | mean H |
| Q3-R-dory | dory | 2->4 | mean R |
| Q3-H-ouro | ouro | 3->4 | mean H |
| Q3-R-ouro | ouro | 3->4 | mean R |

- Final native interval = the last two native depths whose scoring gate passed (`q_common.final_interval`): Dory 2->4,
  Ouro 3->4, TML 4->5 if TML depth 4 passes its Q1 scoring gate, else 3->5 (recorded in the row's `contrast`).
  Any TML H/R row is `unavailable` unless an independent TML intervention path passes P0 (Phase N: every TML hook/HF
  path failed), so TML is expected to enter Holm as p = 1.
- Population: O1 ledger f9093b4250e423cf, synthetic, split `blind`, worlds A and B (averaged within base), all
  eligible units (the Q3 grid is not restricted to the heavy subset unless lane QB's manifest says so before outcomes).
- Statistic: paired two-sided base-cluster bootstrap, 10,000 draws, seed 417, centered plus-one p (src/i_boot.py),
  worlds and seeds averaged within problem, family x length strata weighted equally.
- Producer: lane QB writes `results/phase_q/primary_parts/qb.csv` with columns
  `test, model, contrast, measure, n, estimate, lo, hi, p, status, runtime`, status in
  `available / interim / diagnostic / unavailable`. Only `available` rows carry their p into Holm; every other status
  (and a missing row) enters Holm as p = 1 for the correction only, and its estimate is reported as is.
- Holm over exactly these six (src/q_report.py -> results/phase_q/primary.csv, column `p_holm`). H + R = g_ab must be
  verified per case by the producer (row `test` = `Q3-HR-identity-<model>` in a diagnostic part) before `available`.
- Secondary analyses (Q1, Q2, Q3 path sensitivity and controls, Q4): BH within lane; reported with CIs, never Holm.
  P tests are kept separate; reused P results are not independent replications. Natural rows are exploratory transfer
  (arithmetic-heavy) and never enter the primary family.
