# Phase N | Can a recurrent update change the cost of correct reasoning?

Generated 2027-01-01 03:05 EST by src/n_report.py from whatever has finished ([STATUS](STATUS.md), [deviations](deviations.md), [validation](validation.csv), [coverage](coverage.csv), [costs](costs.csv), [primary](primary.csv), [claims](claims.csv)). Plan: docs/phase-n-cross-model-evidence.md. Prior phases (I, J-L, M) are read-only and exploratory here.

Lanes: 73 completed, 1 held, 1 running. Budget: 90.5 of 96 allocated GPU-hours used since the Phase N start (all wtg_i_* holders, idle included, kept on purpose); active Phase N runner hours 82.0; N5 reserve 38.4 h.

## Primary contrasts (six; two-sided Holm)

| test | contrast | measure | n | estimate | 95% CI | p | Holm p | status | runtime |
|---|---|---|---|---|---|---|---|---|---|
| N2-tml | D_writer_minus_S_writer | p_correct@1024 | 650 | 0.038 | [0.016, 0.060] | 0.0018 | 0.0072 | available | tml_sglang_bf16_native |
| N2-dory | D_writer_minus_S_writer | p_correct@1024 | 650 | 0.037 | [0.016, 0.057] | 0.0009 | 0.0045 | available | dory_vllm_bf16_native |
| N2-ouro | D_writer_minus_S_writer | p_correct@1024 | 132 | 0.257 | [0.184, 0.334] | 0.0001 | 0.0006 | available | ouro_hf_bf16_static_cache |
| N5-tml | rollback32_minus_random32 | fp_suffix_tokens@2048 | 0 |  |  |  | 1.0 | unavailable (not yet run) | TML HF (not validated) |
| N5-dory | rollback32_minus_random32 | fp_suffix_tokens@2048 | 767 | 17.019 | [2.598, 31.163] | 0.0181 | 1.0 | interim (n5_dose_dory not completed; not a final result) | dory_fp32_hf_packed |
| N5-ouro | rollback32_minus_random32 | fp_suffix_tokens@2048 | 400 | 12.374 | [-17.065, 41.903] | 0.4133 | 1.0 | interim (n5_bench_ouro not completed; not a final result) | ouro_fp32_hf_packed_static |

Rows are matched by exact test and measure (N2: P(correct by 1,024 total tokens), D writer minus S writer; N5: suffix tokens to a correct finish with wrong or unfinished charged 2,048, 32-site rollback minus matched random). Unavailable, interim, diagnostic, pending-gate and ambiguous tests enter Holm as p = 1. Non-significance is not equivalence. A negative N5 contrast is not a benefit without the native comparison.

## Claim matrix (paper-ready)

| claim | model | dataset | n | estimate [95% CI] | status | limitation | source |
|---|---|---|---|---|---|---|---|
| N2-tml: natural D-writer minus S-writer P(correct by 1024 total tokens), equal reader weight | tml | natural panel (equal dataset then domain weight) | 650 | 0.038 [0.016, 0.060] | supported (Holm p < .05) | serving runtime; behavior only | primary.csv (primary_parts/n2.csv) |
| N2-dory: natural D-writer minus S-writer P(correct by 1024 total tokens), equal reader weight | dory | natural panel (equal dataset then domain weight) | 650 | 0.037 [0.016, 0.057] | supported (Holm p < .05) | serving runtime; behavior only | primary.csv (primary_parts/n2.csv) |
| N2-ouro: natural D-writer minus S-writer P(correct by 1024 total tokens), equal reader weight | ouro | natural panel (equal dataset then domain weight) | 132 | 0.257 [0.184, 0.334] | supported (Holm p < .05) | serving runtime; behavior only | primary.csv (primary_parts/n2.csv) |
| N5-tml: synthetic blind 32-site rollback minus matched random, suffix tokens to correct (wrong/unfinished = 2048) | tml | synthetic blind (equal family x length) | 0 |  | untested: unavailable (not yet run) | single layer; 32 consecutive sites; TML HF (not validated) | primary.csv (primary_parts/n5.csv) |
| N5-dory: synthetic blind 32-site rollback minus matched random, suffix tokens to correct (wrong/unfinished = 2048) | dory | synthetic blind (equal family x length) | 767 | 17.019 [2.598, 31.163] | untested: interim (n5_dose_dory not completed; not a final result) | single layer; 32 consecutive sites; dory_fp32_hf_packed | primary.csv (primary_parts/n5.csv) |
| N5-ouro: synthetic blind 32-site rollback minus matched random, suffix tokens to correct (wrong/unfinished = 2048) | ouro | synthetic blind (equal family x length) | 400 | 12.374 [-17.065, 41.903] | untested: interim (n5_bench_ouro not completed; not a final result) | single layer; 32 consecutive sites; ouro_fp32_hf_packed_static | primary.csv (primary_parts/n5.csv) |
| N6 cross-model behavior: n2_acc dory minus ouro | dory-ouro | natural | 96 | -0.108 [-0.236, 0.026] | interim (n2w2_ouro4 not completed) | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: n2_acc dory minus tml | dory-tml | natural | 650 | -0.001 [-0.032, 0.029] | available | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: n2_acc ouro minus tml | ouro-tml | natural | 96 | 0.238 [0.133, 0.357] | interim (n2w2_ouro4 not completed) | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: n2_len dory minus ouro | dory-ouro | natural | 96 | 334.022 [-39.838, 693.754] | interim (n2w2_ouro4 not completed) | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: n2_len dory minus tml | dory-tml | natural | 650 | 50.103 [-26.803, 125.976] | available | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: n2_len ouro minus tml | ouro-tml | natural | 96 | -572.285 [-902.288, -274.685] | interim (n2w2_ouro4 not completed) | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: n2_cost dory minus ouro | dory-ouro | natural | 96 | 372.677 [16.860, 697.636] | interim (n2w2_ouro4 not completed) | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: n2_cost dory minus tml | dory-tml | natural | 650 | 8.508 [-77.385, 91.270] | available | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: n2_cost ouro minus tml | ouro-tml | natural | 96 | -600.064 [-944.897, -287.771] | interim (n2w2_ouro4 not completed) | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: wsyn_acc dory minus tml | dory-tml | synthetic | 773 | -0.033 [-0.050, -0.016] | available | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: wsyn_len dory minus tml | dory-tml | synthetic | 773 | 128.520 [40.362, 216.229] | available | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model intervention: n5_rr_cost dory minus ouro | dory-ouro | synthetic | 395 | 6.676 [-29.243, 42.385] | available | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model intervention: n5_rr_succ dory minus ouro | dory-ouro | synthetic | 395 | 0.020 [-0.025, 0.064] | available | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model intervention: n5_rn_cost dory minus ouro | dory-ouro | synthetic | 395 | -0.744 [-37.114, 34.365] | available | same IDs; model difference | results/phase_n/n6/cross_model.csv |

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

**Availability.** 1666 model x set x endpoint cells across 7 model labels (availability.csv, availability_wide.csv). Reused questions keep their identity (unit_overlap_prior counts units already seen in an earlier phase for the same model); they are never counted as new confirmations.

Tables and figures: [audit_prefixes.csv](n0/audit_prefixes.csv), [availability.csv](n0/availability.csv), [availability_wide.csv](n0/availability_wide.csv), [l1_breakdown.csv](n0/l1_breakdown.csv), [l1_decomposition.csv](n0/l1_decomposition.csv), [l1_difficulty_matched.csv](n0/l1_difficulty_matched.csv), [l1_lodo.csv](n0/l1_lodo.csv), [l1_outcome_mix.csv](n0/l1_outcome_mix.csv), [m0_by_set.csv](n0/m0_by_set.csv), [m0_lodo.csv](n0/m0_lodo.csv), [m0_matched.csv](n0/m0_matched.csv), [m3_by_set.csv](n0/m3_by_set.csv), [m3_lodo.csv](n0/m3_lodo.csv), [m7_by_cell_seed_cap.csv](n0/m7_by_cell_seed_cap.csv), [m7_leave_one_family_out.csv](n0/m7_leave_one_family_out.csv), [m7_null_random_dose_verbatim.csv](n0/m7_null_random_dose_verbatim.csv), [n0_l1_decomposition.png](n0/n0_l1_decomposition.png), [n0_l1_lodo.png](n0/n0_l1_lodo.png), [n0_m0_lodo.png](n0/n0_m0_lodo.png), [n0_m7_cells.png](n0/n0_m7_cells.png).

### N1 — repair and validation

Tables and figures: [tails.csv](n1/tails.csv).

### N2 — writer benefit outside logic

*(from verdict_parts/n2.md)*

Run 2027-01-01T02:33. Primary (blind natural IDs, cut 512, readers S/D x 2 seeds):

- tml: D-S writer p_correct@1024 = 0.03807 [0.01605, 0.06049], p=0.0018, n=650 blind IDs (available); by dataset arc:88;asdiv:76;logiqa1:76;logiqa2:82;mmlupro:78;obqa:87;sciq:84;svamp:79
- dory: D-S writer p_correct@1024 = 0.03668 [0.01613, 0.05724], p=0.0009, n=650 blind IDs (available); by dataset arc:88;asdiv:76;logiqa1:76;logiqa2:82;mmlupro:78;obqa:87;sciq:84;svamp:79
- ouro: D-S writer p_correct@1024 = 0.25734 [0.18417, 0.33431], p=0.0001, n=132 blind IDs (available); by dataset arc:22;asdiv:19;logiqa1:9;logiqa2:13;mmlupro:12;obqa:17;sciq:21;svamp:19

Secondary tables: results/phase_n/n2/{contrasts,decomposition,lodo,arms,arm_length,native_writer,outcomes,coverage}.csv

Tables and figures: [arm_length.csv](n2/arm_length.csv), [arms.csv](n2/arms.csv), [contrasts.csv](n2/contrasts.csv), [coverage.csv](n2/coverage.csv), [decomposition.csv](n2/decomposition.csv), [lodo.csv](n2/lodo.csv), [native_writer.csv](n2/native_writer.csv), [outcomes.csv](n2/outcomes.csv), [progress.csv](n2/progress.csv), [success_vs_budget.png](n2/success_vs_budget.png).

