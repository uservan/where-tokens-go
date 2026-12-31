# Phase N | Can a recurrent update change the cost of correct reasoning?

Generated 2026-12-31 04:21 EST by src/n_report.py from whatever has finished ([STATUS](STATUS.md), [deviations](deviations.md), [validation](validation.csv), [coverage](coverage.csv), [costs](costs.csv), [primary](primary.csv), [claims](claims.csv)). Plan: docs/phase-n-cross-model-evidence.md. Prior phases (I, J-L, M) are read-only and exploratory here.

Lanes: 3 completed, 4 held, 35 queued, 4 running. Budget: 1.7 of 96 allocated GPU-hours used since the Phase N start (all wtg_i_* holders, idle included, kept on purpose); active Phase N runner hours 0.8; N5 reserve 38.4 h.

## Primary contrasts (six; two-sided Holm)

| test | contrast | measure | n | estimate | 95% CI | p | Holm p | status | runtime |
|---|---|---|---|---|---|---|---|---|---|
| N2-tml | D_writer_minus_S_writer | p_correct@1024 | 0 |  |  |  | 1.0 | unavailable (not yet run) |  |
| N2-dory | D_writer_minus_S_writer | p_correct@1024 | 0 |  |  |  | 1.0 | unavailable (not yet run) |  |
| N2-ouro | D_writer_minus_S_writer | p_correct@1024 | 0 |  |  |  | 1.0 | unavailable (not yet run) |  |
| N5-tml | rollback32_minus_random32 | fp_suffix_tokens@2048 | 0 |  |  |  | 1.0 | unavailable (not yet run) | TML HF (not validated) |
| N5-dory | rollback32_minus_random32 | fp_suffix_tokens@2048 | 0 |  |  |  | 1.0 | unavailable (not yet run) | dory_fp32_hf (Phase M hook gate; N5 det gate missing/fail) |
| N5-ouro | rollback32_minus_random32 | fp_suffix_tokens@2048 | 0 |  |  |  | 1.0 | unavailable (not yet run) | ouro_fp32_hf (Phase M hook gate; N5 det gate missing/fail) |

Rows are matched by exact test and measure (N2: P(correct by 1,024 total tokens), D writer minus S writer; N5: suffix tokens to a correct finish with wrong or unfinished charged 2,048, 32-site rollback minus matched random). Unavailable, interim, diagnostic, pending-gate and ambiguous tests enter Holm as p = 1. Non-significance is not equivalence. A negative N5 contrast is not a benefit without the native comparison.

## Claim matrix (paper-ready)

| claim | model | dataset | n | estimate [95% CI] | status | limitation | source |
|---|---|---|---|---|---|---|---|
| N2-tml: natural D-writer minus S-writer P(correct by 1024 total tokens), equal reader weight | tml | natural panel (equal dataset then domain weight) | 0 |  | untested: unavailable (not yet run) | serving runtime; behavior only | primary.csv () |
| N2-dory: natural D-writer minus S-writer P(correct by 1024 total tokens), equal reader weight | dory | natural panel (equal dataset then domain weight) | 0 |  | untested: unavailable (not yet run) | serving runtime; behavior only | primary.csv () |
| N2-ouro: natural D-writer minus S-writer P(correct by 1024 total tokens), equal reader weight | ouro | natural panel (equal dataset then domain weight) | 0 |  | untested: unavailable (not yet run) | serving runtime; behavior only | primary.csv () |
| N5-tml: synthetic blind 32-site rollback minus matched random, suffix tokens to correct (wrong/unfinished = 2048) | tml | synthetic blind (equal family x length) | 0 |  | untested: unavailable (not yet run) | single layer; 32 consecutive sites; TML HF (not validated) | primary.csv (primary_parts/n5.csv) |
| N5-dory: synthetic blind 32-site rollback minus matched random, suffix tokens to correct (wrong/unfinished = 2048) | dory | synthetic blind (equal family x length) | 0 |  | untested: unavailable (not yet run) | single layer; 32 consecutive sites; dory_fp32_hf (Phase M hook gate; N5 det gate missing/fail) | primary.csv (primary_parts/n5.csv) |
| N5-ouro: synthetic blind 32-site rollback minus matched random, suffix tokens to correct (wrong/unfinished = 2048) | ouro | synthetic blind (equal family x length) | 0 |  | untested: unavailable (not yet run) | single layer; 32 consecutive sites; ouro_fp32_hf (Phase M hook gate; N5 det gate missing/fail) | primary.csv (primary_parts/n5.csv) |

