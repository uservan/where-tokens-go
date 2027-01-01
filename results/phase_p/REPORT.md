# Phase P report — 2027-01-01 14:55 EST

Plan: docs/phase-p-kv-information-flow.md. Assembled by src/p_report.py from results/phase_p/*_parts (lanes PA, PB, PC). Status / telemetry: [STATUS.md](STATUS.md), [costs.csv](costs.csv), [coverage.csv](coverage.csv). Earlier-phase inventory: [inventory.md](inventory.md). Backend: [p0/BACKEND_API.md](p0/BACKEND_API.md).

## Six primary tests (two-sided Holm over six; contract: primary_parts/CONTRACT.md)

| test | contrast / measure | n | estimate [95% CI] | raw p | Holm p | runtime | status | verdict |
|---|---|---|---|---|---|---|---|---|
| P1-tml |  /  | 0 |  |  | 1.0 |  | unavailable (no primary row yet) | untested: unavailable (no primary row yet) |
| P1-dory |  /  | 0 |  |  | 1.0 |  | unavailable (no primary row yet) | untested: unavailable (no primary row yet) |
| P1-ouro |  /  | 0 |  |  | 1.0 |  | unavailable (no primary row yet) | untested: unavailable (no primary row yet) |
| P3-tml | control_minus_relevant_KV / margin_nats | 0 |  | 1.0 | 1.0 | none | unavailable | untested: unavailable |
| P3-dory | control_minus_relevant_KV / margin_nats | 0 |  | 1.0 | 1.0 | dory_hf_fp32_jkl_runner_kv | unavailable | untested: unavailable |
| P3-ouro | control_minus_relevant_KV / margin_nats | 0 |  | 1.0 | 1.0 | ouro_hf_fp32_jkl_runner_kv | unavailable | untested: unavailable |

Non-available rows enter Holm as p = 1 (adjustment only). Non-significance is not equivalence; untested is not negative. Mixed-history states may be out of distribution: P1 residuals are not 'pure current compute'.

![forest](forest.png)

## Lane verdicts

## Validation

165 rows in [validation.csv](validation.csv); failing rows:

- dory hf_fp32 d1 read_identity_max = 1.0609626770019531e-05 (threshold <= 0.0; validation_parts/pa.csv)
- dory hf_fp32 d4 read_identity_max = 2.002716064453125e-05 (threshold <= 0.0; validation_parts/pa.csv)
- ouro hf_fp32 d1 read_identity_max = 5.0067901611328125e-06 (threshold <= 0.0; validation_parts/pa.csv)
- ouro hf_fp32 d3 read_identity_max = 5.662441253662109e-06 (threshold <= 0.0; validation_parts/pa.csv)
- ouro hf_fp32 d4 read_identity_max = 3.933906555175781e-06 (threshold <= 0.0; validation_parts/pa.csv)
- tml sglang_native d1 branch_vs_full_max = 0.6716791391372681 (threshold <= 0.1; validation_parts/pa.csv)
- tml sglang_native d1 repeat_max = 0.03513193130493164 (threshold == 0; validation_parts/pa.csv)
- tml sglang_native d5 branch_vs_full_max = 0.3132665753364563 (threshold <= 0.1; validation_parts/pa.csv)
- tml sglang_native d5 repeat_max = 0.037274718284606934 (threshold == 0; validation_parts/pa.csv)

Deviations: [deviations.md](deviations.md).