### N3 — intermediate states

*(from verdict_parts/n3_n4.md)*

**Canonical-prefix counterfactual readout** (`n3/canon_readout.csv`, `fig_canon_readout.png`).
- Sample: 400 blind synthetic bases (25 per family × length cell) × 2 worlds = 800 texts per model and depth.
- The readout is the full-sequence log-likelihood of candidate values with the correct whole-prefix cache.
- Pre-mention cuts exclude visible answers: 26.1% of candidates were excluded, identically for every model.
- In the D−S table below, each cell shows estimate, [95% CI], p, q.

| measure | Dory 4−1 (n=400) | Ouro 4−1 (n=400) | TML 5−1, native readout (n=400) |
|---|---|---|---|
| next state preferred **before** the update (`pre_correct`) | +.124 [.105, .144], p 1e-4, q 1e-4 | +.362 [.348, .377], 1e-4, 1e-4 | +.342 [.327, .357], 1e-4, 1e-4 |
| same, length-matched foils | +.125 [.106, .144], 1e-4 | +.359 [.344, .374], 1e-4 | +.342 [.327, .357], 1e-4 |
| per-token margin before the update | +.52 [.45, .59], 1e-4 | +1.14 [1.10, 1.18], 1e-4 | +1.62 [1.58, 1.66], 1e-4 |
| false confidence before the update (foil ≥ .9 share) | −.188 [−.199, −.177], 1e-4 | −.375 [−.386, −.365], 1e-4 | −.410 [−.423, −.397], 1e-4 |
| next state preferred at first mention | +.026 [.021, .031], 1e-4 | +.093 [.085, .100], 1e-4 | +.048 [.043, .053], 1e-4 |
| next state preferred after mention | +.0019 [.0007, .0033], p .005, q .005 | +.0064 [.0046, .0085], 1e-4 | **−.0005** [−.0011, −.0001], p .028, q .031 |
| counterfactual: both worlds prefer their own mid state, before the update (n=277) | +.046 [.003, .093], p .045, q .049 | +.366 [.272, .415], 1e-4 | +.130 [.088, .180], 1e-4 |
| counterfactual, at mention | **−.020** [−.038, −.003], p .032, q .034 | +.078 [.048, .108], 1e-4 | +.008 [−.018, .033], p .59, q .61 (null) |
| counterfactual tracking strength after mention (nats) | +.44 [.31, .58], 1e-4 | −.07 [−.26, .11], p .42, q .44 (null) | +.69 [.56, .83], 1e-4 |
| first stable correct answer readout (fraction of updates) | **−.032** [−.047, −.018], 1e-4 (D earlier) | +.035 [.013, .058], p .003, q .003 (D later, n=355 with a stable readout at both depths) | −.008 [−.017, .002], p .12, q .13 (null) |
| answer false confidence | +.009 [−.001, .018], p .077, q .082 (null) | +.113 [.101, .126], 1e-4 | +.033 [.022, .044], 1e-4 |
| final answer readout correct | +.004 [0, .009], p .12 (null, ceiling .99) | +.158 [.138, .178], 1e-4 | 0 (ceiling 1.0) |

Levels at S→D:
- **Before the update:** Dory .231→.355, Ouro .175→.537, TML .316→.658. Chance over three candidates is ≈ .33, so S is at or below chance and D is above it.
- **At first mention:** Dory .817→.843, Ouro .732→.825, TML .785→.833.
- **After mention:** ≥ .989 everywhere.
- **Pre-update false confidence at S:** Dory .53, Ouro .51, TML .49. At D: .35, .14, .08.

**Writer-trace state accounting** (`n3/writer_accounting.csv`).
- Method: the H1 parser and the H2 rule, applied to lane C's N2 synthetic S/D writers (960 bases per model, world A, seed 14101). All 3,840 traces parsed and none failed.
- H2 equivalence rule: the 98.75% interval of D−S coverage must lie inside ±3 pp.

| measure (all pairs, all families) | Dory 4 vs 1 (n=960) | TML 5 vs 1 (n=960) |
|---|---|---|
| explicit state coverage, D−S | +.14 pp [−1.23, +1.49], p .84, q .85. 98.75% CI [−1.6, +1.9]: **equivalent within ±3 pp** | +2.2 pp [+0.2, +4.1], p .030, q .032. 98.75% CI [−0.3, +4.7]: **not equivalent** |
| coverage, paired correct uncapped | −.15 pp [−1.44, +1.08]: equivalent (98.75% CI [−1.7, +1.4]) | +.7 pp [−1.3, +2.6], p .50. 98.75% CI [−1.7, +3.1]: not equivalent (interval too wide) |
| coverage, audit-passing families (modaff, bool) | +.2 pp [−1.5, +2.0]: equivalent | +3.2 pp [+0.7, +5.8], p .015, q .016: not equivalent |
| first-update tokens per aligned update, S−D | +.07 [−.65, +.80], p .86 (null) | +.07 [−.60, +.74], p .82 (null) |
| repeated updates per problem, D−S | −4.0 [−5.2, −2.8], 1e-4 | −1.9 [−2.5, −1.4], 1e-4 |
| wrong steps per problem, D−S | −.55 [−1.00, −.12], p .015, q .016 | −.51 [−.76, −.25], p 4e-4, q 4e-4 |
| corrected steps, D−S | −.14 [−.26, −.02], p .024, q .025 | −.20 [−.28, −.14], 1e-4 |
| reasoning tokens, S−D | +312 [240, 386], 1e-4 | +151 [118, 187], 1e-4 |
| accuracy, D−S | +.009 [0, .019], p .059, q .063 (null) | +.040 [.028, .052], 1e-4 |

Coverage levels: Dory .960 (S) vs .962 (D); TML .908 (S) vs .930 (D). Compared with Phase H H2 (TML +1.0 pp inside ±3; Dory −1.0 pp inside ±3):
- Dory's equivalence replicates.
- TML's does not. The N3 D−S estimate is larger (+2.2 pp) and its 98.75% interval crosses +3 pp. It is not equivalent, and it is also not a demonstrated >3 pp difference.

Tables and figures: [canon_readout.csv](n3/canon_readout.csv), [writer_accounting.csv](n3/writer_accounting.csv), [fig_canon_readout.png](n3/fig_canon_readout.png).

### N4 — top-K concentration in dense models

*(from verdict_parts/n3_n4.md)*

**Panels.** Teacher-forced identical text, with 32 common word-boundary sites per text.
- Synthetic: 400 neutral-solver texts, 25 per family × length cell.
- Natural: 320 texts written by Dory-4, 40 per actual set (arc, asdiv, logiqa1, logiqa2, mmlupro, obqa, sciq, svamp).

**Models.** Recurrent Dory (1/2/4) and Ouro (1/2/3/4). Dense Qwen3-4B, OLMo-2-7B-Instruct and Phi-4-mini.

**Boundary exclusions.** Natural: 320 of 231,989 candidates. Synthetic: 400 of 58,600. Details are in `n4/panel_*_summary.json`.

**Sites.** Near-zero sites (JS < 1e-4) are excluded from the main ratio and reported separately.

**Measure.** The ratio is 1 − ΣJS_proj / ΣJS(X, Y) at K=20. Natural and synthetic panels are never pooled.

| pair | Dory | Ouro | Qwen3 | OLMo-2 | Phi-4-mini |
|---|---|---|---|---|---|
| synthetic: native S→D | .952 [.947, .957] (JS .010) | .820 [.806, .834] (JS .049) | – | – | – |
| synthetic: perturbation ε=.2 | .983 [.977, .988] | .955 [.951, .958] | .998 [.997, .999] | .982 [.979, .985] | .472 [.415, .545] |
| synthetic: perturbation ε=.05 | .978 | .962 | .998 | .985 | .950 |
| synthetic: lens 90% | .109 (JS .67) | .269 (JS .67) | .895 (JS .16) | .926 (JS .11) | .252 (JS .55) |
| natural: native S→D | .952 [.943, .958] (JS .011) | .550 [.541, .559] (JS .136) | – | – | – |
| natural: perturbation ε=.2 | .955 [.949, .959] | .830 [.826, .835] | .948 [.910, .969] | .834 [.828, .839] | .658 [.626, .683] |
| natural: lens 90% | .238 (JS .65) | .406 (JS .60) | .875 (JS .20) | .741 (JS .19) | .237 (JS .57) |
| equal-rank random control (every pair) | ≤ .016 | ≤ .015 | ≤ .026 | ≤ .013 | ≤ .003 |

Prespecified contrasts (`n4/contrasts_phase_n_{syn,nat}.csv`; K=20 shown; K=5 and K=100 are in the CSVs):

- **Top-K minus each control (random, frequency-matched, entropy-matched site, label-shuffled, fixed dev subset, previous position), for every model and pair.**
  - Synthetic: 519 of 576 are positive with q_lane ≤ .05, 50 are negative and 7 are null. Natural: 535 positive, 28 negative, 13 null.
  - Every negative contrast is a raw-lens pair, mostly the fixed dev subset against lens 50–90% on Dory, OLMo-2, Qwen3, Ouro and Phi-4-mini. There the lens change is near-maximal (JS ≈ .55–.69) and unconcentrated.
  - Every null but one is a lens pair with ratio ≈ 0 (Dory lens 50/75, Phi-4-mini lens 50, OLMo-2 lens 50). The exception is Qwen3 ε=.05 vs previous position at K=5 (natural, q .36).
  - **No native-depth or perturbation pair has a negative or null top-minus-control contrast.**
  - Recurrent native S→D, top minus random: Dory +.940 [.934, .945] (synthetic) and +.939 [.931, .946] (natural). Ouro +.806 [.792, .821] (synthetic) and +.538 [.528, .547] (natural). All have p 1e-4.
  - Positive but much smaller than the top-K ratio: the fixed dev subset (natural: Dory lens90 fixed .39 is *above* top .24; Phi-4-mini fixed is negative) and the previous-position subset (Dory S→D prev .23–.28 natural).