## Measured facts by experiment

### N0 — evidence matrix (CPU, existing outputs)

*(from verdict_parts/n0.md)*

**L1 writer effect (D minus S writer, P(correct by 1,024), blind) under every policy.**

| model | full (natural carry) | both-live | both-live, no explicit proposal | paired-correct uncapped tokens (D-S) | tokens to correct, failures 4,608 |
|---|---|---|---|---|---|
| tml | +0.128 [+0.103, +0.154] (n 713) | +0.171 [+0.133, +0.211] (n 422) | +0.179 [+0.137, +0.221] (n 406) | -297.004 [-344.768, -251.228] (n 589) | -368.864 [-437.353, -302.207] |
| dory | +0.014 [+0.004, +0.025] (n 713) | +0.014 [+0.004, +0.025] (n 713) | +0.008 [-0.002, +0.019] (n 331) | -120.010 [-176.487, -63.935] (n 371) | -85.402 [-115.454, -56.130] |

By dataset (full policy, 1,024, blind):

| model | set | estimate [95% CI] | n | dominant |
|---|---|---|---|---|
| tml | arlsat | +0.068 [+0.028, +0.114] | 177 | False |
| tml | bbh_ld | +0.152 [+0.100, +0.206] | 135 | False |
| tml | logiqa2 | +0.109 [+0.055, +0.162] | 207 | False |
| tml | reclor | +0.184 [+0.130, +0.238] | 194 | True |
| dory | arlsat | +0.000 | 177 | False |
| dory | bbh_ld | +0.046 [+0.006, +0.089] | 135 | True |
| dory | logiqa2 | +0.005 [+0.000, +0.012] | 207 | False |
| dory | reclor | +0.005 [+0.000, +0.013] | 194 | False |

- tml: the dominant set is reclor (contribution +0.0461). Excluding it gives +0.109 [+0.081, +0.139] (p 0.0001, n 519).
  Leave-one-dataset-out range for tml: without arlsat +0.148 [+0.117, +0.180], without bbh_ld +0.120 [+0.091, +0.150], without logiqa2 +0.135 [+0.106, +0.164], without reclor +0.109 [+0.081, +0.139].
- dory: the dominant set is bbh_ld (contribution +0.0116). Excluding it gives +0.003 [+0.001, +0.007] (p 0.025, n 578).
  Leave-one-dataset-out range for dory: without arlsat +0.019 [+0.005, +0.033], without bbh_ld +0.003 [+0.001, +0.007], without logiqa2 +0.017 [+0.004, +0.031], without reclor +0.017 [+0.004, +0.031].
- Leave-one-domain-out is not estimable for L1: all four fresh natural sets are logic (domain transfer untested here; N2 adds math / science / general).

Completion-strata decomposition of the 1,024 writer gain (components sum to the total, blind, overall):

| model | both finished | one finished | both live |
|---|---|---|---|
| tml | +0.004 [-0.002, +0.012] (n 127) | +0.040 [+0.026, +0.055] (n 164) | +0.084 [+0.064, +0.105] (n 422) |
| dory | +0.000 (n 0) | +0.000 (n 0) | +0.014 [+0.004, +0.025] (n 713) |

- tml dev, cross-fitted difficulty-matched writer effect: eval seed 12102 +0.145 [+0.075, +0.224] (n 206); eval seed 12103 +0.098 [+0.058, +0.162] (n 206).
- dory dev, cross-fitted difficulty-matched writer effect: eval seed 12102 +0.010 [-0.001, +0.023] (n 206); eval seed 12103 +0.015 [+0.005, +0.026] (n 206).

**M0 JS-motion Spearman (natural, equal writer, domain-weighted).** Phase M pooled natural sets and synthetic cells with equal set weight; here natural sets are weighted equally within domain, then domains equally, and synthetic cells are reported separately (m0_by_set.csv), so the pooled values differ from the Phase M table while the per-set rows are comparable.

