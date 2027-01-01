# Phase P report — 2027-01-01 12:52 EST

Plan: docs/phase-p-kv-information-flow.md. Assembled by src/p_report.py from results/phase_p/*_parts (lanes PA, PB, PC). Status / telemetry: [STATUS.md](STATUS.md), [costs.csv](costs.csv), [coverage.csv](coverage.csv). Earlier-phase inventory: [inventory.md](inventory.md). Backend: [p0/BACKEND_API.md](p0/BACKEND_API.md).

## Six primary tests (two-sided Holm over six; contract: primary_parts/CONTRACT.md)

| test | contrast / measure | n | estimate [95% CI] | raw p | Holm p | runtime | status | verdict |
|---|---|---|---|---|---|---|---|---|
| P1-tml |  /  | 0 |  |  | 1.0 |  | unavailable (no primary row yet) | untested: unavailable (no primary row yet) |
| P1-dory |  /  | 0 |  |  | 1.0 |  | unavailable (no primary row yet) | untested: unavailable (no primary row yet) |
| P1-ouro |  /  | 0 |  |  | 1.0 |  | unavailable (no primary row yet) | untested: unavailable (no primary row yet) |
| P3-tml |  /  | 0 |  |  | 1.0 |  | unavailable (no primary row yet) | untested: unavailable (no primary row yet) |
| P3-dory |  /  | 0 |  |  | 1.0 |  | unavailable (no primary row yet) | untested: unavailable (no primary row yet) |
| P3-ouro |  /  | 0 |  |  | 1.0 |  | unavailable (no primary row yet) | untested: unavailable (no primary row yet) |

Non-available rows enter Holm as p = 1 (adjustment only). Non-significance is not equivalence; untested is not negative. Mixed-history states may be out of distribution: P1 residuals are not 'pure current compute'.

![forest](forest.png)

## Lane verdicts

## Validation

0 rows in [validation.csv](validation.csv); failing rows:

- none

Deviations: [deviations.md](deviations.md).