- **Each model and pair minus the Dory native S→D ratio (estimate, [CI], p, q).**
  - Dense perturbation controls reach the same level:
    - synthetic: Qwen3 ε=.2 +.046 [.041, .051]; OLMo-2 +.030 [.024, .036]; Phi-4-mini ε=.05 −.002 [−.008, .004], p .53, q .54 (null); Phi-4-mini ε=.2 −.48 [−.54, −.41];
    - natural: Qwen3 ε=.2 −.004 [−.045, .022], p .75, q .77 (null); Qwen3 ε=.05 −.13 [−.27, .02], p .43 (null); OLMo-2 −.118 [−.127, −.108]; Phi-4-mini −.29 [−.33, −.27], all 1e-4.
  - Dory's own perturbation controls: synthetic ε=.2 +.031 [.024, .038]; natural ε=.2 +.003 [−.005, .012], p .50 (null).
  - Dense 90% lens pairs are lower: Qwen3 −.057 (synthetic) / −.077 (natural); OLMo-2 −.026 / −.211; Phi-4-mini −.70 / −.71; all 1e-4. Their baseline JS is 10–60× larger.
- **Each model and pair minus the Ouro native S→D ratio.** Ouro S→D is *lower* than every perturbation control, its own and the dense models':
  - synthetic +.13 to +.18;
  - natural +.11 to +.40;
  - exceptions: Phi-4-mini ε=.2 on synthetic (−.35) and lens pairs (−.14 to −.71);
  - all 1e-4.
- **JS strata.** Matched baseline JS [1e-3, 1e-2) is in `n4/strata_*.csv` and `fig_strata_js_*`.
  - Synthetic: Dory S→D .978, Ouro S→D .937, Qwen3 ε=.2 .997, OLMo-2 .971, Phi-4-mini .931.
  - Natural: Dory .975, Ouro .876, Qwen3 .958, OLMo-2 .811, Phi-4-mini .655.
  - Inside the same JS band the dense within-model controls span the recurrent values.
- **Identity.** Ouro lens 75% is identical to Ouro native 3→4, because 75% of the unrolled calls at depth 4 is the end of loop 3. It is kept as a check, not as an independent pair.

Tables and figures: [concentration_phase_m_dev.csv](n4/concentration_phase_m_dev.csv), [concentration_phase_n_nat.csv](n4/concentration_phase_n_nat.csv), [concentration_phase_n_syn.csv](n4/concentration_phase_n_syn.csv), [contrasts_phase_m_dev.csv](n4/contrasts_phase_m_dev.csv), [contrasts_phase_n_nat.csv](n4/contrasts_phase_n_nat.csv), [contrasts_phase_n_syn.csv](n4/contrasts_phase_n_syn.csv), [strata_phase_m_dev.csv](n4/strata_phase_m_dev.csv), [strata_phase_n_nat.csv](n4/strata_phase_n_nat.csv), [strata_phase_n_syn.csv](n4/strata_phase_n_syn.csv), [fig_energy_K20_natural_phase_m_dev.png](n4/fig_energy_K20_natural_phase_m_dev.png), [fig_energy_K20_natural_phase_n_nat.png](n4/fig_energy_K20_natural_phase_n_nat.png), [fig_energy_K20_synthetic_phase_m_dev.png](n4/fig_energy_K20_synthetic_phase_m_dev.png), [fig_energy_K20_synthetic_phase_n_syn.png](n4/fig_energy_K20_synthetic_phase_n_syn.png), [fig_ratio_K100_natural_phase_m_dev.png](n4/fig_ratio_K100_natural_phase_m_dev.png), [fig_ratio_K100_natural_phase_n_nat.png](n4/fig_ratio_K100_natural_phase_n_nat.png), [fig_ratio_K100_synthetic_phase_m_dev.png](n4/fig_ratio_K100_synthetic_phase_m_dev.png), [fig_ratio_K100_synthetic_phase_n_syn.png](n4/fig_ratio_K100_synthetic_phase_n_syn.png), [fig_ratio_K20_natural_phase_m_dev.png](n4/fig_ratio_K20_natural_phase_m_dev.png), [fig_ratio_K20_natural_phase_n_nat.png](n4/fig_ratio_K20_natural_phase_n_nat.png), [fig_ratio_K20_synthetic_phase_m_dev.png](n4/fig_ratio_K20_synthetic_phase_m_dev.png), [fig_ratio_K20_synthetic_phase_n_syn.png](n4/fig_ratio_K20_synthetic_phase_n_syn.png), [fig_ratio_K5_natural_phase_m_dev.png](n4/fig_ratio_K5_natural_phase_m_dev.png), [fig_ratio_K5_natural_phase_n_nat.png](n4/fig_ratio_K5_natural_phase_n_nat.png), [fig_ratio_K5_synthetic_phase_m_dev.png](n4/fig_ratio_K5_synthetic_phase_m_dev.png), [fig_ratio_K5_synthetic_phase_n_syn.png](n4/fig_ratio_K5_synthetic_phase_n_syn.png), [fig_strata_js_natural_phase_m_dev.png](n4/fig_strata_js_natural_phase_m_dev.png), [fig_strata_js_natural_phase_n_nat.png](n4/fig_strata_js_natural_phase_n_nat.png), [fig_strata_js_synthetic_phase_m_dev.png](n4/fig_strata_js_synthetic_phase_m_dev.png), [fig_strata_js_synthetic_phase_n_syn.png](n4/fig_strata_js_synthetic_phase_n_syn.png).

### N5 — continuous intervention

*(from verdict_parts/n5.md)*

Status 2026-12-31 06:10 EST: gates and dev pilots are done. The blind core has not started; it waits for the prefix freeze and the dated manifest commit. No blind outcome exists yet.

**Mechanics and integrity**

Determinism and integrity gate (results/phase_n/n5/det_<model>.json): 6 Phase M7 dev items per model, fp32 HF, D = 4. The edit is at the pass-4 output of the middle core block: Dory layer 17, Ouro layer 23.

| check | Dory | Ouro |
|---|---|---|
| identity − native, every step and every cache slot | exactly 0 | exactly 0 |
| edit timing (32 sites at steps 0–31, as intended) | exact | exact |
| full rollback: \|\|delta\|\| = \|\|u\|\| | yes | yes |
| one-shot vs chunked prefill, max \|Δlogit\| | 8.6e-5 | 1.4e-5 |
| packed vs unpacked decode, max \|Δlogit\| (gate ≤ 1e-3; Ouro unpacked is the official cache) | 2.4e-4 | 8.7e-4 |
| prune == no-prune | yes | yes |
| native repeated in a different pack composition, 128 sampled tokens | identical | identical |

- With teacher-forced identical text, every cache slot upstream of the edit is bit-identical. That covers passes 1–3 and pass-4 layers up to the edit layer, at all positions. Every earlier position is bit-identical too.
- Only the downstream slots change: 18 for Dory (pass-4 layers 18–27 and coda layers 28–35) and 24 for Ouro (pass-4 layers 24–47).
- The entries written at the edited positions persist through later decode steps.

**Recovery under fixed text**

- Inside the 32-site window, rollback moves next-token JS by .0025 (Dory) and .016 (Ouro).
- The norm-matched random edit moves it by .0011 and .013.
- At the first step after the window, JS falls back to about 3e-8 (Dory) and 3e-6 (Ouro).
- So the edited cache entries carry almost no influence forward when the text is held fixed. Any downstream effect of the edit has to come from the tokens it changes.

**Dev pilots (Phase M7 dev items; mechanics and throughput only, never evidence)**

- Dory: 16 items, 14 rows each, about 72 s per item at 4 items per pack.
- Ouro: 8 items, about 140 s per item at 1 item per pack.
- For arm-level matching of immediate JS, rollback32 lies between random ×1 and random ×2 for both models (Dory .0028 vs .0013 / .011; Ouro .020 vs .005 / .039).

Tables and figures: [coverage.csv](n5/coverage.csv), [effects.csv](n5/effects.csv), [primary_rows.csv](n5/primary_rows.csv), [n5_core.png](n5/n5_core.png), [n5_dose.png](n5/n5_dose.png).

### N6 — linking findings

*(from verdict_parts/n6.md)*

Run 2027-01-01 00:45 EST (src/n6_link.py; rerun picks up whatever exists). Blind common-ledger IDs only, stress sets excluded.
All estimates are descriptive within-dataset associations (slope of the outcome per 1 SD of the predictor; datasets equal within domain, domains equal; synthetic cells equal), cluster bootstrap 10,000 draws seed 417, BH within lane over every inferential N6 row. They are not mediation and not causal.

**Inputs and runtime validity**

| panel | model | source | status | runtime |
|---|---|---|---|---|
| natural | dory | n2 | available | dory_vllm_bf16_native (native generation, behavior) |
| natural | dory | n4 | available | n4_fp32_hooks (N4 gates pass); depth 4 B=1 only |
| natural | dory | n5 | available | dory_fp32_hf_packed (N5 gate pass; packed vs B=1 checked; depth 4 B=1-only in N1) |
| natural | ouro | n2 | interim (n2w2_ouro4 not completed) | ouro_hf_bf16_static_cache (native generation, behavior) |
| natural | ouro | n4 | available | n4_fp32_hooks (N4 gates pass); depth 4 B=1 only |
| natural | tml | n2 | available | tml_sglang_bf16_native (native generation, behavior) |
| synthetic | dory | n3 | available | dory_hf_fp32_readout d1/d4; depth 4 validated at B=1 only (N1 batch gate fails) |
| synthetic | dory | n4 | available | n4_fp32_hooks (N4 gates pass); depth 4 B=1 only |
| synthetic | dory | n5 | available | dory_fp32_hf_packed (N5 gate pass; packed vs B=1 checked; depth 4 B=1-only in N1) |
| synthetic | dory | wsyn | available | N2 native synthetic writers; H1 parser (swap recall .895 exploratory, pointer recall unverified); parser errors 0 |
| synthetic | ouro | n3 | available | ouro_hf_fp32_readout d1/d4; depth 4 validated at B=1 only (N1 batch gate fails) |
| synthetic | ouro | n4 | available | n4_fp32_hooks (N4 gates pass); depth 4 B=1 only |
| synthetic | ouro | n5 | available | ouro_fp32_hf_packed_static (N5 gate pass; packed vs B=1 checked; depth 4 B=1-only in N1) |
| synthetic | tml | n3 | diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated; N1 TML gates fail) | tml_sglang_native_teacher_forced_readout |
| synthetic | tml | wsyn | available | N2 native synthetic writers; H1 parser (swap recall .895 exploratory, pointer recall unverified); parser errors 0 |