| model | legacy last-pass | tie-aware matched | matched, no low-entropy | within entropy tertile | within position third | within next-token class |
|---|---|---|---|---|---|---|
| tml | -0.288 [-0.297, -0.280] | +0.338 [+0.330, +0.346] | +0.522 [+0.516, +0.528] | +0.412 [+0.407, +0.417] | +0.327 [+0.320, +0.334] | +0.351 [+0.344, +0.358] |
| dory | -0.072 [-0.078, -0.066] | +0.101 [+0.094, +0.108] | +0.455 [+0.451, +0.459] | +0.454 [+0.450, +0.457] | +0.104 [+0.097, +0.111] | +0.164 [+0.158, +0.170] |
| ouro | -0.131 [-0.145, -0.117] | +0.402 [+0.390, +0.413] | +0.407 [+0.396, +0.418] | +0.300 [+0.290, +0.309] | +0.365 [+0.352, +0.377] | +0.411 [+0.400, +0.422] |

- tml: matched Spearman leave-one-out range +0.207 to +0.352 over 35 LODO/LODomain fits (all positive).
- dory: matched Spearman leave-one-out range +0.048 to +0.144 over 35 LODO/LODomain fits (all positive).
- ouro: matched Spearman leave-one-out range +0.167 to +0.419 over 7 LODO/LODomain fits (all positive).

- M3 dory: top-20 minus random energy +0.043 [+0.042, +0.044]; projected replay reproduces +0.969 [+0.966, +0.973] of the S->D JS (question-level ratio); by set: arlsat +0.051 [+0.048, +0.053], bbh_ld +0.042 [+0.041, +0.044], logiqa +0.042 [+0.039, +0.044], reclor +0.035 [+0.034, +0.037].
- M3 ouro: top-20 minus random energy +0.014 [+0.014, +0.014]; projected replay reproduces +0.873 [+0.859, +0.886] of the S->D JS (question-level ratio); by set: arlsat +0.016 [+0.015, +0.017], bbh_ld +0.014 [+0.013, +0.015], logiqa2 +0.012 [+0.011, +0.013].

**M7 (rollback at one site; primary block B blind).**

| model | cap | rollback - random | rollback - native | random - native | identity - native (null) |
|---|---|---|---|---|---|
| dory | 512 | -0.126 [-0.298, +0.000] | -0.040 [-0.252, +0.182] | +0.085 [+0.000, +0.251] | +0.000 |
| dory | 1024 | +1.669 [-2.380, +5.735] | -0.842 [-4.363, +2.749] | -2.512 [-5.552, +0.434] | +0.000 |
| dory | 2048 | -2.324 [-17.255, +12.575] | -2.681 [-16.345, +11.454] | -0.358 [-12.261, +11.876] | +0.000 |
| tml (diagnostic) | 512 | -1.004 [-2.542, +0.567] | +0.738 [-1.014, +2.550] | +1.742 [+0.149, +3.381] | +0.000 |
| tml (diagnostic) | 1024 | -0.440 [-3.322, +2.669] | +4.357 [+0.736, +8.145] | +4.797 [+2.026, +7.667] | +0.000 |
| tml (diagnostic) | 2048 | -1.442 [-8.692, +5.733] | +6.008 [-2.357, +14.522] | +7.450 [+0.089, +15.095] | +0.000 |

- M7 dory rollback - random at 2,048, leave one family out: without bool -1.111 [-16.725, +14.583], without modaff -6.702 [-25.690, +12.546], without pointer +5.388 [-10.259, +21.150], without swap -4.532 [-22.995, +14.087].
- M7 tml rollback - random at 2,048, leave one family out: without bool -1.768 [-11.987, +8.291], without modaff +0.751 [-7.362, +8.768], without pointer -2.944 [-13.078, +6.940], without swap -3.145 [-9.982, +3.751].
- The Phase M null (identity), random and dose (block C) rows are kept verbatim in m7_null_random_dose_verbatim.csv.

**Declaration audit (200 blinded prefixes, frozen rules, automatic).** Flag rates: J-L v2 0.44, M4 visible-answer 0.575, M7 raw 0.445, M7 hedged 0.195; any rule 0.575, all rules 0.195. Agreement kappa J-L vs M7-hedged 0.4713, J-L vs M4 0.7348. The stored J-L flag is reproduced in 0.94 of prefixes; the mismatches arise because the private sample stores only the last 1,500 characters of each prefix, so an early declaration can fall outside the audited text. Implicit leakage (an answer implied without a declaration) is unresolved: no human or external judge was used.

**Availability.** 1205 model x set x endpoint cells across 5 model labels (availability.csv, availability_wide.csv). Reused questions keep their identity (unit_overlap_prior counts units already seen in an earlier phase for the same model); they are never counted as new confirmations.