N2 per-ID recomputation check against lane C's outputs/phase_n/n2/per_id.jsonl (p_correct@1024, D-S): dory 650 IDs, max |diff| 0.0; ouro 65 IDs, max |diff| 0.0; tml 650 IDs, max |diff| 0.0 (Ouro differences are expected while its N2 lanes run: per_id.jsonl is a snapshot).

**Predictor -> outcome links** (adjusted spec): 157 links; 0 with BH q < .05; 157 null or unresolved. Raw-spec rows, per-domain and leave-one-domain-out estimates are in links.csv / links_lodo.csv.

| panel | model | predictor | outcome (measure) | estimate [95% CI], p, q, n | datasets | LODO stable | status |
|---|---|---|---|---|---|---|---|
| natural | dory | n5_u0 | n2_acc (accuracy) | -0.00356 [-0.03657, 0.02769], p=0.83262, q=0.98447, n=320 | 8 | True (4/4) | available |
| natural | dory | n5_u0 | n2_len (length) | 44.08529 [-16.45401, 122.11588], p=0.20178, q=0.98447, n=320 | 8 | True (4/4) | available |
| natural | dory | n5_u0 | n2_cost (composite) | 41.55229 [-17.63425, 119.97681], p=0.22518, q=0.98447, n=320 | 8 | True (4/4) | available |
| natural | dory | n5_u0 | n5_rr_cost@s14103 (composite) | 15.2316 [-21.70888, 62.28143], p=0.47375, q=0.98447, n=320 | 8 | True (4/4) | available |
| natural | dory | n5_u0 | n5_rr_succ@s14103 (accuracy) | 0.00152 [-0.02802, 0.03437], p=0.91781, q=0.98447, n=320 | 8 | False (2/4) | available |
| natural | dory | n5_u0 | n5_rr_len@s14103 (length) | 15.03195 [-21.89399, 62.12663], p=0.47895, q=0.98447, n=320 | 8 | True (4/4) | available |
| natural | dory | n5_u0 | n5_rn_cost@s14103 (composite) | 2.71581 [-32.32472, 33.83199], p=0.86091, q=0.98447, n=320 | 8 | False (3/4) | available |
| natural | dory | n5_u0 | n5_rn_succ@s14103 (accuracy) | 0.01445 [-0.01451, 0.05294], p=0.37746, q=0.98447, n=320 | 8 | True (4/4) | available |
| natural | dory | n5_u0 | n5_nat_succ@s14103 (accuracy) | 0.03493 [-0.00772, 0.08115], p=0.11759, q=0.98447, n=320 | 8 | True (4/4) | available |
| natural | dory | n5_u0 | n5_nat_len@s14103 (length) | -37.98995 [-89.69637, 10.4053], p=0.13279, q=0.98447, n=320 | 8 | True (4/4) | available |
| natural | dory | n4_conc20 | n2_acc (accuracy) | 0.01791 [-0.01922, 0.05294], p=0.25107, q=0.98447, n=271 | 8 | True (4/4) | available; shared trace |
| natural | dory | n4_conc20 | n2_len (length) | 3.19035 [-122.10848, 127.35756], p=0.9521, q=0.98447, n=271 | 8 | False (2/4) | available; shared trace |
| natural | dory | n4_conc20 | n2_cost (composite) | 4.74802 [-120.29202, 129.08827], p=0.92681, q=0.98447, n=271 | 8 | False (2/4) | available; shared trace |
| natural | dory | n4_conc20 | n5_rr_cost (composite) | 13.54408 [-28.3788, 86.85373], p=0.55454, q=0.98447, n=138 | 8 | True (4/4) | available |
| natural | dory | n4_conc20 | n5_rr_succ (accuracy) | 0.01421 [-0.0599, 0.06754], p=0.58774, q=0.98447, n=138 | 8 | False (3/4) | available |
| natural | dory | n4_conc20 | n5_rr_len (length) | 13.81451 [-28.28943, 87.27363], p=0.54555, q=0.98447, n=138 | 8 | True (4/4) | available |
| natural | dory | n4_conc20 | n5_rn_cost (composite) | 20.1875 [-33.24237, 85.35326], p=0.40126, q=0.98447, n=138 | 8 | True (4/4) | available |
| natural | dory | n4_conc20 | n5_rn_succ (accuracy) | 0.00185 [-0.06465, 0.08825], p=0.9523, q=0.98447, n=138 | 8 | False (2/4) | available |
| natural | dory | n4_conc20 | n5_nat_succ (accuracy) | 0.06612 [-0.04758, 0.19358], p=0.24258, q=0.98447, n=138 | 8 | True (4/4) | available |
| natural | dory | n4_conc20 | n5_nat_len (length) | -96.2489 [-285.41298, 24.53104], p=0.19538, q=0.98447, n=138 | 8 | True (4/4) | available |
| natural | dory | n4_entX | n2_acc (accuracy) | -0.02272 [-0.05305, 0.00793], p=0.14659, q=0.98447, n=271 | 8 | True (4/4) | available; shared trace |
| natural | dory | n4_entX | n2_len (length) | 61.70154 [-63.40426, 176.19107], p=0.27977, q=0.98447, n=271 | 8 | True (4/4) | available; shared trace |
| natural | dory | n4_entX | n2_cost (composite) | 58.01748 [-66.3272, 171.5214], p=0.30687, q=0.98447, n=271 | 8 | True (4/4) | available; shared trace |
| natural | dory | n4_entX | n5_rr_cost (composite) | -3.51202 [-54.9099, 53.5989], p=0.85621, q=0.98447, n=138 | 8 | False (3/4) | available |
| natural | dory | n4_entX | n5_rr_succ (accuracy) | -0.00455 [-0.05829, 0.04868], p=0.82692, q=0.98447, n=138 | 8 | False (2/4) | available |
| natural | dory | n4_entX | n5_rr_len (length) | -4.0845 [-55.37307, 53.20637], p=0.83502, q=0.98447, n=138 | 8 | False (3/4) | available |
| natural | dory | n4_entX | n5_rn_cost (composite) | 2.81527 [-41.77713, 58.47511], p=0.88211, q=0.98447, n=138 | 8 | False (2/4) | available |
| natural | dory | n4_entX | n5_rn_succ (accuracy) | -0.01069 [-0.0702, 0.06042], p=0.66503, q=0.98447, n=138 | 8 | True (4/4) | available |
| natural | dory | n4_entX | n5_nat_succ (accuracy) | -0.00738 [-0.12647, 0.1293], p=0.87901, q=0.98447, n=138 | 8 | False (3/4) | available |
| natural | dory | n4_entX | n5_nat_len (length) | 73.93721 [-56.45252, 194.92747], p=0.20648, q=0.98447, n=138 | 8 | True (4/4) | available |
| synthetic | dory | n3_answer_b0 | wsyn_acc (accuracy) | 0.00175 [-0.01468, 0.01638], p=0.80512, q=0.98447, n=322 | 16 | True (4/4) | available |
| synthetic | dory | n3_answer_b0 | wsyn_len (length) | -132.07543 [-268.1703, 42.73114], p=0.10829, q=0.98447, n=322 | 16 | True (4/4) | available |
| synthetic | dory | n3_answer_b0 | n5_rr_cost (composite) | -24.65045 [-53.65843, 2.70243], p=0.08859, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_answer_b0 | n5_rr_succ (accuracy) | 0.00424 [-0.03954, 0.05677], p=0.86101, q=0.98447, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n3_answer_b0 | n5_rr_len (length) | -25.1769 [-54.21763, 1.9691], p=0.07999, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_answer_b0 | n5_rn_cost (composite) | 12.10424 [-14.29647, 36.94536], p=0.34527, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_answer_b0 | n5_rn_succ (accuracy) | -0.0091 [-0.04534, 0.0344], p=0.64024, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_answer_b0 | n5_nat_succ (accuracy) | 0.00597 [-0.01703, 0.03179], p=0.60174, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_answer_b0 | n5_nat_len (length) | -21.6102 [-43.631, 1.14809], p=0.05789, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n5_u0 | wsyn_acc (accuracy) | -0.0061 [-0.02161, 0.00817], p=0.35456, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n5_u0 | wsyn_len (length) | -102.83341 [-260.50926, 30.76833], p=0.15618, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n5_u0 | n5_rr_cost@s14103 (composite) | -35.2902 [-81.31246, 9.24773], p=0.12429, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n5_u0 | n5_rr_succ@s14103 (accuracy) | 0.01525 [-0.05026, 0.08193], p=0.64964, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n5_u0 | n5_rr_len@s14103 (length) | -37.67014 [-84.1755, 6.85498], p=0.10369, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n5_u0 | n5_rn_cost@s14103 (composite) | 4.9056 [-31.09208, 43.80879], p=0.79702, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n5_u0 | n5_rn_succ@s14103 (accuracy) | 0.00498 [-0.0667, 0.07097], p=0.88341, q=0.98447, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n5_u0 | n5_nat_succ@s14103 (accuracy) | 0.01226 [-0.03545, 0.06362], p=0.62234, q=0.98447, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n5_u0 | n5_nat_len@s14103 (length) | -18.76257 [-47.74367, 9.09049], p=0.18968, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_cov_pre | wsyn_acc (accuracy) | 0.00057 [-0.02102, 0.02704], p=0.954, q=0.98447, n=322 | 16 | False (3/4) | available |
| synthetic | dory | n3_cov_pre | wsyn_len (length) | -20.27671 [-185.24265, 153.17604], p=0.80652, q=0.98447, n=322 | 16 | False (2/4) | available |
| synthetic | dory | n3_cov_pre | n5_rr_cost (composite) | 10.53702 [-20.69354, 67.72588], p=0.54485, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_cov_pre | n5_rr_succ (accuracy) | 0.01512 [-0.06141, 0.05394], p=0.48575, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_cov_pre | n5_rr_len (length) | 9.35258 [-22.24548, 66.51539], p=0.59444, q=0.98447, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n3_cov_pre | n5_rn_cost (composite) | 9.55335 [-14.80243, 66.40825], p=0.53485, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_cov_pre | n5_rn_succ (accuracy) | -0.00221 [-0.04989, 0.03484], p=0.91471, q=0.98447, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n3_cov_pre | n5_nat_succ (accuracy) | -0.00088 [-0.02347, 0.02866], p=0.94211, q=0.98447, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n3_cov_pre | n5_nat_len (length) | 5.77972 [-25.82672, 29.85813], p=0.63294, q=0.98447, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n3_cov_post | wsyn_acc (accuracy) | 0.11759 [-0.05096, 0.23878], p=0.36926, q=0.98447, n=111 | 6 | False (1/2) | available |
| synthetic | dory | n3_cov_post | wsyn_len (length) | 548.63527 [-224.19884, 1152.24552], p=0.31947, q=0.98447, n=111 | 6 | False (1/2) | available |
| synthetic | dory | n3_cov_post | n5_rr_cost (composite) | 4.03722 [-12.15501, 44.58544], p=0.71233, q=0.98447, n=111 | 6 | False (2/2) | available |
| synthetic | dory | n3_cov_post | n5_rr_succ (accuracy) | -0.01843 [-0.0415, 0.01359], p=0.32207, q=0.98447, n=111 | 6 | False (1/2) | available |
| synthetic | dory | n3_cov_post | n5_rr_len (length) | 4.03722 [-12.15501, 44.58544], p=0.71233, q=0.98447, n=111 | 6 | False (2/2) | available |
| synthetic | dory | n3_cov_post | n5_rn_cost (composite) | -2.26333 [-21.23663, 11.41504], p=0.74503, q=0.98447, n=111 | 6 | False (1/2) | available |
| synthetic | dory | n3_cov_post | n5_rn_succ (accuracy) | -0.02513 [-0.04566, 0.01333], p=0.27557, q=0.98447, n=111 | 6 | False (1/2) | available |
| synthetic | dory | n3_cov_post | n5_nat_succ (accuracy) | 0.01127 [-0.01888, 0.0241], p=0.44186, q=0.98447, n=111 | 6 | False (1/2) | available |
| synthetic | dory | n3_cov_post | n5_nat_len (length) | 7.76869 [-58.79093, 53.13672], p=0.76722, q=0.98447, n=111 | 6 | False (1/2) | available |
| synthetic | dory | n3_align | wsyn_acc (accuracy) | 0.00599 [-0.01319, 0.02858], p=0.55194, q=0.98447, n=322 | 16 | False (3/4) | available |
| synthetic | dory | n3_align | wsyn_len (length) | -48.98782 [-197.15754, 100.91296], p=0.49705, q=0.98447, n=322 | 16 | False (3/4) | available |
| synthetic | dory | n3_align | n5_rr_cost (composite) | 12.11102 [-19.28696, 45.96729], p=0.45565, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_align | n5_rr_succ (accuracy) | -0.01276 [-0.05573, 0.02963], p=0.54915, q=0.98447, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n3_align | n5_rr_len (length) | 13.56752 [-17.55832, 47.39009], p=0.40016, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_align | n5_rn_cost (composite) | -0.95029 [-27.97568, 23.89189], p=0.94331, q=0.98447, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n3_align | n5_rn_succ (accuracy) | 0.00175 [-0.03671, 0.03942], p=0.92111, q=0.98447, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n3_align | n5_nat_succ (accuracy) | -0.00649 [-0.03301, 0.01845], p=0.60294, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_align | n5_nat_len (length) | 2.78837 [-19.24956, 27.56898], p=0.81092, q=0.98447, n=321 | 16 | False (3/4) | available |
| synthetic | dory | wsyn_cov_D | n5_rr_cost (composite) | -18.03691 [-133.35284, 43.64618], p=0.37726, q=0.98447, n=172 | 9 | True (3/3) | available |
| synthetic | dory | wsyn_cov_D | n5_rr_succ (accuracy) | -0.01227 [-0.12817, 0.14155], p=0.75382, q=0.98447, n=172 | 9 | False (2/3) | available |
| synthetic | dory | wsyn_cov_D | n5_rr_len (length) | -17.80105 [-133.98204, 46.54109], p=0.37976, q=0.98447, n=172 | 9 | True (3/3) | available |
| synthetic | dory | wsyn_cov_D | n5_rn_cost (composite) | -1.09038 [-90.94928, 29.59054], p=0.94201, q=0.98447, n=172 | 9 | False (2/3) | available |
| synthetic | dory | wsyn_cov_D | n5_rn_succ (accuracy) | -0.01897 [-0.09222, 0.12396], p=0.60444, q=0.98447, n=172 | 9 | False (2/3) | available |
| synthetic | dory | wsyn_cov_D | n5_nat_succ (accuracy) | 0.01634 [-0.07211, 0.05245], p=0.38336, q=0.98447, n=172 | 9 | True (3/3) | available |
| synthetic | dory | wsyn_cov_D | n5_nat_len (length) | -15.66309 [-37.31969, 60.49195], p=0.24908, q=0.98447, n=172 | 9 | True (3/3) | available |
| synthetic | dory | n4_conc20 | wsyn_acc (accuracy) | -0.00611 [-0.0327, 0.03064], p=0.67233, q=0.98447, n=322 | 16 | False (3/4) | available |
| synthetic | dory | n4_conc20 | wsyn_len (length) | -64.74437 [-826.41356, 159.7742], p=0.61554, q=0.98447, n=322 | 16 | True (4/4) | available |
| synthetic | dory | n4_conc20 | n5_rr_cost (composite) | -4.86489 [-89.40555, 86.41637], p=0.82052, q=0.98447, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n4_conc20 | n5_rr_succ (accuracy) | 0.01209 [-0.07898, 0.28006], p=0.73743, q=0.98447, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n4_conc20 | n5_rr_len (length) | -5.14089 [-90.23315, 85.19421], p=0.81352, q=0.98447, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n4_conc20 | n5_rn_cost (composite) | -10.4224 [-72.29846, 76.15594], p=0.62854, q=0.98447, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n4_conc20 | n5_rn_succ (accuracy) | 0.02337 [-0.0219, 0.29226], p=0.47805, q=0.98447, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n4_conc20 | n5_nat_succ (accuracy) | 0.00147 [-0.15501, 0.02879], p=0.93721, q=0.98447, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n4_conc20 | n5_nat_len (length) | 4.59679 [-30.70722, 95.95042], p=0.77372, q=0.98447, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n4_entX | wsyn_acc (accuracy) | -0.00161 [-0.02519, 0.02116], p=0.88221, q=0.98447, n=322 | 16 | False (3/4) | available |
| synthetic | dory | n4_entX | n5_rr_cost (composite) | 3.68274 [-34.04138, 39.13172], p=0.84312, q=0.98447, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n4_entX | n5_rr_succ (accuracy) | -0.0276 [-0.08294, 0.01771], p=0.25337, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n4_entX | n5_rr_len (length) | 6.55883 [-31.36259, 41.79059], p=0.71953, q=0.98447, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n4_entX | n5_rn_cost (composite) | 21.89251 [-6.75979, 57.81723], p=0.16808, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n4_entX | n5_rn_succ (accuracy) | -0.03051 [-0.08737, 0.01369], p=0.22628, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n4_entX | n5_nat_succ (accuracy) | 0.01451 [-0.01283, 0.04652], p=0.32337, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n4_entX | n5_nat_len (length) | -22.72575 [-48.78693, 5.69994], p=0.10169, q=0.98447, n=321 | 16 | True (4/4) | available |
| synthetic | ouro | n3_answer_b0 | n5_rr_cost (composite) | 21.00965 [-177.21966, 123.10629], p=0.67783, q=0.98447, n=122 | 11 | True (4/4) | available |
| synthetic | ouro | n3_answer_b0 | n5_rr_succ (accuracy) | 0.0105 [-0.13029, 0.09298], p=0.85461, q=0.98447, n=122 | 11 | False (2/4) | available |
| synthetic | ouro | n3_answer_b0 | n5_rr_len (length) | 21.00965 [-177.21966, 123.10629], p=0.67783, q=0.98447, n=122 | 11 | True (4/4) | available |
| synthetic | ouro | n3_answer_b0 | n5_rn_cost (composite) | 50.6903 [-88.88109, 172.68589], p=0.33327, q=0.98447, n=122 | 11 | True (4/4) | available |
| synthetic | ouro | n3_answer_b0 | n5_rn_succ (accuracy) | -0.01419 [-0.15446, 0.07956], p=0.79022, q=0.98447, n=122 | 11 | False (3/4) | available |
| synthetic | ouro | n3_answer_b0 | n5_nat_succ (accuracy) | -0.01444 [-0.0623, 0.07725], p=0.63884, q=0.98447, n=122 | 11 | True (4/4) | available |
| synthetic | ouro | n3_answer_b0 | n5_nat_len (length) | 18.84867 [-65.44963, 94.62083], p=0.57694, q=0.98447, n=122 | 11 | True (4/4) | available |
| synthetic | ouro | n5_u0 | n5_rr_cost@s14103 (composite) | 19.61078 [-138.67471, 156.75576], p=0.76822, q=0.98447, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n5_u0 | n5_rr_succ@s14103 (accuracy) | -0.03159 [-0.18663, 0.0959], p=0.62084, q=0.98447, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n5_u0 | n5_rn_cost@s14103 (composite) | 28.78442 [-109.70276, 155.12634], p=0.62204, q=0.98447, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n5_u0 | n5_rn_succ@s14103 (accuracy) | -0.00305 [-0.13612, 0.1032], p=0.9532, q=0.98447, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n5_u0 | n5_nat_len@s14103 (length) | 5.31091 [-77.68861, 95.32541], p=0.89061, q=0.98447, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n3_cov_pre | n5_rr_cost (composite) | -34.03744 [-240.84844, 104.84503], p=0.57804, q=0.98447, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n3_cov_pre | n5_rr_succ (accuracy) | 0.00711 [-0.16258, 0.10097], p=0.91311, q=0.98447, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n3_cov_pre | n5_rr_len (length) | -17.18237 [-218.01141, 122.32899], p=0.77112, q=0.98447, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n3_cov_pre | n5_rn_succ (accuracy) | 0.01035 [-0.10012, 0.13272], p=0.84812, q=0.98447, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n3_cov_pre | n5_nat_len (length) | -8.19693 [-116.75315, 64.36329], p=0.83782, q=0.98447, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n3_cov_post | n5_rr_cost (composite) | -30.97507 [-93.28512, 64.456], p=0.56217, q=0.98447, n=46 | 4 | False (1/2) | available |
| synthetic | ouro | n3_cov_post | n5_rr_succ (accuracy) | 0.02806 [-0.04606, 0.09216], p=0.43573, q=0.98447, n=46 | 4 | False (2/2) | available |
| synthetic | ouro | n3_cov_post | n5_rr_len (length) | -30.97507 [-93.28512, 64.456], p=0.56217, q=0.98447, n=46 | 4 | False (1/2) | available |
| synthetic | ouro | n3_cov_post | n5_rn_cost (composite) | 11.3677 [-33.29952, 69.91889], p=0.65248, q=0.98447, n=46 | 4 | False (1/2) | available |
| synthetic | ouro | n3_cov_post | n5_rn_succ (accuracy) | 0.02498 [-0.05413, 0.08554], p=0.49353, q=0.98447, n=46 | 4 | False (1/2) | available |
| synthetic | ouro | n3_cov_post | n5_nat_succ (accuracy) | -0.00561 [-0.15904, 0.10104], p=0.90968, q=0.98447, n=46 | 4 | False (1/2) | available |
| synthetic | ouro | n3_cov_post | n5_nat_len (length) | 14.68931 [-48.57049, 117.96032], p=0.72915, q=0.98447, n=46 | 4 | False (1/2) | available |
| synthetic | ouro | n3_align | n5_rr_cost (composite) | -8.30781 [-138.7198, 112.79828], p=0.89031, q=0.98447, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n3_align | n5_rr_succ (accuracy) | 0.03801 [-0.08326, 0.17665], p=0.46205, q=0.98447, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n3_align | n5_rr_len (length) | 3.17812 [-124.46471, 124.84396], p=0.9553, q=0.98447, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n3_align | n5_rn_succ (accuracy) | 0.04122 [-0.07884, 0.14281], p=0.41036, q=0.98447, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n3_align | n5_nat_succ (accuracy) | -0.02044 [-0.09234, 0.04575], p=0.53095, q=0.98447, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n3_align | n5_nat_len (length) | 9.82374 [-54.21759, 82.54846], p=0.75882, q=0.98447, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n4_conc20 | n5_rr_cost (composite) | 6.87148 [-198.10413, 209.87148], p=0.93143, q=0.98447, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n4_conc20 | n5_rr_succ (accuracy) | -0.00338 [-0.15013, 0.14292], p=0.95225, q=0.98447, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n4_conc20 | n5_rr_len (length) | 15.51525 [-177.0936, 216.82389], p=0.83994, q=0.98447, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n4_conc20 | n5_rn_succ (accuracy) | -0.01504 [-0.12073, 0.13332], p=0.76807, q=0.98447, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n4_conc20 | n5_nat_succ (accuracy) | -0.02465 [-0.10656, 0.06483], p=0.54024, q=0.98447, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n4_conc20 | n5_nat_len (length) | 22.82788 [-112.63765, 162.36226], p=0.7025, q=0.98447, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n4_entX | n5_rr_cost (composite) | 17.01906 [-170.64521, 176.43333], p=0.80811, q=0.98447, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n4_entX | n5_rr_succ (accuracy) | -0.02405 [-0.19462, 0.11542], p=0.73534, q=0.98447, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n4_entX | n5_rr_len (length) | 9.83291 [-179.03586, 167.4383], p=0.88769, q=0.98447, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n4_entX | n5_rn_cost (composite) | 10.13281 [-170.0842, 193.44994], p=0.89159, q=0.98447, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n4_entX | n5_rn_succ (accuracy) | -0.0348 [-0.19323, 0.09346], p=0.58248, q=0.98447, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n4_entX | n5_nat_succ (accuracy) | 0.01365 [-0.06375, 0.11106], p=0.71632, q=0.98447, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n4_entX | n5_nat_len (length) | -6.22991 [-102.24741, 115.3092], p=0.91001, q=0.98447, n=134 | 12 | False (3/4) | available |
| synthetic | tml | n3_answer_b0 | wsyn_acc (accuracy) | 0.00905 [-0.00763, 0.02973], p=0.32257, q=0.98447, n=322 | 16 | True (4/4) | diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated; N1 TML gates fail) |
| synthetic | tml | n3_answer_b0 | wsyn_len (length) | 24.39745 [-47.29785, 99.04718], p=0.50535, q=0.98447, n=322 | 16 | False (3/4) | diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated; N1 TML gates fail) |
| synthetic | tml | n3_cov_pre | wsyn_acc (accuracy) | -0.00615 [-0.02934, 0.03083], p=0.64674, q=0.98447, n=240 | 12 | True (3/3) | diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated; N1 TML gates fail) |
| synthetic | tml | n3_cov_pre | wsyn_len (length) | 22.86032 [-67.80636, 144.88825], p=0.64514, q=0.98447, n=240 | 12 | True (3/3) | diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated; N1 TML gates fail) |
| synthetic | tml | n3_cov_post | wsyn_len (length) | 23.61101 [-7.42217, 63.16204], p=0.14794, q=0.98447, n=68 | 3 | False (0/1) | diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated; N1 TML gates fail) |
| synthetic | tml | n3_align | wsyn_acc (accuracy) | -0.0257 [-0.05276, -0.00408], p=0.0397, q=0.98447, n=322 | 16 | True (4/4) | diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated; N1 TML gates fail) |
| synthetic | tml | n3_align | wsyn_len (length) | 16.39744 [-82.53112, 108.20427], p=0.72893, q=0.98447, n=322 | 16 | False (3/4) | diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated; N1 TML gates fail) |
| synthetic | ouro | n5_u0 | n5_nat_succ@s14103 (accuracy) | 0.00168 [-0.10246, 0.08911], p=0.9658, q=0.9872, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n3_cov_pre | n5_rn_cost (composite) | -3.37328 [-156.73836, 108.12631], p=0.9621, q=0.9872, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n3_cov_pre | n5_nat_succ (accuracy) | -0.00072 [-0.06724, 0.05895], p=0.9792, q=0.99642, n=134 | 12 | False (1/4) | available |
| synthetic | ouro | n5_u0 | n5_rr_len@s14103 (length) | 1.05934 [-159.26646, 125.06022], p=0.986, q=0.99692, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n4_conc20 | n5_rn_cost (composite) | 0.6421 [-161.28908, 148.92706], p=0.99009, q=0.99692, n=134 | 12 | False (3/4) | available |
| synthetic | dory | n4_entX | wsyn_len (length) | 0.09525 [-173.68536, 191.32287], p=0.9992, q=0.9992, n=322 | 16 | False (2/4) | available |
| synthetic | ouro | n3_align | n5_rn_cost (composite) | 0.08568 [-115.68683, 119.53462], p=0.9987, q=0.9992, n=134 | 12 | False (3/4) | available |
| synthetic | tml | n3_cov_post | wsyn_acc (accuracy) | 0.0 [n/a], p=None, n=68 | 3 | False (0/1) | diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated; N1 TML gates fail) |

**Effect-effect associations** (both post-outcome; descriptive only):

- natural dory: n5_rr_cost on n2_acc: -20.79625 [-62.82863, 93.82941], p=0.48415, q=0.98447, n=280; available
- natural dory: n5_rr_succ on n2_acc: -0.01186 [-0.02912, 0.02275], p=0.36996, q=0.98447, n=280; available
- synthetic dory: n5_rr_cost on wsyn_acc: -0.92279 [-10.46123, 6.92212], p=0.89566, q=0.98447, n=58; available
- synthetic dory: n5_rr_succ on wsyn_acc: -0.00449 [-0.02277, 0.0133], p=0.76105, q=0.98447, n=58; available

**Subgroups by pre-intervention predictors** (above minus at-or-below the within-dataset median): 57 rows, 0 with q < .05.

**Cross-model replication of behavior (N2) and of intervention (N5), kept separate; same IDs**

| family | panel | measure | a - b | statistic | estimate [95% CI], p, q, n | a, b on same IDs | datasets same sign | status |
|---|---|---|---|---|---|---|---|---|
| behavior | natural | n2_acc | dory - ouro | difference_a_minus_b | -0.10801 [-0.23572, 0.02643], p=0.10609, q=0.98447, n=96 | 0.0811, 0.18911 | 6/6/6 | interim (n2w2_ouro4 not completed) |
| behavior | natural | n2_acc | dory - ouro | within_dataset_correlation | -0.09802 [-0.37733, 0.12463], p=0.38836, q=0.98447, n=96 | 0.0811, 0.18911 | 6/6/6 | interim (n2w2_ouro4 not completed) |
| behavior | natural | n2_acc | dory - tml | difference_a_minus_b | -0.00139 [-0.03189, 0.02909], p=0.92591, q=0.98447, n=650 | 0.03668, 0.03807 | 2/8/8 | available |
| behavior | natural | n2_acc | dory - tml | within_dataset_correlation | -0.02309 [-0.07531, 0.01886], p=0.32737, q=0.98447, n=650 | 0.03668, 0.03807 | 2/8/7 | available |
| behavior | natural | n2_acc | ouro - tml | difference_a_minus_b | 0.23822 [0.1334, 0.35715], p=0.0002, q=0.0405, n=96 | 0.18911, -0.04911 | 1/6/6 | interim (n2w2_ouro4 not completed) |
| behavior | natural | n2_acc | ouro - tml | within_dataset_correlation | -0.03269 [-0.35986, 0.20798], p=0.79916, q=0.98447, n=96 | 0.18911, -0.04911 | 1/6/5 | interim (n2w2_ouro4 not completed) |
| behavior | natural | n2_len | dory - ouro | difference_a_minus_b | 334.02212 [-39.83779, 693.75385], p=0.07299, q=0.98447, n=96 | -137.30471, -471.32683 | 5/6/6 | interim (n2w2_ouro4 not completed) |
| behavior | natural | n2_len | dory - ouro | within_dataset_correlation | 0.15091 [-0.20125, 0.39931], p=0.35986, q=0.98447, n=96 | -137.30471, -471.32683 | 5/6/6 | interim (n2w2_ouro4 not completed) |
| behavior | natural | n2_len | dory - tml | difference_a_minus_b | 50.1027 [-26.80323, 125.97631], p=0.20298, q=0.98447, n=650 | -99.57339, -149.67609 | 8/8/8 | available |
| behavior | natural | n2_len | dory - tml | within_dataset_correlation | 0.00408 [-0.05383, 0.05668], p=0.88851, q=0.98447, n=650 | -99.57339, -149.67609 | 8/8/8 | available |
| behavior | natural | n2_len | ouro - tml | difference_a_minus_b | -572.28525 [-902.28834, -274.68505], p=0.0008, q=0.081, n=96 | -471.32683, 100.95842 | 3/6/6 | interim (n2w2_ouro4 not completed) |
| behavior | natural | n2_len | ouro - tml | within_dataset_correlation | -0.0975 [-0.39206, 0.16803], p=0.41366, q=0.98447, n=96 | -471.32683, 100.95842 | 3/6/6 | interim (n2w2_ouro4 not completed) |
| behavior | natural | n2_cost | dory - ouro | difference_a_minus_b | 372.67744 [16.86008, 697.63561], p=0.0339, q=0.98447, n=96 | -139.71932, -512.39676 | 4/6/6 | interim (n2w2_ouro4 not completed) |
| behavior | natural | n2_cost | dory - ouro | within_dataset_correlation | -0.00135 [-0.28775, 0.30334], p=0.992, q=0.99692, n=96 | -139.71932, -512.39676 | 4/6/6 | interim (n2w2_ouro4 not completed) |
| behavior | natural | n2_cost | dory - tml | difference_a_minus_b | 8.50767 [-77.3847, 91.27034], p=0.84582, q=0.98447, n=650 | -94.97248, -103.48015 | 5/8/8 | available |
| behavior | natural | n2_cost | dory - tml | within_dataset_correlation | -0.03184 [-0.08685, 0.02415], p=0.25157, q=0.98447, n=650 | -94.97248, -103.48015 | 5/8/8 | available |
| behavior | natural | n2_cost | ouro - tml | difference_a_minus_b | -600.06352 [-944.89667, -287.77132], p=0.0008, q=0.081, n=96 | -512.39676, 87.66676 | 3/6/6 | interim (n2w2_ouro4 not completed) |
| behavior | natural | n2_cost | ouro - tml | within_dataset_correlation | -0.06856 [-0.28012, 0.1866], p=0.51755, q=0.98447, n=96 | -512.39676, 87.66676 | 3/6/6 | interim (n2w2_ouro4 not completed) |
| behavior | synthetic | wsyn_acc | dory - tml | difference_a_minus_b | -0.03308 [-0.04992, -0.01628], p=0.0002, q=0.0405, n=773 | 0.00772, 0.04079 | 8/16/16 | available |
| behavior | synthetic | wsyn_acc | dory - tml | within_dataset_correlation | 0.05367 [-0.11547, 0.32168], p=0.7347, q=0.98447, n=773 | 0.00772, 0.04079 | 8/16/3 | available |
| behavior | synthetic | wsyn_len | dory - tml | difference_a_minus_b | 128.52 [40.36191, 216.2294], p=0.0041, q=0.3321, n=773 | 297.43789, 168.91789 | 15/16/16 | available |
| behavior | synthetic | wsyn_len | dory - tml | within_dataset_correlation | 0.04282 [-0.01796, 0.11393], p=0.21118, q=0.98447, n=773 | 297.43789, 168.91789 | 15/16/16 | available |
| intervention | synthetic | n5_rr_cost | dory - ouro | difference_a_minus_b | 6.67557 [-29.24268, 42.38514], p=0.71713, q=0.98447, n=395 | 19.15427, 12.4787 | 8/16/16 | available |
| intervention | synthetic | n5_rr_cost | dory - ouro | within_dataset_correlation | -0.00435 [-0.10107, 0.09473], p=0.93081, q=0.98447, n=395 | 19.15427, 12.4787 | 8/16/13 | available |
| intervention | synthetic | n5_rr_succ | dory - ouro | difference_a_minus_b | 0.01979 [-0.02483, 0.06409], p=0.37656, q=0.98447, n=395 | -0.00526, -0.02505 | 6/16/16 | available |
| intervention | synthetic | n5_rr_succ | dory - ouro | within_dataset_correlation | -0.02526 [-0.14267, 0.06692], p=0.63524, q=0.98447, n=395 | -0.00526, -0.02505 | 6/16/11 | available |
| intervention | synthetic | n5_rn_cost | dory - ouro | difference_a_minus_b | -0.74407 [-37.11389, 34.36509], p=0.9677, q=0.9872, n=395 | 20.29382, 21.03789 | 6/16/16 | available |
| intervention | synthetic | n5_rn_cost | dory - ouro | within_dataset_correlation | 0.01798 [-0.09006, 0.12665], p=0.73853, q=0.98447, n=395 | 20.29382, 21.03789 | 6/16/13 | available |