Tables and figures: [audit_prefixes.csv](n0/audit_prefixes.csv), [availability.csv](n0/availability.csv), [availability_wide.csv](n0/availability_wide.csv), [l1_breakdown.csv](n0/l1_breakdown.csv), [l1_decomposition.csv](n0/l1_decomposition.csv), [l1_difficulty_matched.csv](n0/l1_difficulty_matched.csv), [l1_lodo.csv](n0/l1_lodo.csv), [l1_outcome_mix.csv](n0/l1_outcome_mix.csv), [m0_by_set.csv](n0/m0_by_set.csv), [m0_lodo.csv](n0/m0_lodo.csv), [m0_matched.csv](n0/m0_matched.csv), [m3_by_set.csv](n0/m3_by_set.csv), [m3_lodo.csv](n0/m3_lodo.csv), [m7_by_cell_seed_cap.csv](n0/m7_by_cell_seed_cap.csv), [m7_leave_one_family_out.csv](n0/m7_leave_one_family_out.csv), [m7_null_random_dose_verbatim.csv](n0/m7_null_random_dose_verbatim.csv), [n0_l1_decomposition.png](n0/n0_l1_decomposition.png), [n0_l1_lodo.png](n0/n0_l1_lodo.png), [n0_m0_lodo.png](n0/n0_m0_lodo.png), [n0_m7_cells.png](n0/n0_m7_cells.png).

### N1 — repair and validation

No N1 results yet.

### N2 — writer benefit outside logic

No N2 results yet.

### N3 — intermediate states

No N3 results yet.

### N4 — top-K concentration in dense models

No N4 results yet.

### N5 — continuous intervention

Tables and figures: [coverage.csv](n5/coverage.csv), [effects.csv](n5/effects.csv), [primary_rows.csv](n5/primary_rows.csv).

### N6 — linking findings

No N6 results yet.

## Verdicts

- **n0**: N0 (lane A): CPU recomputation from existing Phase J-L and M outputs. Historical items, exploratory; prior primaries keep their original status (no post-hoc reclassification). TML intervention/hook rows ran on a runtime that failed validation and are diagnostic; Ouro is exploratory.
  - L1 tml: writer effect +0.128 [+0.103, +0.154] (full) vs +0.179 [+0.137, +0.221] (both-live, answer-free; p 0.0001). It survives the answer-free policy.
  - L1 dory: writer effect +0.014 [+0.004, +0.025] (full) vs +0.008 [-0.002, +0.019] (both-live, answer-free; p 0.14039). It does not survive the answer-free both-live policy (CI includes 0).
  - Dory L1 without its dominant set (bbh_ld): +0.003 [+0.001, +0.007] -> survives (CI above 0).
  - M7 Dory rollback - random (2,048) recomputed: -2.324 [-17.255, +12.575], p 0.75112 (matches the Phase M primary; null remains null by cell, seed and cap; see table).
  - L1 is logic-only: cross-domain writer benefit is untested until N2.
  - Implicit answer leakage: unresolved (automatic explicit-declaration rules only).

## Diagnostic runs and failed gates

- TML: the Phase M backend manifest (outputs/phase_m/manifest/tml_backend.json) records pass = false (every HF variant below the .99 greedy gate). TML intervention results stay diagnostic unless lane B's N1 validation rows for the runtime used all pass (no passing N1 TML rows yet).

## Unsupported and untested hypotheses

- N2-tml: untested as a confirmatory test — unavailable (not yet run).
- N2-dory: untested as a confirmatory test — unavailable (not yet run).
- N2-ouro: untested as a confirmatory test — unavailable (not yet run).
- N5-tml: untested as a confirmatory test — unavailable (not yet run).
- N5-dory: untested as a confirmatory test — unavailable (not yet run).
- N5-ouro: untested as a confirmatory test — unavailable (not yet run).
- A null N5 cannot establish absence of a distributed mechanism; N6 associations are not mediation.

## Outstanding keys and resume commands