**N0 link (dataset level, different questions).** Prior-panel JKL L1 writer D-S success@1024 vs new-panel N2 D-S p_correct@1024 on the same dataset name; ID overlap between the new natural panel and prior-phase IDs: 0. Only logiqa2 appear(s) in both panels; the prior sets are logic only.
- tml logiqa2: prior 0.1087 [0.05528, 0.16184] (n=207) vs new 0.1372 (n=82)
- dory logiqa2: prior 0.00483 [0.0, 0.0119] (n=207) vs new -0.00305 (n=82)

Tables and figures: [cross_model.csv](n6/cross_model.csv), [inputs.csv](n6/inputs.csv), [links.csv](n6/links.csv), [links_lodo.csv](n6/links_lodo.csv), [n0_dataset_link.csv](n6/n0_dataset_link.csv), [subgroups.csv](n6/subgroups.csv), [tasks.csv](n6/tasks.csv), [n6_links.png](n6/n6_links.png).

## Verdicts

- **n0**: N0 (lane A): CPU recomputation from existing Phase J-L and M outputs. Historical items, exploratory; prior primaries keep their original status (no post-hoc reclassification). TML intervention/hook rows ran on a runtime that failed validation and are diagnostic; Ouro is exploratory.
  - L1 tml: writer effect +0.128 [+0.103, +0.154] (full) vs +0.179 [+0.137, +0.221] (both-live, answer-free; p 0.0001). It survives the answer-free policy.
  - L1 dory: writer effect +0.014 [+0.004, +0.025] (full) vs +0.008 [-0.002, +0.019] (both-live, answer-free; p 0.14039). It does not survive the answer-free both-live policy (CI includes 0).
  - Dory L1 without its dominant set (bbh_ld): +0.003 [+0.001, +0.007] -> survives (CI above 0).
  - M7 Dory rollback - random (2,048) recomputed: -2.324 [-17.255, +12.575], p 0.75112 (matches the Phase M primary; null remains null by cell, seed and cap; see table).
  - L1 is logic-only: cross-domain writer benefit is untested until N2.
  - Implicit answer leakage: unresolved (automatic explicit-declaration rules only).
- **n2**
  Interim until every N2 lane completes; see primary_parts/n2.csv status. Holm over the six primaries is applied by the report.
- **n3_n4**: ## Lane D: N3 and N4 (final, 2027-01-01 00:50 EST)

All N3 lanes (`n3_canon_dory`, `n3_canon_ouro`, `n3_serve_tml1`, `n3_serve_tml5`, `n3_serve_dory4`) and N4 lanes (`n4_dev_main`, `n4_dev_ouro`, `n4_syn_main`, `n4_syn_ouro`) logged `all done`. Statistics were run on CPU: `src/n3_writer.py`, `src/n3_stats.py`, `src/n4_stats.py --source phase_n_syn|phase_n_nat`, `src/nd_parts.py` and `src/nd_verdict.py`.

**Statistics.**
- Cluster bootstrap with 10,000 draws, seed 417 (`i_boot.Joint`). The cluster is the base problem (N3) or the panel text (N4).
- Cells are weighted equally: family × length for synthetic data, and dataset for natural data.
- p is the centered plus-one p, so its floor is about 1e-4.
- **q** is a single lane-wide BH over every contrast row N3 and N4 wrote: 1,750 tests, listed in `verdict_parts/n3_n4_tests.csv`, column `q_lane`. Each source CSV also keeps its own per-file `q_bh`. Level-vs-0 rows are not hypotheses and are left out of the family.
- 95% intervals are percentile intervals.

**Runtime status.** This follows `validation_parts/n1.csv` and the lane's own gates in `validation_parts/n3_n4.csv`.