- `n1_srv_dory_p4` — running; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} dory 4 n1_srv_dory_p4 'n1_serve.py --task gen --limit 8' 'n1_serve.py --task gen' 'n1_serve.py --task select' 'n1_serve.py --task score --rep a' 'n1_serve.py --task score --rep b'`)
- `n1_srv_tml_p1` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} tml 1 n1_srv_tml_p1 'n1_serve.py --task gen --limit 8' 'n1_serve.py --task gen' 'n1_serve.py --task select' 'n1_serve.py --task score --rep a' 'n1_serve.py --task score --rep b'`)
- `n1_srv_tml_p3` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} tml 3 n1_srv_tml_p3 'n1_serve.py --task gen --limit 8' 'n1_serve.py --task gen' 'n1_serve.py --task select' 'n1_serve.py --task score --rep a' 'n1_serve.py --task score --rep b'`)
- `n1_srv_tml_p5` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} tml 5 n1_srv_tml_p5 'n1_serve.py --task gen --limit 8' 'n1_serve.py --task gen' 'n1_serve.py --task select' 'n1_serve.py --task score --rep a' 'n1_serve.py --task score --rep b'`)
- `n1_gen_ouro_p1` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf_ouro.sh {gpu} n1_gen_ouro_p1 'n1_ouro_gen.py --depth 1 --limit 8' 'n1_ouro_gen.py --depth 1'`)
- `n1_gen_ouro_p2` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf_ouro.sh {gpu} n1_gen_ouro_p2 'n1_ouro_gen.py --depth 2 --limit 8' 'n1_ouro_gen.py --depth 2'`)
- `n1_gen_ouro_p3` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf_ouro.sh {gpu} n1_gen_ouro_p3 'n1_ouro_gen.py --depth 3 --limit 8' 'n1_ouro_gen.py --depth 3'`)
- `n1_gen_ouro_p4` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf_ouro.sh {gpu} n1_gen_ouro_p4 'n1_ouro_gen.py --depth 4 --limit 8' 'n1_ouro_gen.py --depth 4'`)
- `n1_hf_dory_p1` — running; resume: `bash script/phase_n.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} n1_hf_dory_p1 'n1_hf.py --model dory --depth 1 --limit 4' 'n1_hf.py --model dory --depth 1'`)
- `n1_hf_dory_p2` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} n1_hf_dory_p2 'n1_hf.py --model dory --depth 2 --limit 4' 'n1_hf.py --model dory --depth 2'`)
- `n1_hf_dory_p4` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} n1_hf_dory_p4 'n1_hf.py --model dory --depth 4 --limit 4' 'n1_hf.py --model dory --depth 4'`)
- `n1_hf_ouro_p1` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} n1_hf_ouro_p1 'n1_hf.py --model ouro --depth 1 --limit 4' 'n1_hf.py --model ouro --depth 1'`)
- `n1_hf_ouro_p2` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} n1_hf_ouro_p2 'n1_hf.py --model ouro --depth 2 --limit 4' 'n1_hf.py --model ouro --depth 2'`)
- `n1_hf_ouro_p3` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} n1_hf_ouro_p3 'n1_hf.py --model ouro --depth 3 --limit 4' 'n1_hf.py --model ouro --depth 3'`)
- `n1_hf_ouro_p4` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} n1_hf_ouro_p4 'n1_hf.py --model ouro --depth 4 --limit 4' 'n1_hf.py --model ouro --depth 4'`)
- `n1_hf_tml_p1_bf16` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf.sh {gpu} n1_hf_tml_p1_bf16 'n1_hf.py --model tml --depth 1 --limit 4' 'n1_hf.py --model tml --depth 1'`)
- `n1_hf_tml_p3_bf16` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf.sh {gpu} n1_hf_tml_p3_bf16 'n1_hf.py --model tml --depth 3 --limit 4' 'n1_hf.py --model tml --depth 3'`)
- `n1_hf_tml_p5_bf16` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf.sh {gpu} n1_hf_tml_p5_bf16 'n1_hf.py --model tml --depth 5 --limit 4' 'n1_hf.py --model tml --depth 5'`)
- `n2w_dory1` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} dory 1 n2w_dory1 'n2_gen.py --task w --set pilot' 'n2_gen.py --task w --set nat'`)
- `n2w_dory4` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} dory 4 n2w_dory4 'n2_gen.py --task w --set pilot' 'n2_gen.py --task w --set nat'`)
- `n2c_dory1` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} dory 1 n2c_dory1 'n2_gen.py --task c --cuts 512' 'n2_gen.py --task c --cuts 128,2048' 'n2_gen.py --task c --cuts 512 --arms mask,shuffle,replay'`)
- `n2c_dory4` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} dory 4 n2c_dory4 'n2_gen.py --task c --cuts 512' 'n2_gen.py --task c --cuts 128,2048' 'n2_gen.py --task c --cuts 512 --arms mask,shuffle,replay'`)
- `n2m_dory2` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} dory 2 n2m_dory2 'n2_gen.py --task w --set nat --sub20'`)
- `n2s_dory1` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} dory 1 n2s_dory1 'n2_gen.py --task w --set syn'`)
- `n2s_dory4` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} dory 4 n2s_dory4 'n2_gen.py --task w --set syn'`)
- `n2w_tml1` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} tml 1 n2w_tml1 'n2_gen.py --task w --set pilot' 'n2_gen.py --task w --set nat'`)
- `n2w_tml5` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} tml 5 n2w_tml5 'n2_gen.py --task w --set pilot' 'n2_gen.py --task w --set nat'`)
- `n2c_tml1` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} tml 1 n2c_tml1 'n2_gen.py --task c --cuts 512' 'n2_gen.py --task c --cuts 128,2048' 'n2_gen.py --task c --cuts 512 --arms mask,shuffle,replay'`)
- `n2c_tml5` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} tml 5 n2c_tml5 'n2_gen.py --task c --cuts 512' 'n2_gen.py --task c --cuts 128,2048' 'n2_gen.py --task c --cuts 512 --arms mask,shuffle,replay'`)
- `n2m_tml3` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} tml 3 n2m_tml3 'n2_gen.py --task w --set nat --sub20'`)
- `n2s_tml1` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} tml 1 n2s_tml1 'n2_gen.py --task w --set syn'`)
- `n2s_tml5` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} tml 5 n2s_tml5 'n2_gen.py --task w --set syn'`)
- `n2w_ouro1` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf_ouro.sh {gpu} n2w_ouro1 'n2_ouro.py --task w --depth 1 --set pilot' 'n2_ouro.py --task w --depth 1 --set nat --per 10'`)
- `n2w_ouro4` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf_ouro.sh {gpu} n2w_ouro4 'n2_ouro.py --task w --depth 4 --set pilot' 'n2_ouro.py --task w --depth 4 --set nat --per 10'`)
- `n2c_ouro1` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf_ouro.sh {gpu} n2c_ouro1 'n2_ouro.py --task c --depth 1 --per 10'`)
- `n2c_ouro4` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf_ouro.sh {gpu} n2c_ouro4 'n2_ouro.py --task c --depth 4 --per 10'`)
- `n2w2_ouro1` — held (budget: Ouro block 2 (25 per set) released only after the pilot/block-1 throughput check); resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf_ouro.sh {gpu} n2w2_ouro1 'n2_ouro.py --task w --depth 1 --set nat --per 25' 'n2_ouro.py --task c --depth 1 --per 25'`)
- `n2w2_ouro4` — held (budget: Ouro block 2 (25 per set) released only after the pilot/block-1 throughput check); resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf_ouro.sh {gpu} n2w2_ouro4 'n2_ouro.py --task w --depth 4 --set nat --per 25' 'n2_ouro.py --task c --depth 4 --per 25'`)
- `n4_dev_main` — running; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf.sh {gpu} n4_dev_main 'n4_run.py --model qwen3 --task gate --n_gate 6' 'n4_run.py --model qwen3 --task run --limit 6' 'n4_run.py --model qwen3 --task run' 'n4_run.py --model olmo2 --task gate --n_gate 6' 'n4_run.py --model olmo2 --task run' 'n4_run.py --model dory --task gate --n_gate 6' 'n4_run.py --model dory --task run' 'n4_run.py --model phi4m --task gate --n_gate 6' 'n4_run.py --model phi4m --task run'`)
- `n4_dev_ouro` — queued; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf_ouro.sh {gpu} n4_dev_ouro 'n4_run.py --model ouro --task gate --n_gate 6' 'n4_run.py --model ouro --task run'`)
- `n4_syn_main` — held (released after the dev gates pass); resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf.sh {gpu} n4_syn_main 'n4_run.py --model qwen3 --task run --source phase_n_syn' 'n4_run.py --model olmo2 --task run --source phase_n_syn' 'n4_run.py --model dory --task run --source phase_n_syn' 'n4_run.py --model phi4m --task run --source phase_n_syn'`)
- `n4_syn_ouro` — held (released after the dev gates pass); resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf_ouro.sh {gpu} n4_syn_ouro 'n4_run.py --model ouro --task run --source phase_n_syn'`)
- `n5_bench_ouro` — running; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf_ouro.sh {gpu} n5_bench_ouro 'n5_bench.py --model ouro'`)
- CPU analyses: `bash script/phase_n.sh analyze`; report: `bash script/phase_n.sh report` (the wtgn_report job does both every 4 h and pushes results/phase_n).

Deviation sections merged: 3.