| model / path | runtime used here | N1 status | status here |
|---|---|---|---|
| Dory depths 1 and 4, HF fp32 (N3 branch cache, N4 taps, replay and perturbations) | single sequence (B=1) throughout | depths 1 and 2 pass everything. Depth 4 fails only `edit_batch_vs_single`/`gate_batch` (B>1) | validated **B=1 only**. N3 branch-cache gate passes: branch vs one-shot max .00045, median 3.8e-6, repeat 0. N4 gate passes exactly |
| Ouro depths 1 and 4, HF fp32 (same paths) | B=1 | depths 1–3 pass. Depth 4 fails only `batch_vs_single_lp`/`gate_batch` | validated **B=1 only**. N3 gate: max 4.8e-6. N4 gate passes exactly |
| Dory depth 4, vLLM teacher-forced readout | native serving, no hooks | serving behaviour validated in earlier phases | cross-check only. It matches HF fp32 to the third decimal: pre-correct .354 vs .355, post .995 vs .995 |
| TML depths 1 and 5, SGLang teacher-forced readout (N3) | native **unhooked** path, readout only | `gate_reference` passes at 1/3/5. Hooks and edit paths fail (`gate_identity`, `gate_batch_identity_in_batch`). HF bf16 fails greedy .972 | the readout is available. **No TML edit path is used in N3 or N4.** Any TML edit result would be diagnostic, and none are reported |
| TML writer traces (N3 writer accounting) | native SGLang generation (lane C N2) | reference passes | available. The statistics come from the parser only |
| Qwen3-4B, OLMo-2-7B-Instruct, Phi-4-mini (dense, N4) | HF fp32 B=1 | not in N1 | validated by the N4 gate: hooked equals unhooked, zero-noise equals clean, future invariance is exactly 0, head ≤ 3.5e-6, replay JS ≤ 8e-8, gap error ≤ 4e-5 |

Nothing reported below depends on an unvalidated runtime, so no row is marked diagnostic. The raw logit lens (dense 50/75/90% lens pairs and recurrent within-loop layer pairs) is descriptive by design and is not compute-equivalent.
  **N3.** Native readout was measured on all three families: Dory and Ouro on HF fp32 at B=1, TML on its native unhooked server.
  1. **Positive, replicated on all three models.** Before the update is written, D prefers the upcoming intermediate state more often than S:
     - Dory +12 pp, Ouro +36 pp, TML +34 pp;
     - the result holds with length-matched foils and per-token margins;
     - D also shows much less false confidence: −19, −38 and −41 pp.
     - Within the mid-step counterfactual, D's pre-update preference tracks the changed state more often than S's: +5 pp for Dory (q .049, marginal), +37 pp for Ouro, +13 pp for TML.
     - Per the plan, this is readability. It is not evidence of latent calculation.
  2. **Null or mixed.**
     - After the value is written, all models and depths are at ceiling (≥ .99). D−S is tiny and positive for Dory and Ouro, and tiny and negative for TML (−.05 pp, q .031).
     - Counterfactual tracking at mention is negative for Dory (−2 pp), positive for Ouro and null for TML.
     - First stable answer readout comes earlier at D for Dory, later at D for Ouro, and is null for TML. There is no consistent direction.
  3. **Writer traces.**
     - Dory replicates H2: D writes the same share of intermediate states, equivalent within ±3 pp.
     - TML does not replicate the equivalence. D−S coverage is +2.2 pp with its 98.75% interval crossing +3, so it is inconclusive.
     - On both models D uses fewer reasoning tokens (−312 and −151), with fewer repeated updates, fewer wrong steps and fewer corrections per problem.
     - First-update cost per aligned update is null on both models.
     - So the D shortening comes from fewer repeats and fewer errors, not from cheaper individual updates.

  **N4.** The top-K concentration is **not specific to recurrence**. It is an output-head property.
  - Shallow top-20 rows reproduce ≥ 95% of Dory's native S→D output change. Dense models reach the same share under within-model perturbations: Qwen3 .95–.998 and OLMo-2 .83–.98.
  - Several of these dense-vs-Dory contrasts are null or favour the dense model.
  - Dory's own perturbation control matches its native S→D ratio.
  - Ouro's native S→D change is *less* concentrated than any of the small-JS perturbation controls: .55 natural, .82 synthetic.
  - Phi-4-mini is the least concentrated dense model.
  - Equal-rank random, frequency-matched, entropy-matched, label-shuffled, fixed-subset and previous-position controls are all far below top-K. Part of this is mechanical: top-K selection preserves relative candidate logits, as the plan notes.
  - JS reduction is not reasoning ability, and these depth probes are not compute-equivalent.

  **Untested (not negative):**
  - **N3, Ouro:** writer-trace accounting. Lane C did not generate Ouro synthetic S/D writers in this wave; see the N2 deviation.
  - **N3, readout on natural writer traces:** not run. Only canonical prefixes were run.
  - **N3, adjacent depths:** Dory 2, TML 3 and Ouro 2/3 were not run.
  - **N3, raw-lens readout diagnostic:** not run.
  - **N3, TML readout through HF or hooks:** HF fails the reference gate, and the native hooks fail identity and batch gates.
  - **N4, TML:** no validated hookable TML runtime, so TML has no N4 panel.
  - **N4, formal matching across architectures:** baseline JS, entropy, rank and token class are reported only as strata. No matched estimator was fitted.
  - **N4, held-out-domain and leave-one-dataset-out stability:** not run.
  - **N4 and N3 combined (N6 linkage):** belongs to N6.
- **n5**
  - Pending: no blind N5 outcome yet.
- **n6**
  - N5 rollback-minus-random effects vs pre-intervention predictors: 0 of 54 adjusted links survive BH. No predictor reliably marks where rollback is more costly than random.
  - Writer benefit (accuracy) vs predictors: 0 of 14 adjusted links survive BH.
  - Held-out-domain stability: 0 of 0 BH-significant adjusted links keep their sign in every leave-one-domain-out fit with >= 3 domains (synthetic: family as domain).
  - Cross-model behavior replication (per-ID writer effects, same questions): n2_acc dory~ouro r=-0.09802 [-0.37733, 0.12463] (interim); n2_acc dory~tml r=-0.02309 [-0.07531, 0.01886] (available); n2_acc ouro~tml r=-0.03269 [-0.35986, 0.20798] (interim); n2_len dory~ouro r=0.15091 [-0.20125, 0.39931] (interim); n2_len dory~tml r=0.00408 [-0.05383, 0.05668] (available); n2_len ouro~tml r=-0.0975 [-0.39206, 0.16803] (interim); n2_cost dory~ouro r=-0.00135 [-0.28775, 0.30334] (interim); n2_cost dory~tml r=-0.03184 [-0.08685, 0.02415] (available); n2_cost ouro~tml r=-0.06856 [-0.28012, 0.1866] (interim); wsyn_acc dory~tml r=0.05367 [-0.11547, 0.32168] (available); wsyn_len dory~tml r=0.04282 [-0.01796, 0.11393] (available). Replication of behavior is not replication of intervention.
  - Cross-model intervention replication (N5 per-ID rollback effects): n5_rr_cost dory~ouro r=-0.00435 [-0.10107, 0.09473] (available); n5_rr_succ dory~ouro r=-0.02526 [-0.14267, 0.06692] (available); n5_rn_cost dory~ouro r=0.01798 [-0.09006, 0.12665] (available).
  - Interim rows stay interim until every input lane completes; diagnostic rows (TML readout) are never pooled with validated models. A null N5 association cannot establish absence of a distributed mechanism.

## Diagnostic runs and failed gates

- n1: tml hf_bf16 failed greedy_agreement 0.972352570613116 (threshold 0.99); incr_vs_chunk_js_max 0.006966038141399622 (threshold 1e-05); batch_vs_single_lp_max 11.015518188476562 (threshold 0.01); edit_batch_vs_single_max 10.359981536865234 (threshold 0.01); gate_reference  (threshold ); gate_incremental  (threshold ) .... Results on this backend are diagnostic.
- n1: dory hf_fp32 failed edit_batch_vs_single_max 0.04000091552734375 (threshold 0.01); gate_batch  (threshold ); gate_all  (threshold ). Results on this backend are diagnostic.
- n1: ouro hf_fp32 failed batch_vs_single_lp_max 0.014234542846679688 (threshold 0.01); gate_batch  (threshold ); gate_all  (threshold ). Results on this backend are diagnostic.
- n1: tml sglang_native_hooks failed gate_identity  (threshold ); gate_batch_identity_in_batch  (threshold ); gate_all  (threshold ); gate_batch_identity_in_batch  (threshold ); gate_all  (threshold ); gate_identity  (threshold ) .... Results on this backend are diagnostic.
- TML: the Phase M backend manifest (outputs/phase_m/manifest/tml_backend.json) records pass = false (every HF variant below the .99 greedy gate). TML intervention results stay diagnostic unless lane B's N1 validation rows for the runtime used all pass (no passing N1 TML rows yet).

## Unsupported and untested hypotheses

- N5-tml: untested as a confirmatory test — unavailable (not yet run).
- N5-dory: untested as a confirmatory test — interim (n5_dose_dory not completed; not a final result).
- N5-ouro: untested as a confirmatory test — interim (n5_bench_ouro not completed; not a final result).
- A null N5 cannot establish absence of a distributed mechanism; N6 associations are not mediation.

## Outstanding keys and resume commands

- `n5_bench_ouro` — held (superseded by n5_det_ouro (bench OOMed at B=32 with the official concatenating cache; static fp32 cache now)); resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf_ouro.sh {gpu} n5_bench_ouro 'n5_bench.py --model ouro'`)
- `n5_dose_dory` — running; resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf.sh {gpu} n5_dose_dory 'n5_run.py --model dory --task run --block dose --split blind --limit 96'`)
- CPU analyses: `bash script/phase_n.sh analyze`; report: `bash script/phase_n.sh report` (the wtgn_report job does both every 4 h and pushes results/phase_n).

Deviation sections merged: 6.
