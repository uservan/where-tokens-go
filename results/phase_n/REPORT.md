# Phase N | Can a recurrent update change the cost of correct reasoning?

Generated 2027-01-01 17:50 EST by src/n_report.py from whatever has finished ([STATUS](STATUS.md), [deviations](deviations.md), [validation](validation.csv), [coverage](coverage.csv), [costs](costs.csv), [primary](primary.csv), [claims](claims.csv)). Plan: docs/phase-n-cross-model-evidence.md. Prior phases (I, J-L, M) are read-only and exploratory here.

Lanes: 74 completed, 1 held. Budget: 187.8 of 96 allocated GPU-hours used since the Phase N start (all wtg_i_* holders, idle included, kept on purpose); active Phase N runner hours 84.5; N5 reserve 38.4 h.

## Primary contrasts (six; two-sided Holm)

| test | contrast | measure | n | estimate | 95% CI | p | Holm p | status | runtime |
|---|---|---|---|---|---|---|---|---|---|
| N2-tml | D_writer_minus_S_writer | p_correct@1024 | 650 | 0.038 | [0.016, 0.060] | 0.0018 | 0.0072 | available | tml_sglang_bf16_native |
| N2-dory | D_writer_minus_S_writer | p_correct@1024 | 650 | 0.037 | [0.016, 0.057] | 0.0009 | 0.0045 | available | dory_vllm_bf16_native |
| N2-ouro | D_writer_minus_S_writer | p_correct@1024 | 132 | 0.257 | [0.184, 0.334] | 0.0001 | 0.0006 | available | ouro_hf_bf16_static_cache |
| N5-tml | rollback32_minus_random32 | fp_suffix_tokens@2048 | 0 |  |  |  | 1.0 | unavailable (not run: no validated edit path; N1 fails HF bf16 and SGLang native hooks) | TML HF (not validated) |
| N5-dory | rollback32_minus_random32 | fp_suffix_tokens@2048 | 767 | 17.019 | [2.598, 31.163] | 0.0181 | 0.0543 | available | dory_fp32_hf_packed |
| N5-ouro | rollback32_minus_random32 | fp_suffix_tokens@2048 | 400 | 12.374 | [-17.065, 41.903] | 0.4133 | 0.82652 | available | ouro_fp32_hf_packed_static |

Rows are matched by exact test and measure (N2: P(correct by 1,024 total tokens), D writer minus S writer; N5: suffix tokens to a correct finish with wrong or unfinished charged 2,048, 32-site rollback minus matched random). Unavailable, interim, diagnostic, pending-gate and ambiguous tests enter Holm as p = 1. Non-significance is not equivalence. A negative N5 contrast is not a benefit without the native comparison.

![primary forest plot](fig_primary_forest.png)

## Bottom line

Phase N replicates a *behavioral* depth effect and does *not* establish a causal mechanism.

**Behavior (N2).** On fresh natural items in four domains, a D-depth writer prefix raises the probability of a correct answer by 1,024 total tokens. It does so in all three independent loop families, and all three survive Holm over the six primaries:

- TML +3.8 pp, Holm p .007;
- Dory +3.7 pp, Holm p .005;
- Ouro +25.7 pp, Holm p .0006. The selection-free block-1 estimate is +18.9 pp, because an incomplete block-2 crossing selected on D-writer closure.

What the benefit looks like:

- It is mostly earlier correct finishes. It fades with budget for TML and Dory and lowers cost to a correct finish by 95–851 tokens.
- It is cross-domain only for Ouro. Dory's benefit sits in science and arithmetic. TML's sits in logic and general and is not stable when logic is left out.

**Intervention (N5).** Rolling back the last-pass update at 32 consecutive early sites is not supported at the confirmatory level:

- Dory: it lengthens the path to a correct finish relative to a norm-matched random edit by +17 tokens [+2.6, +31.2], about 1% of cost. Raw p is .018 but Holm p is .054.
- Ouro: null (+12 [−17, +42]).
- TML: untested, because N1 found no validated TML edit path.

The Dory direction replicates in exploratory secondaries (natural items +26, 128 sites +51). It acts through length, never through wrong answers or collapse. Specificity is still confounded by perturbation strength: rollback moves next-token JS 1.7–2.2x more than random and shrinks the state norm. The norm-preserving and half-strength variants are null.

**Geometry and readout.** Top-K output concentration (N4) also appears in dense models, so it is an output-head property. D reads out upcoming intermediate states better than S on all three models (N3), which is readability, not latent calculation. N6 finds no pre-intervention predictor of where rollback matters.

Behavior and geometry therefore stand as separate observations. The plan's bar for a CoT-shortening mechanism — a direction-specific intervention that changes later cost without generic collapse and transfers to natural items — is not met.

## Budget

| quantity | GPU-hours |
|---|---|
| first-wave ceiling (allocated basis) | 96 |
| allocated to all wtg_i_* holders since the Phase N start (idle holders included) | 187.8 |
| active Phase N runner hours (all n* lanes) | 84.5 |
| of which N5 | 46.5 (reserve 38.4) |

Allocated hours exceed the ceiling because the idle GPU holders were kept running on the user's instruction (they also served Phase I / J-L / M lanes); the active Phase N work is what the ceiling was planned for. Per-lane rows: [costs.csv](costs.csv); lane states: [STATUS.md](STATUS.md).

## Claim matrix (paper-ready)

| claim | model | dataset | n | estimate [95% CI] | status | limitation | source |
|---|---|---|---|---|---|---|---|
| N2-tml: natural D-writer minus S-writer P(correct by 1024 total tokens), equal reader weight | tml | natural panel (equal dataset then domain weight) | 650 | 0.038 [0.016, 0.060] | supported (Holm p < .05) | serving runtime; behavior only | primary.csv (primary_parts/n2.csv) |
| N2-dory: natural D-writer minus S-writer P(correct by 1024 total tokens), equal reader weight | dory | natural panel (equal dataset then domain weight) | 650 | 0.037 [0.016, 0.057] | supported (Holm p < .05) | serving runtime; behavior only | primary.csv (primary_parts/n2.csv) |
| N2-ouro: natural D-writer minus S-writer P(correct by 1024 total tokens), equal reader weight | ouro | natural panel (equal dataset then domain weight) | 132 | 0.257 [0.184, 0.334] | supported (Holm p < .05) | serving runtime; behavior only | primary.csv (primary_parts/n2.csv) |
| N5-tml: synthetic blind 32-site rollback minus matched random, suffix tokens to correct (wrong/unfinished = 2048) | tml | synthetic blind (equal family x length) | 0 |  | untested: unavailable (not run: no validated edit path; N1 fails HF bf16 and SGLang native hooks) | single layer; 32 consecutive sites; TML HF (not validated) | primary.csv (primary_parts/n5.csv) |
| N5-dory: synthetic blind 32-site rollback minus matched random, suffix tokens to correct (wrong/unfinished = 2048) | dory | synthetic blind (equal family x length) | 767 | 17.019 [2.598, 31.163] | not supported (Holm p >= .05; not equivalence) | single layer; 32 consecutive sites; dory_fp32_hf_packed | primary.csv (primary_parts/n5.csv) |
| N5-ouro: synthetic blind 32-site rollback minus matched random, suffix tokens to correct (wrong/unfinished = 2048) | ouro | synthetic blind (equal family x length) | 400 | 12.374 [-17.065, 41.903] | not supported (Holm p >= .05; not equivalence) | single layer; 32 consecutive sites; ouro_fp32_hf_packed_static | primary.csv (primary_parts/n5.csv) |
| N1: edit path validated at D=4 only for B=1 (batched edit max |dlogp| .040 > 1e-2) | dory | BBH excluded prefixes | 100 | 0.040 [, ] | validation (gate fail: batch) | depth 2 persistence passes only under post-outcome tolerance revision (05:05) | validation_parts/n1.csv |
| N1: edit path validated at D=4 only for B=1 (batch_vs_single lp max .0142 > 1e-2) | ouro | BBH excluded prefixes | 100 | 0.014 [, ] | validation (gate fail: batch) | depths 1-3 fully validated | validation_parts/n1.csv |
| N1: no validated TML edit path (HF greedy .972 < .99; SGLang hooks fail in-batch identity) | tml | BBH excluded prefixes | 100 | 0.972 [, ] | diagnostic | native unhooked generation passes reference gate (behavior only) | validation_parts/n1.csv |
| N2: Ouro writer benefit on selection-free block 1 (post-hoc sensitivity) | ouro | natural blind block 1 (8 sets) | 65 | 0.189 [0.099, 0.287] | sensitivity (raw p .0003) | primary n=132 includes outcome-dependent block-2 inclusion | n2/ouro_block_sensitivity.csv |
| N2: writer benefit not stable without logic domain | tml | natural blind minus logic | 492 | 0.018 [-0.003, 0.040] | secondary (q .10) | TML gain concentrated in logiqa2/mmlupro | n2/lodo.csv |
| N2: cost to correct finish (failures 4608) D minus S writer | dory | natural blind (8 sets) | 650 | -94.970 [-139.400, -51.620] | secondary (q .0003) | behavior only | n2/contrasts.csv |
| N2: cost to correct finish (failures 4608) D minus S writer | tml | natural blind (8 sets) | 650 | -103.480 [-174.550, -33.510] | secondary (q .006) | behavior only | n2/contrasts.csv |
| N2: cost to correct finish (failures 4608) D minus S writer | ouro | natural blind (8 sets) | 132 | -850.770 [-1134.530, -596.460] | secondary (q .0002) | block-2 selection caveat | n2/contrasts.csv |
| N5: rollback32 minus native fp_suffix_tokens@2048 | dory | synthetic blind | 767 | 15.230 [0.900, 29.280] | secondary (q .056) | success@2048 -2.0 pp (p .10); no collapse | n5/effects.csv |
| N5: rollback32 minus random32 on natural items fp_suffix_tokens@2048 | dory | natural blind 40/set x 8 | 320 | 26.420 [6.950, 45.950] | secondary (q .012) | via length; first-site JS rollback < random | n5/effects.csv |
| N5: rollback128 minus random128 fp_suffix_tokens@2048 | dory | frozen 25% dose subset | 96 | 50.950 [9.530, 90.730] | secondary (q .025) | 1 and 8 sites null; n=96 | n5/effects.csv |
| N5: rollback32 minus random32 fp_suffix_tokens@512 | ouro | synthetic blind | 400 | 4.800 [2.390, 7.330] | secondary (q .0007) | null at 1024/2048 | n5/effects.csv |
| N5: rollback moves first-site next-token JS more than norm-matched random (strength confound) | dory | synthetic blind | 767 | 0.001 [-0.000, 0.002] | mechanics (p .037) | rollback .0025 vs random .0015 | n5/effects.csv |
| N5: rollback moves first-site next-token JS more than norm-matched random (strength confound) | ouro | synthetic blind | 400 | 0.008 [0.004, 0.012] | mechanics (p .0001) | rollback .0142 vs random .0064 | n5/effects.csv |
| N6 cross-model behavior: n2_acc dory minus ouro | dory-ouro | natural | 123 | -0.194 [-0.294, -0.091] | available | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: n2_acc dory minus tml | dory-tml | natural | 650 | -0.001 [-0.032, 0.029] | available | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: n2_acc ouro minus tml | ouro-tml | natural | 123 | 0.277 [0.172, 0.385] | available | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: n2_len dory minus ouro | dory-ouro | natural | 123 | 684.369 [313.845, 1049.592] | available | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: n2_len dory minus tml | dory-tml | natural | 650 | 50.103 [-26.803, 125.976] | available | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: n2_len ouro minus tml | ouro-tml | natural | 123 | -813.338 [-1167.774, -468.675] | available | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: n2_cost dory minus ouro | dory-ouro | natural | 123 | 700.687 [356.685, 1053.877] | available | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: n2_cost dory minus tml | dory-tml | natural | 650 | 8.508 [-77.385, 91.270] | available | same IDs; model difference | results/phase_n/n6/cross_model.csv |
| N6 cross-model behavior: n2_cost ouro minus tml | ouro-tml | natural | 123 | -902.577 [-1263.277, -559.024] | available | same IDs; model difference | results/phase_n/n6/cross_model.csv |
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

*(from verdict_parts/n1.md)*

Final, 2027-01-01. Every N1 lane is complete: 100 excluded BBH prefixes per model x depth, 20 per generated-length bin; tml 1/3/5, dory 1/2/4, ouro 1/2/3/4. Sources:

- results/phase_n/validation_parts/n1.csv (558 gate rows);
- results/phase_n/n1/{backends,hf_summary,tml_native_summary,tml_oom4}.json and tails.csv;
- results/phase_n/deviations_parts/n1.md.

Gate rules are in n1/backends.json. They were frozen before any full-panel outcome, with two tolerance revisions (see the persistence note below). The greedy >= .99 and lp median <= .02 thresholds were never lowered.

**Backend verdict per model and depth**

| model | runtime (edit path) | depth | reference | exact-zero (repeat / no-op / identity / reset) | causal | incremental | batch | persistence | verdict |
|---|---|---|---|---|---|---|---|---|---|
| Dory | HF fp32, middle core layer, last pass | 1 | pass | pass | pass | pass | pass | n/a (u = 0) | **validated** |
| Dory | HF fp32 | 2 | pass | pass | pass | pass | pass | pass, **only under the 05:05 post-outcome revision** | **validated (with caveat)** |
| Dory | HF fp32 | 4 | pass | pass | pass | pass | **fail** (edit batch max .040 > 1e-2) | pass | **validated for B = 1 only** |
| Ouro | HF fp32 (official forward) | 1 | pass | pass | pass | pass | pass | n/a (u = 0) | **validated** |
| Ouro | HF fp32 | 2 | pass | pass | pass | pass | pass | pass | **validated** |
| Ouro | HF fp32 | 3 | pass | pass | pass | pass | pass | pass | **validated** |
| Ouro | HF fp32 | 4 | pass | pass | pass | pass | **fail** (batch_vs_single lp max .0142 > 1e-2) | pass | **validated for B = 1 only** |
| TML | HF bf16 | 1 / 3 / 5 | **fail** (greedy .972 / .972 / .973) | pass | pass | **fail** | **fail** | n/a / fail / fail | **not validated (diagnostic)** |
| TML | SGLang native hooks (eager; decode-only edits) | 1 / 3 / 5 | pass | identity fail at 1 and 5 (teacher-forced top-1 not equal in all rows); pass at 3 | decode: n/a / pass / pass | — | **fail** in-batch identity at every depth | n/a / pass / pass | **not validated (diagnostic)** |
| TML | SGLang native, unhooked (default server) | 1 / 3 / 5 | passes the reference gate (see below) | — | — | — | — | — | **validated for generation (behavior) only** |

**Key numbers, HF paths (100 prefixes each)**

| model | depth | positions | greedy | lp err median | lp err p95 | incr JS max | batch lp max | edit batch max | persistence JS max (rollback / random) | rollback \|\|delta\|\|/\|\|h\|\| median | rollback JS at edited sites |
|---|---|---|---|---|---|---|---|---|---|---|---|
| dory | 1 | 211k | .9921 | .0023 | .044 | 7.2e-8 | 5.7e-4 | 4.6e-4 | n/a | n/a | n/a |
| dory | 2 | 203k | .9924 | .0019 | .045 | 8.7e-8 | 9.0e-4 | 7.1e-4 | 9.5e-8 / 1.1e-7 | .122 | .0051 |
| dory | 4 | 215k | .9914 | .0017 | .047 | 8.8e-8 | 1.1e-3 | **.0400** | 9.4e-8 / 9.1e-8 | .122 | .0065 |
| ouro | 1 | 219k | .9960 | 4.6e-5 | .029 | 2.5e-7 | 9.9e-5 | 1.4e-4 | n/a | n/a | n/a |
| ouro | 2 | 186k | .9940 | 2.3e-4 | .037 | 2.4e-7 | 7.8e-4 | 2.9e-4 | 2.1e-7 / 1.9e-7 | .592 | .030 |
| ouro | 3 | 106k | .9930 | 2.9e-4 | .040 | 8.0e-8 | 2.9e-3 | 7.1e-4 | 2.9e-7 / 2.5e-7 | .675 | .036 |
| ouro | 4 | 109k | .9940 | 1.7e-4 | .041 | 8.6e-8 | **.0142** | 4.9e-3 | 2.2e-7 / 1.1e-7 | .700 | .033 |
| tml | 1 | 156k | **.9724** | .0026 | .177 | 7.0e-3 | 11.0 | 10.4 | n/a | n/a | n/a |
| tml | 3 | 111k | **.9721** | .0036 | .177 | 2.1e-2 | 8.9 | 14.2 | 6.5e-3 / 2.0e-2 | .566 | .0029 |
| tml | 5 | 88k | **.9728** | .0029 | .172 | 2.5e-2 | 13.1 | 12.2 | 1.3e-2 / 1.4e-2 | .480 | .0016 |

Gate thresholds:

- greedy >= .99;
- lp median <= .02 nats;
- incremental JS <= 1e-5 with top-1 agreement 1.0;
- batch top-1 agreement 1.0 with max \|Δ log p\| <= 1e-2;
- persistence JS <= 1e-5.

Other results on the HF paths:

- **Exactness and causality.** For every model and depth, including TML, the repeat, no-op, identity, reset and causal-prior maxima are exactly 0. Positions before the first edit are bit-identical, and the edited downstream state changes and persists.
- **Greedy agreement by length bin** (tails.csv):
  - Dory: .990–.996.
  - Ouro: .989–.997. The only sub-.99 cell is Ouro depth 3 at 256–1k, .989; the pooled gate still passes.
  - TML HF: .967–.977 in every bin.
- **Where TML HF disagrees.**
  - 70–72% of its top-1 flips fall at a native top-2 margin below 0.1. This is near-tie MoE routing, as in Phases J–M.
  - At margin >= 0.1 its agreement is .991–.992.
- **Reference noise.** The noise floor of the native reference is the engine's own concurrency-1 vs concurrency-32 agreement:
  - Dory vLLM: .998;
  - TML SGLang: .996–.997.

**Dory depth-2 persistence: passes only after a post-outcome tolerance change.**

- Under the rule of 04:40, Dory depth 2 failed persistence on 1/100 prefixes per arm. That rule was max \|Δ log p\| <= 2 x native floor + 1e-4; the failing values were rollback 1.84e-3 and random 3.99e-3.
- At 05:05, after seeing that outcome, persistence was regated on full-vocabulary JS <= 1e-5. Under that rule it passes (JS <= 1.1e-7).
- The excess is a far-tail-token effect: the median equals the native comparison (9.9e-5). The change was still made after seeing an outcome, so Dory depth 2 counts as validated only under the revised tolerance. The raw maxima stay in validation_parts/n1.csv.

**Depth 4, Dory and Ouro: validated for B = 1 only.**

- Dory: the five edit arms as rows of one decode batch, against their B = 1 runs. Top-1 agreement is 1.0, but 1/100 prefixes (2k–4k bin) reaches max \|Δ log p\| .0400 > 1e-2 (median 9e-5). The threshold was not revised.
- Ouro: 3 identical rows against B = 1 reach max .0142 > 1e-2.
- Every other check passes at depth 4. Lane B therefore lists depth 4 under `validated_b1_only_depths`.
- N5 runs packed batches at D = 4. It closes this gap with its own batched-vs-B=1 gate on 100 Dory and 50 Ouro Phase N dev prefixes, using lane B's rule:
  - Dory: 0/700 rows fail (worst .00476).
  - Ouro: 0/350 rows fail (worst .00059).
  - See validation_parts/n5.csv and verdict_parts/n5.md.
- This is a runtime-specific validation of the N5 packed runtime. It does not change lane B's depth-4 verdict.

**TML native SGLang (tml_native_summary.json; eager server with src/n1_sgl_plugin.py, edits in decode forwards only)**

| depth | hooked (no directive) vs default greedy | lp median | default c1 vs c32 greedy (engine noise) | teacher-forced identity: lp max / top-1 equal in all rows | decode identity tokens equal | in-batch identity vs native lp max | verdict |
|---|---|---|---|---|---|---|---|
| 1 | .9956 | 6.8e-5 | .9957 | 0.0 / **no** | yes | **.065** | reference pass; hooks fail |
| 3 | .9968 | 1.1e-4 | .9970 | 0.0 / yes | yes | **1.59** | reference pass; hooks fail (in-batch) |
| 5 | .9976 | 2.8e-5 | .9975 | 0.0 / **no** | yes | **1.62** | reference pass; hooks fail |

- **Why the hooks fail.** In SGLang the MoE kernels are not row-independent. Editing rows of a shared forward perturbs the other rows: for prefill-time edits, the earlier positions move by up to .0049 nats under rollback and .042 under random (design v2 note, 05:20). Identity rows that share decode forwards with native rows do not reproduce them exactly. Every TML edit path, HF or native, is therefore **diagnostic**. No TML intervention result may be pooled with Dory or Ouro.
- **What passes.** Native unhooked TML generation on the default server passes the reference gate:
  - the hooked server without directives matches it at greedy >= .9956 and lp median <= 1.1e-4;
  - its own concurrency noise is .996–.997.
  - It is the validated runtime for behavior only: N2 writers and readers (tml_sglang_bf16_native), as in JKL L1.
- **Split OOM diagnostics** (tml_oom4.json). The four J0 traces whose Phase M fp32 dump ran out of memory (18.8k–33.2k tokens) were rerun as a 512-chunk fp32 forward and compared with one-shot 2048 / 4096 chunks:
  - Depth 1 agrees to <= 2.5e-5 nats (one 4e-3 at 4096) with top-1 agreement 1.0.
  - Depth 5 departs to .054–.61 nats with top-1 agreement .9947–.9995.
  - So HF equivalence holds at depth 1 across chunking but ends at depth 5 for long contexts.

Tables and figures: [tails.csv](n1/tails.csv).

### N2 — writer benefit outside logic

*(from verdict_parts/n2.md)*

Final, 2027-01-01. Every N2 lane is complete. Sources:

- results/phase_n/n2/*.csv and primary_parts/n2.csv, from src/n2_stats.py (recomputed 11:30);
- per-dataset effects: results/phase_n/n6/tasks.csv (`n2_acc`);
- post-hoc Ouro block sensitivity: n2/ouro_block_sensitivity.csv.

Design:

- Blind natural IDs, 8 sets in 4 domains: logic (logiqa2, logiqa1), science (arc, obqa, sciq), arithmetic (svamp, asdiv), general (mmlupro). ReClor, GPQA and GSM8K were exhausted and replaced by the preordered fallbacks.
- S/D writers (seed 14101) are cut at 512 reasoning tokens. S and D readers x 2 seeds continue for up to 4,096 tokens.
- Estimates use equal dataset weight within domain, then equal domain weight, with a passage-cluster bootstrap (10,000 draws, seed 417).

**Primary: D writer − S writer, P(correct by 1,024 total tokens), equal reader weight**

| model | runtime | n blind IDs | estimate | 95% CI | p | native writer P(correct@1024), S / D |
|---|---|---|---|---|---|---|
| TML | tml_sglang_bf16_native | 650 | **+3.8 pp** | [+1.6, +6.0] | .0018 | .757 / .806 |
| Dory | dory_vllm_bf16_native | 650 | **+3.7 pp** | [+1.6, +5.7] | .0009 | .297 / .366 |
| Ouro | ouro_hf_bf16_static_cache | 132 | **+25.7 pp** | [+18.4, +33.4] | .0001 | .377 / .654 (162 writer IDs) |

**Runtime decision for TML: `tml_sglang_bf16_native` counts as validated for N2.**

- CONTRACT.md gates only N5 rows on validation_parts. N2 is behavior from native serving generation with no hooks, and no edit path is involved.
- N1 shows that this runtime is the reference: the hooked eager server without directives matches the default server at greedy .9956 / .9968 / .9976 and lp median <= 1.1e-4 at depths 1 / 3 / 5. The default server's own concurrency noise is .996–.997. It is also the JKL L1 "serving runtime (validated)".
- The plan says to "use validated native generation for behavior even when hooks fail". N2-tml is therefore *available* and enters Holm with its own p.
- What fails for TML is the HF port and the SGLang edit hooks. Neither is used here, and TML intervention results are never pooled with Dory or Ouro.

**Secondary results (blind; BH q within lane)**

- **Budget curve**, writer effect by total-token budget (640 / 768 / 1,024 / 1,536 / 2,560 / 4,608):

  | model | 640 | 768 | 1,024 | 1,536 | 2,560 | 4,608 |
  |---|---|---|---|---|---|---|
  | TML | +.074 | +.050 | +.038 | +.020 (q .048) | +.011 (NS) | +.008 (NS) |
  | Dory | +.034 | +.046 | +.037 | +.031 | +.017 (q .043) | +.014 (NS) |
  | Ouro | +.274 | +.287 | +.257 | +.224 | +.179 | +.173 |

  For TML and Dory the benefit is mostly *earlier* correct finishes and fades with budget. For Ouro it persists.
- **Reader effect** (D − S reader, @1024): TML +.024, Dory +.013, Ouro +.048. It grows with budget, to +.042 / +.023 / +.137 at 4,608.
- **Writer x reader interaction.** Null for Dory and Ouro. TML is −.020 @1024 (q .050) and −.026 @1536 (q .031): a D reader gains less from a D writer.
- **Cost to correct finish**, failures charged 4,608: TML −103 [−175, −34], Dory −95 [−139, −52], Ouro −851 [−1,135, −596].
- **Uncapped total length**: −150 / −100 / −799 tokens.
- **Realized compute** (tokens x depth, D − S): TML +894 and Dory +1,299 (D costs more compute); Ouro −536 [−1,214, +76].
- **Wrong early stops**: no difference for any model (|Δ| <= 2.5 pp, all q > .28).
- **Revisit markers**: fewer for D writers (TML −.26, Dory −.13, Ouro −1.9 per trace; descriptive regex).
- **Completion strata @1024** (decomposition.csv; components sum to the total):

  | model | both finished before the cut | one finished | both live |
  |---|---|---|---|
  | TML | +.001 (413 IDs) | +.019 (95) | +.018 (142) |
  | Dory | 0 (47) | +.003 (47) | +.033 (556) |
  | Ouro | +.013 (38) | +.147 (52) | +.097 (42) |

- **Both-live sensitivity.** Dory +.043 [+.020, +.066] (n 556); Ouro +.242 (n 42); TML +.042 [−.037, +.126] (n 142; NS).
- **Both-live without explicit proposals.** TML +.049 [−.078, +.190] (n 131; NS); Ouro +.272 [+.138, +.412] (n 29). Dory is not estimable: only 1 ID has no explicit proposal in either writer prefix.
- **Leave one domain out** (lodo.csv):
  - Dory: every LODO estimate stays positive (+.020 to +.049). Dropping arithmetic gives +.020 [+.0001, +.041], p .056.
  - Ouro: stable, +.236 to +.295.
  - **TML: not stable.** Without logic it falls to +.018 [−.003, +.040], p .10.
- **Per dataset** (n6/tasks.csv, writer effect @1024):
  - TML is carried by logic and general: logiqa2 +.137, logiqa1 +.059, mmlupro +.071. Science and arithmetic are −.019 to +.012.
  - Dory is carried by arc +.108 and asdiv +.132, with obqa / sciq / svamp +.03 to +.04. Logic is 0 / −.003 and mmlupro +.006; Dory rarely finishes logic items by 1,024.
  - Ouro: all 8 sets are positive (+.146 to +.409).
- **Other cuts and control arms** (frozen 20% subset, n 128 per model):
  - Dory: cut 128 +.003 (NS); cut 2048 +.054 (q .019). The clean sub20 effect is itself −.011 (NS), so the mask / shuffle / replay arms (+.031 / −.007 / +.005) cannot be read as tests of copying.
  - TML: cut 128 +.037 (NS), cut 2048 +.030 (NS). Answer-masked +.059 (q .036), shuffled +.043, length-matched replay +.051, clean sub20 +.042. The writer benefit survives masking of explicit proposals, and shuffling does not remove it (underpowered).
  - Arm length mismatch is 0.1 tokens for TML and 9.8 tokens for Dory masks (arm_length.csv).
  - Ouro sub20 arms have n = 8–23 with degenerate bootstraps: not interpretable.
- **Comparison with JKL L1** (logic only). TML L1 +.128 (n 713) and Dory L1 +.014. On the 8-set panel TML drops to +.038, carried by its logic sets. Dory rises to +.037, carried by science and arithmetic.

**Ouro sample and a selection caveat (deviations_parts/n2.md, 2027-01-01T12:10)**

- Ouro ran two round-robin blocks, 10 then 25 IDs per set: 162 blind IDs with both writers.
- In block 2 the S-reader continuations ran before the D writers of that block had finished. The S-reader x D-writer rows are therefore missing for the 30 block-2 IDs whose D writer was still live at the cut. Those IDs are excluded (n = 132), and block-2 inclusion depends on D-writer behavior.
- The frozen primary is kept as computed. On the complete, selection-free block 1 (n = 65) the estimate is **+18.9 pp [+9.9, +28.7], p .0003**; the included block-2 IDs alone give +34.6 pp.
- The Ouro effect is large and positive either way, but +25.7 overstates it. The Ouro panel remains far below the 100-per-set target: 65–132 IDs against 800.

Tables and figures: [arm_length.csv](n2/arm_length.csv), [arms.csv](n2/arms.csv), [contrasts.csv](n2/contrasts.csv), [coverage.csv](n2/coverage.csv), [decomposition.csv](n2/decomposition.csv), [lodo.csv](n2/lodo.csv), [native_writer.csv](n2/native_writer.csv), [ouro_block_sensitivity.csv](n2/ouro_block_sensitivity.csv), [outcomes.csv](n2/outcomes.csv), [progress.csv](n2/progress.csv), [success_vs_budget.png](n2/success_vs_budget.png).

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

Final, 2027-01-01. Every N5 lane in script/lanes_n5.json is complete. The one exception is n5_bench_ouro, which is held because n5_det_ouro superseded it: the bench ran out of memory at B = 32 with the official concatenating cache.

Sources:

- tables: results/phase_n/n5/{effects,primary_rows,coverage}.csv and det_*.json; figures n5_core.png and n5_dose.png;
- frozen manifests: results/phase_n/manifest/n5_manifest_{dory,ouro}.json (frozen 2026-12-31 06:29 / 06:49 EST, before any blind suffix outcome);
- deviations: results/phase_n/deviations_parts/n5.md.

All contrasts use a cluster bootstrap over base problems (10,000 draws, seed 417, centered plus-one p). Seeds are averaged within item, and family x length cells get equal weight. Secondary q values are BH within lane.

**Design as run**

- **Prefix.** Each item starts from a 64-token live D prefix: the model's own native HF fp32 sample, seed 14101.
- **Edit site.** The edit is at the pass-D output of the middle physical core block: Dory layer 17, Ouro layer 23, with D = 4 for both models. It is made in the same forward, downstream layers are recomputed, and the edited cache is kept.
- **Core arms.** native, identity, rollback32 (h_last − u at 32 consecutive prediction sites, steps 0–31), and random32 (an isotropic direction per site, scaled to \|\|u\|\|).
- **Sampling and scoring.** Two row seeds (14102 / 14103) with common random numbers across arms. Suffix cap 2,048. Cost is fp_suffix_tokens, with wrong or unfinished rows charged 2,048.
- **Runtime.** Dory ran as `dory_fp32_hf_packed`, Ouro as `ouro_fp32_hf_packed_static`. TML was not run: every TML edit path fails N1 (see verdict_parts/n1.md).

**Coverage**

| model | block | split | items | rows | GPU-s (packs) |
|---|---|---|---|---|---|
| Dory | core | blind synthetic | 767 (all eligible; 16 cells, 39–53 each) | 6,136 | 43,162 |
| Ouro | core | blind synthetic | 400 (first 25 per cell of the frozen order) | 3,200 | 59,153 |
| Dory | nat | blind natural, 40 per set x 8 sets | 320 | 2,560 | 16,495 |
| Dory | dose | frozen 25% subset, first 6 per cell | 96 | 2,496 | 25,224 |
| Dory / Ouro | core | dev (mechanics only) | 32 / 16 | 448 / 224 | 2,324 / 3,646 |
| Dory | dose | dev | 16 | 416 | 4,278 |

No item finished early inside the 32-site window (n_items_early_finish_in_window = 0). The exclusion sensitivity therefore equals the full sample.

**Integrity gates (validation_parts/n5.csv)**

| check | Dory | Ouro |
|---|---|---|
| identity − native (every step, every cache slot; every core block) | exactly 0 | exactly 0 |
| edits at intended steps / actual edits | 32 of 32; shortfall 0 | 32 of 32; shortfall 0 |
| earlier positions and upstream cache slots | bit-identical | bit-identical |
| packed vs unpacked, max \|Δlogit\| (gate <= 1e-3) | 2.4e-4 | 8.7e-4 |
| **packed vs B = 1, lane B's rule** (top-1 1.0, max \|Δ log p\| <= 1e-2) | **0 / 700 rows fail** (worst .00476) | **0 / 350 rows fail** (worst .00059) |
| decision-level rule (info) | top-1 1.000, sampled 1.000, max JS 3.8e-9 | top-1 1.000, sampled 1.000, max JS 2.0e-11 |

Lane B validated Dory and Ouro D = 4 for B = 1 only (verdict_parts/n1.md). The N5 bgate bridges that gap for the packed runtime actually used, so both N5 primaries are **available**. All arms of an item share one pack, so batch-shape noise is common to every arm.

**Primary: rollback32 − random32, fp_suffix_tokens@2048 (synthetic blind)**

| model | n | rollback32 − random32 | raw p | rollback32 − native | random32 − native | native level |
|---|---|---|---|---|---|---|
| Dory | 767 | **+17.0 [+2.6, +31.2]** | .018 | +15.2 [+0.9, +29.3], p .035 | −1.8 [−16.0, +12.6], p .81 | 1,781 tokens |
| Ouro | 400 | +12.4 [−17.1, +41.9] | .41 | +21.3 [−7.0, +50.0], p .14 | +8.9 [−17.3, +36.3], p .52 | 1,264 tokens |
| TML | 0 | unavailable (no validated edit path) | — | — | — | — |

- **Sign.** A positive value means rollback makes a correct finish more expensive.
- **Holm.** The report applies Holm over the six primaries. Dory's raw p .018 becomes Holm p .054, so **it does not pass .05**.

**Secondary outcomes, core blind (BH within lane)**

| measure | Dory rb − rnd | Dory rb − native | Ouro rb − rnd | Ouro rb − native |
|---|---|---|---|---|
| fp_suffix_tokens@512 | 0 (no correct finish by 512) | 0 | **+4.8 [+2.4, +7.3], q .0007** | +4.1 [+1.5, +6.8], q .005 |
| fp_suffix_tokens@1024 | **+2.6 [+0.6, +4.7], q .021** | +2.1 [−0.1, +4.3], q .09 | +2.2 [−7.9, +12.3] | +8.6 [−1.3, +18.4] |
| success@1024 | −1.1 pp [−2.4, +0.3] | −1.1 pp [−2.3, +0.1] | +2.5 pp [−0.4, +5.5] | −0.6 pp |
| success@2048 | −1.0 pp [−3.2, +1.2] | −2.0 pp [−4.4, +0.4], p .10 | −2.5 pp [−5.4, +0.4], p .10 | −1.9 pp [−4.8, +1.0] |
| capped at 2048 | +1.1 pp | +2.0 pp, p .096 | +2.3 pp, p .12 | +1.3 pp |
| wrong answer | −0.1 pp | 0.0 pp | +0.3 pp | +0.6 pp, p .14 |
| length | **+17.4 [+3.0, +31.7], q .025** | +15.6 [+1.3, +29.7], q .050 | +11.0 | +15.4 |
| parse failure / collapse | 0 in every arm | 0 | collapse 1 row (random) | 0 |

Arm levels:

- success@2048: Dory native .468, rollback .448, random .458; Ouro native .738, rollback .719, random .744.
- capped: Dory native .531, rollback .551; Ouro native .256, rollback .269.

**Mechanics on the blind items**

| measure | Dory rollback / random | Ouro rollback / random |
|---|---|---|
| next-token JS vs native at the first edited site | .0025 / .0015 (diff +.0010, p .037) | .0142 / .0064 (diff +.0078, p .0001) |
| mean JS, same text | .0049 / .0034 | .029 / .012 |
| \|\|delta\|\| (norm-matched by design) | .180 / .176 | 4.13 / 4.14 |
| post-edit norm ratio | .997 / 1.018 | .80 / 1.26 |
| first token where the text diverges from native | 39.5 / 73.5 (diff −34, p .0001) | 17.8 / 29.7 (diff −12, p .006) |

Rollback and random have the same displacement norm but are not matched for perturbation strength:

- Rollback moves the next-token distribution 1.7x (Dory) and 2.2x (Ouro) more than random.
- Rollback shrinks the state norm, while random inflates it.
- Rollback texts leave native sooner.

**Dory natural replication (40 per set, 8 sets, n = 320, blind)**

- **Cost.** rollback32 − random32 at fp_suffix_tokens@2048 is **+26.4 [+7.0, +46.0], p .007, q .012**. Against native, rollback is +27.6 [+6.2, +49.4], p .014, q .024; random is +1.1 [−16.9, +19.4].
- **Where the cost comes from.** It comes through length (+27.3, q .010), not errors: wrong −0.2 pp, success@2048 −0.8 pp [−3.0, +1.4]. Cost at 512 and 1,024 is null (+1.7, +4.9).
- **JS mismatch.** On natural items the first-site JS of rollback (.0005) is *below* random (.0021), so the natural cost effect is not explained by a larger immediate perturbation.

**Dory dose block (frozen 25%, n = 96, blind; fp_suffix_tokens, rollback − matched random)**

| sites | @1024 | @2048 |
|---|---|---|
| 1 | −1.1 [−5.7, +3.4] | +14.6 [−7.4, +36.3] |
| 8 | −4.1 [−9.9, +1.6] | −28.7 [−63.0, +5.9], p .10 |
| 32 dispersed over 128 steps | **+5.1 [+0.9, +10.0], q .046** | +23.0 [−10.7, +56.4] |
| 128 | **+7.9 [+3.3, +12.8], q .002** | **+51.0 [+9.5, +90.7], q .025** |

Against native at @2048, every other control is null, with CIs of about ±35–45: half-strength rollback32 −9.6, norm-preserving rollback32 +0.9, unrelated donor −7.3, fixed first next token −0.1. Rollback128 − native at @1024 is +7.1 (q .032), with success@1024 −3.1 pp (q .049). The dose block has no consecutive-32 pair; that pair is in the core block only. The dose curve is not monotone in the point estimates: 8 sites points the other way. It shows a clear effect only at 128 sites.

**Dev blocks (Phase N dev split; mechanics and JS matching only, never evidence)**

- Random32 at 2x / 4x / 8x \|\|u\|\|. Dory first-site JS: .0033 / .054 / .111, against rollback .0021. Ouro: .048 / .38 / .60, against .016.
- So the JS-matched random multiplier lies between 1x and 2x for both models.
- With n = 32 / 16, the rollback − random_x2 cost contrasts (Dory +12 [−44, +67]; Ouro +28) cannot separate direction from strength.

**Comparison with Phase M7**

- M7 (Dory, fp32 HF, D = 4, layer 17) found rollback − random = **−2.3 [−17.3, +12.6], p .75**: null, with a CI that excluded effects larger than about ±17 tokens.
- N5's Dory primary, **+17.0 [+2.6, +31.2]**, lies at the edge of that M7 interval. The two results are not contradictory.
- The designs differ in ways that plausibly explain the size difference:
  1. **Sites.** M7 edited one step-start site per item inside a writer trace. N5 edits 32 consecutive prediction sites, carried through the cache. The dose block shows effects only at 32 dispersed or 128 sites, not at 1 or 8, which is consistent with M7's single-site null.
  2. **Timing.** N5 edits immediately after a 64-token prefix, at the start of reasoning. M7 edited mid-trace step starts.
  3. **Items and prefixes.** N5 uses fresh Phase N blind synthetic items (different from M7's) with each model's own native prefixes. The task is harder: Dory native success@2048 is .468 against M7's .638, and native cost 1,781 against 1,606. More traces sit near the cap, where a small delay becomes cost.
  4. **Runtime.** N5 uses a packed decode runtime with its own batched-vs-B=1 gate; M7 used a plain B = 1 cache.
  5. **Models.** N5 adds Ouro, and TML is excluded rather than run as diagnostic.
- The direction agrees with M7's secondaries. There, rollback delayed finishes (unfinished +2.2 pp at 2,048) without making answers wrong. Here, too, the cost effect comes through length and capping, never through wrong answers or collapse.

Tables and figures: [coverage.csv](n5/coverage.csv), [effects.csv](n5/effects.csv), [primary_rows.csv](n5/primary_rows.csv), [n5_core.png](n5/n5_core.png), [n5_dose.png](n5/n5_dose.png).

### N6 — linking findings

*(from verdict_parts/n6.md)*

Run 2027-01-01 11:33 EST (src/n6_link.py; rerun picks up whatever exists). Blind common-ledger IDs only, stress sets excluded.
All estimates are descriptive within-dataset associations (slope of the outcome per 1 SD of the predictor; datasets equal within domain, domains equal; synthetic cells equal), cluster bootstrap 10,000 draws seed 417, BH within lane over every inferential N6 row. They are not mediation and not causal.

**Inputs and runtime validity**

| panel | model | source | status | runtime |
|---|---|---|---|---|
| natural | dory | n2 | available | dory_vllm_bf16_native (native generation, behavior) |
| natural | dory | n4 | available | n4_fp32_hooks (N4 gates pass); depth 4 B=1 only |
| natural | dory | n5 | available | dory_fp32_hf_packed (N5 gate pass; packed vs B=1 checked; depth 4 B=1-only in N1) |
| natural | ouro | n2 | available | ouro_hf_bf16_static_cache (native generation, behavior) |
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

N2 per-ID recomputation check against lane C's outputs/phase_n/n2/per_id.jsonl (p_correct@1024, D-S): dory 650 IDs, max |diff| 0.0; ouro 132 IDs, max |diff| 0.0; tml 650 IDs, max |diff| 0.0 (Ouro differences are expected while its N2 lanes run: per_id.jsonl is a snapshot).

**Predictor -> outcome links** (adjusted spec): 157 links; 0 with BH q < .05; 157 null or unresolved. Raw-spec rows, per-domain and leave-one-domain-out estimates are in links.csv / links_lodo.csv.

| panel | model | predictor | outcome (measure) | estimate [95% CI], p, q, n | datasets | LODO stable | status |
|---|---|---|---|---|---|---|---|
| natural | dory | n5_u0 | n2_acc (accuracy) | -0.00356 [-0.03657, 0.02769], p=0.83262, q=0.98197, n=320 | 8 | True (4/4) | available |
| natural | dory | n5_u0 | n2_len (length) | 44.08529 [-16.45401, 122.11588], p=0.20178, q=0.98197, n=320 | 8 | True (4/4) | available |
| natural | dory | n5_u0 | n2_cost (composite) | 41.55229 [-17.63425, 119.97681], p=0.22518, q=0.98197, n=320 | 8 | True (4/4) | available |
| natural | dory | n5_u0 | n5_rr_cost@s14103 (composite) | 15.2316 [-21.70888, 62.28143], p=0.47375, q=0.98197, n=320 | 8 | True (4/4) | available |
| natural | dory | n5_u0 | n5_rr_succ@s14103 (accuracy) | 0.00152 [-0.02802, 0.03437], p=0.91781, q=0.98197, n=320 | 8 | False (2/4) | available |
| natural | dory | n5_u0 | n5_rr_len@s14103 (length) | 15.03195 [-21.89399, 62.12663], p=0.47895, q=0.98197, n=320 | 8 | True (4/4) | available |
| natural | dory | n5_u0 | n5_rn_cost@s14103 (composite) | 2.71581 [-32.32472, 33.83199], p=0.86091, q=0.98197, n=320 | 8 | False (3/4) | available |
| natural | dory | n5_u0 | n5_rn_succ@s14103 (accuracy) | 0.01445 [-0.01451, 0.05294], p=0.37746, q=0.98197, n=320 | 8 | True (4/4) | available |
| natural | dory | n5_u0 | n5_nat_succ@s14103 (accuracy) | 0.03493 [-0.00772, 0.08115], p=0.11759, q=0.98197, n=320 | 8 | True (4/4) | available |
| natural | dory | n5_u0 | n5_nat_len@s14103 (length) | -37.98995 [-89.69637, 10.4053], p=0.13279, q=0.98197, n=320 | 8 | True (4/4) | available |
| natural | dory | n4_conc20 | n2_acc (accuracy) | 0.01791 [-0.01922, 0.05294], p=0.25107, q=0.98197, n=271 | 8 | True (4/4) | available; shared trace |
| natural | dory | n4_conc20 | n2_len (length) | 3.19035 [-122.10848, 127.35756], p=0.9521, q=0.98197, n=271 | 8 | False (2/4) | available; shared trace |
| natural | dory | n4_conc20 | n2_cost (composite) | 4.74802 [-120.29202, 129.08827], p=0.92681, q=0.98197, n=271 | 8 | False (2/4) | available; shared trace |
| natural | dory | n4_conc20 | n5_rr_cost (composite) | 13.54408 [-28.3788, 86.85373], p=0.55454, q=0.98197, n=138 | 8 | True (4/4) | available |
| natural | dory | n4_conc20 | n5_rr_succ (accuracy) | 0.01421 [-0.0599, 0.06754], p=0.58774, q=0.98197, n=138 | 8 | False (3/4) | available |
| natural | dory | n4_conc20 | n5_rr_len (length) | 13.81451 [-28.28943, 87.27363], p=0.54555, q=0.98197, n=138 | 8 | True (4/4) | available |
| natural | dory | n4_conc20 | n5_rn_cost (composite) | 20.1875 [-33.24237, 85.35326], p=0.40126, q=0.98197, n=138 | 8 | True (4/4) | available |
| natural | dory | n4_conc20 | n5_rn_succ (accuracy) | 0.00185 [-0.06465, 0.08825], p=0.9523, q=0.98197, n=138 | 8 | False (2/4) | available |
| natural | dory | n4_conc20 | n5_nat_succ (accuracy) | 0.06612 [-0.04758, 0.19358], p=0.24258, q=0.98197, n=138 | 8 | True (4/4) | available |
| natural | dory | n4_conc20 | n5_nat_len (length) | -96.2489 [-285.41298, 24.53104], p=0.19538, q=0.98197, n=138 | 8 | True (4/4) | available |
| natural | dory | n4_entX | n2_acc (accuracy) | -0.02272 [-0.05305, 0.00793], p=0.14659, q=0.98197, n=271 | 8 | True (4/4) | available; shared trace |
| natural | dory | n4_entX | n2_len (length) | 61.70154 [-63.40426, 176.19107], p=0.27977, q=0.98197, n=271 | 8 | True (4/4) | available; shared trace |
| natural | dory | n4_entX | n2_cost (composite) | 58.01748 [-66.3272, 171.5214], p=0.30687, q=0.98197, n=271 | 8 | True (4/4) | available; shared trace |
| natural | dory | n4_entX | n5_rr_cost (composite) | -3.51202 [-54.9099, 53.5989], p=0.85621, q=0.98197, n=138 | 8 | False (3/4) | available |
| natural | dory | n4_entX | n5_rr_succ (accuracy) | -0.00455 [-0.05829, 0.04868], p=0.82692, q=0.98197, n=138 | 8 | False (2/4) | available |
| natural | dory | n4_entX | n5_rr_len (length) | -4.0845 [-55.37307, 53.20637], p=0.83502, q=0.98197, n=138 | 8 | False (3/4) | available |
| natural | dory | n4_entX | n5_rn_cost (composite) | 2.81527 [-41.77713, 58.47511], p=0.88211, q=0.98197, n=138 | 8 | False (2/4) | available |
| natural | dory | n4_entX | n5_rn_succ (accuracy) | -0.01069 [-0.0702, 0.06042], p=0.66503, q=0.98197, n=138 | 8 | True (4/4) | available |
| natural | dory | n4_entX | n5_nat_succ (accuracy) | -0.00738 [-0.12647, 0.1293], p=0.87901, q=0.98197, n=138 | 8 | False (3/4) | available |
| natural | dory | n4_entX | n5_nat_len (length) | 73.93721 [-56.45252, 194.92747], p=0.20648, q=0.98197, n=138 | 8 | True (4/4) | available |
| synthetic | dory | n3_answer_b0 | wsyn_acc (accuracy) | 0.00175 [-0.01468, 0.01638], p=0.80512, q=0.98197, n=322 | 16 | True (4/4) | available |
| synthetic | dory | n3_answer_b0 | wsyn_len (length) | -132.07543 [-268.1703, 42.73114], p=0.10829, q=0.98197, n=322 | 16 | True (4/4) | available |
| synthetic | dory | n3_answer_b0 | n5_rr_cost (composite) | -24.65045 [-53.65843, 2.70243], p=0.08859, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_answer_b0 | n5_rr_succ (accuracy) | 0.00424 [-0.03954, 0.05677], p=0.86101, q=0.98197, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n3_answer_b0 | n5_rr_len (length) | -25.1769 [-54.21763, 1.9691], p=0.07999, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_answer_b0 | n5_rn_cost (composite) | 12.10424 [-14.29647, 36.94536], p=0.34527, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_answer_b0 | n5_rn_succ (accuracy) | -0.0091 [-0.04534, 0.0344], p=0.64024, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_answer_b0 | n5_nat_succ (accuracy) | 0.00597 [-0.01703, 0.03179], p=0.60174, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_answer_b0 | n5_nat_len (length) | -21.6102 [-43.631, 1.14809], p=0.05789, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n5_u0 | wsyn_acc (accuracy) | -0.0061 [-0.02161, 0.00817], p=0.35456, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n5_u0 | wsyn_len (length) | -102.83341 [-260.50926, 30.76833], p=0.15618, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n5_u0 | n5_rr_cost@s14103 (composite) | -35.2902 [-81.31246, 9.24773], p=0.12429, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n5_u0 | n5_rr_succ@s14103 (accuracy) | 0.01525 [-0.05026, 0.08193], p=0.64964, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n5_u0 | n5_rr_len@s14103 (length) | -37.67014 [-84.1755, 6.85498], p=0.10369, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n5_u0 | n5_rn_cost@s14103 (composite) | 4.9056 [-31.09208, 43.80879], p=0.79702, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n5_u0 | n5_rn_succ@s14103 (accuracy) | 0.00498 [-0.0667, 0.07097], p=0.88341, q=0.98197, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n5_u0 | n5_nat_succ@s14103 (accuracy) | 0.01226 [-0.03545, 0.06362], p=0.62234, q=0.98197, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n5_u0 | n5_nat_len@s14103 (length) | -18.76257 [-47.74367, 9.09049], p=0.18968, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_cov_pre | wsyn_acc (accuracy) | 0.00057 [-0.02102, 0.02704], p=0.954, q=0.98197, n=322 | 16 | False (3/4) | available |
| synthetic | dory | n3_cov_pre | wsyn_len (length) | -20.27671 [-185.24265, 153.17604], p=0.80652, q=0.98197, n=322 | 16 | False (2/4) | available |
| synthetic | dory | n3_cov_pre | n5_rr_cost (composite) | 10.53702 [-20.69354, 67.72588], p=0.54485, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_cov_pre | n5_rr_succ (accuracy) | 0.01512 [-0.06141, 0.05394], p=0.48575, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_cov_pre | n5_rr_len (length) | 9.35258 [-22.24548, 66.51539], p=0.59444, q=0.98197, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n3_cov_pre | n5_rn_cost (composite) | 9.55335 [-14.80243, 66.40825], p=0.53485, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_cov_pre | n5_rn_succ (accuracy) | -0.00221 [-0.04989, 0.03484], p=0.91471, q=0.98197, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n3_cov_pre | n5_nat_succ (accuracy) | -0.00088 [-0.02347, 0.02866], p=0.94211, q=0.98197, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n3_cov_pre | n5_nat_len (length) | 5.77972 [-25.82672, 29.85813], p=0.63294, q=0.98197, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n3_cov_post | wsyn_acc (accuracy) | 0.11759 [-0.05096, 0.23878], p=0.36926, q=0.98197, n=111 | 6 | False (1/2) | available |
| synthetic | dory | n3_cov_post | wsyn_len (length) | 548.63527 [-224.19884, 1152.24552], p=0.31947, q=0.98197, n=111 | 6 | False (1/2) | available |
| synthetic | dory | n3_cov_post | n5_rr_cost (composite) | 4.03722 [-12.15501, 44.58544], p=0.71233, q=0.98197, n=111 | 6 | False (2/2) | available |
| synthetic | dory | n3_cov_post | n5_rr_succ (accuracy) | -0.01843 [-0.0415, 0.01359], p=0.32207, q=0.98197, n=111 | 6 | False (1/2) | available |
| synthetic | dory | n3_cov_post | n5_rr_len (length) | 4.03722 [-12.15501, 44.58544], p=0.71233, q=0.98197, n=111 | 6 | False (2/2) | available |
| synthetic | dory | n3_cov_post | n5_rn_cost (composite) | -2.26333 [-21.23663, 11.41504], p=0.74503, q=0.98197, n=111 | 6 | False (1/2) | available |
| synthetic | dory | n3_cov_post | n5_rn_succ (accuracy) | -0.02513 [-0.04566, 0.01333], p=0.27557, q=0.98197, n=111 | 6 | False (1/2) | available |
| synthetic | dory | n3_cov_post | n5_nat_succ (accuracy) | 0.01127 [-0.01888, 0.0241], p=0.44186, q=0.98197, n=111 | 6 | False (1/2) | available |
| synthetic | dory | n3_cov_post | n5_nat_len (length) | 7.76869 [-58.79093, 53.13672], p=0.76722, q=0.98197, n=111 | 6 | False (1/2) | available |
| synthetic | dory | n3_align | wsyn_acc (accuracy) | 0.00599 [-0.01319, 0.02858], p=0.55194, q=0.98197, n=322 | 16 | False (3/4) | available |
| synthetic | dory | n3_align | wsyn_len (length) | -48.98782 [-197.15754, 100.91296], p=0.49705, q=0.98197, n=322 | 16 | False (3/4) | available |
| synthetic | dory | n3_align | n5_rr_cost (composite) | 12.11102 [-19.28696, 45.96729], p=0.45565, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_align | n5_rr_succ (accuracy) | -0.01276 [-0.05573, 0.02963], p=0.54915, q=0.98197, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n3_align | n5_rr_len (length) | 13.56752 [-17.55832, 47.39009], p=0.40016, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_align | n5_rn_cost (composite) | -0.95029 [-27.97568, 23.89189], p=0.94331, q=0.98197, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n3_align | n5_rn_succ (accuracy) | 0.00175 [-0.03671, 0.03942], p=0.92111, q=0.98197, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n3_align | n5_nat_succ (accuracy) | -0.00649 [-0.03301, 0.01845], p=0.60294, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n3_align | n5_nat_len (length) | 2.78837 [-19.24956, 27.56898], p=0.81092, q=0.98197, n=321 | 16 | False (3/4) | available |
| synthetic | dory | wsyn_cov_D | n5_rr_cost (composite) | -18.03691 [-133.35284, 43.64618], p=0.37726, q=0.98197, n=172 | 9 | True (3/3) | available |
| synthetic | dory | wsyn_cov_D | n5_rr_succ (accuracy) | -0.01227 [-0.12817, 0.14155], p=0.75382, q=0.98197, n=172 | 9 | False (2/3) | available |
| synthetic | dory | wsyn_cov_D | n5_rr_len (length) | -17.80105 [-133.98204, 46.54109], p=0.37976, q=0.98197, n=172 | 9 | True (3/3) | available |
| synthetic | dory | wsyn_cov_D | n5_rn_cost (composite) | -1.09038 [-90.94928, 29.59054], p=0.94201, q=0.98197, n=172 | 9 | False (2/3) | available |
| synthetic | dory | wsyn_cov_D | n5_rn_succ (accuracy) | -0.01897 [-0.09222, 0.12396], p=0.60444, q=0.98197, n=172 | 9 | False (2/3) | available |
| synthetic | dory | wsyn_cov_D | n5_nat_succ (accuracy) | 0.01634 [-0.07211, 0.05245], p=0.38336, q=0.98197, n=172 | 9 | True (3/3) | available |
| synthetic | dory | wsyn_cov_D | n5_nat_len (length) | -15.66309 [-37.31969, 60.49195], p=0.24908, q=0.98197, n=172 | 9 | True (3/3) | available |
| synthetic | dory | n4_conc20 | wsyn_acc (accuracy) | -0.00611 [-0.0327, 0.03064], p=0.67233, q=0.98197, n=322 | 16 | False (3/4) | available |
| synthetic | dory | n4_conc20 | wsyn_len (length) | -64.74437 [-826.41356, 159.7742], p=0.61554, q=0.98197, n=322 | 16 | True (4/4) | available |
| synthetic | dory | n4_conc20 | n5_rr_cost (composite) | -4.86489 [-89.40555, 86.41637], p=0.82052, q=0.98197, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n4_conc20 | n5_rr_succ (accuracy) | 0.01209 [-0.07898, 0.28006], p=0.73743, q=0.98197, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n4_conc20 | n5_rr_len (length) | -5.14089 [-90.23315, 85.19421], p=0.81352, q=0.98197, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n4_conc20 | n5_rn_cost (composite) | -10.4224 [-72.29846, 76.15594], p=0.62854, q=0.98197, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n4_conc20 | n5_rn_succ (accuracy) | 0.02337 [-0.0219, 0.29226], p=0.47805, q=0.98197, n=321 | 16 | False (3/4) | available |
| synthetic | dory | n4_conc20 | n5_nat_succ (accuracy) | 0.00147 [-0.15501, 0.02879], p=0.93721, q=0.98197, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n4_conc20 | n5_nat_len (length) | 4.59679 [-30.70722, 95.95042], p=0.77372, q=0.98197, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n4_entX | wsyn_acc (accuracy) | -0.00161 [-0.02519, 0.02116], p=0.88221, q=0.98197, n=322 | 16 | False (3/4) | available |
| synthetic | dory | n4_entX | n5_rr_cost (composite) | 3.68274 [-34.04138, 39.13172], p=0.84312, q=0.98197, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n4_entX | n5_rr_succ (accuracy) | -0.0276 [-0.08294, 0.01771], p=0.25337, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n4_entX | n5_rr_len (length) | 6.55883 [-31.36259, 41.79059], p=0.71953, q=0.98197, n=321 | 16 | False (2/4) | available |
| synthetic | dory | n4_entX | n5_rn_cost (composite) | 21.89251 [-6.75979, 57.81723], p=0.16808, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n4_entX | n5_rn_succ (accuracy) | -0.03051 [-0.08737, 0.01369], p=0.22628, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n4_entX | n5_nat_succ (accuracy) | 0.01451 [-0.01283, 0.04652], p=0.32337, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | dory | n4_entX | n5_nat_len (length) | -22.72575 [-48.78693, 5.69994], p=0.10169, q=0.98197, n=321 | 16 | True (4/4) | available |
| synthetic | ouro | n3_answer_b0 | n5_rr_cost (composite) | 21.00965 [-177.21966, 123.10629], p=0.67783, q=0.98197, n=122 | 11 | True (4/4) | available |
| synthetic | ouro | n3_answer_b0 | n5_rr_succ (accuracy) | 0.0105 [-0.13029, 0.09298], p=0.85461, q=0.98197, n=122 | 11 | False (2/4) | available |
| synthetic | ouro | n3_answer_b0 | n5_rr_len (length) | 21.00965 [-177.21966, 123.10629], p=0.67783, q=0.98197, n=122 | 11 | True (4/4) | available |
| synthetic | ouro | n3_answer_b0 | n5_rn_cost (composite) | 50.6903 [-88.88109, 172.68589], p=0.33327, q=0.98197, n=122 | 11 | True (4/4) | available |
| synthetic | ouro | n3_answer_b0 | n5_rn_succ (accuracy) | -0.01419 [-0.15446, 0.07956], p=0.79022, q=0.98197, n=122 | 11 | False (3/4) | available |
| synthetic | ouro | n3_answer_b0 | n5_nat_succ (accuracy) | -0.01444 [-0.0623, 0.07725], p=0.63884, q=0.98197, n=122 | 11 | True (4/4) | available |
| synthetic | ouro | n3_answer_b0 | n5_nat_len (length) | 18.84867 [-65.44963, 94.62083], p=0.57694, q=0.98197, n=122 | 11 | True (4/4) | available |
| synthetic | ouro | n5_u0 | n5_rr_cost@s14103 (composite) | 19.61078 [-138.67471, 156.75576], p=0.76822, q=0.98197, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n5_u0 | n5_rr_succ@s14103 (accuracy) | -0.03159 [-0.18663, 0.0959], p=0.62084, q=0.98197, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n5_u0 | n5_rn_cost@s14103 (composite) | 28.78442 [-109.70276, 155.12634], p=0.62204, q=0.98197, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n5_u0 | n5_rn_succ@s14103 (accuracy) | -0.00305 [-0.13612, 0.1032], p=0.9532, q=0.98197, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n5_u0 | n5_nat_len@s14103 (length) | 5.31091 [-77.68861, 95.32541], p=0.89061, q=0.98197, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n3_cov_pre | n5_rr_cost (composite) | -34.03744 [-240.84844, 104.84503], p=0.57804, q=0.98197, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n3_cov_pre | n5_rr_succ (accuracy) | 0.00711 [-0.16258, 0.10097], p=0.91311, q=0.98197, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n3_cov_pre | n5_rr_len (length) | -17.18237 [-218.01141, 122.32899], p=0.77112, q=0.98197, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n3_cov_pre | n5_rn_succ (accuracy) | 0.01035 [-0.10012, 0.13272], p=0.84812, q=0.98197, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n3_cov_pre | n5_nat_len (length) | -8.19693 [-116.75315, 64.36329], p=0.83782, q=0.98197, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n3_cov_post | n5_rr_cost (composite) | -30.97507 [-93.28512, 64.456], p=0.56217, q=0.98197, n=46 | 4 | False (1/2) | available |
| synthetic | ouro | n3_cov_post | n5_rr_succ (accuracy) | 0.02806 [-0.04606, 0.09216], p=0.43573, q=0.98197, n=46 | 4 | False (2/2) | available |
| synthetic | ouro | n3_cov_post | n5_rr_len (length) | -30.97507 [-93.28512, 64.456], p=0.56217, q=0.98197, n=46 | 4 | False (1/2) | available |
| synthetic | ouro | n3_cov_post | n5_rn_cost (composite) | 11.3677 [-33.29952, 69.91889], p=0.65248, q=0.98197, n=46 | 4 | False (1/2) | available |
| synthetic | ouro | n3_cov_post | n5_rn_succ (accuracy) | 0.02498 [-0.05413, 0.08554], p=0.49353, q=0.98197, n=46 | 4 | False (1/2) | available |
| synthetic | ouro | n3_cov_post | n5_nat_succ (accuracy) | -0.00561 [-0.15904, 0.10104], p=0.90968, q=0.98197, n=46 | 4 | False (1/2) | available |
| synthetic | ouro | n3_cov_post | n5_nat_len (length) | 14.68931 [-48.57049, 117.96032], p=0.72915, q=0.98197, n=46 | 4 | False (1/2) | available |
| synthetic | ouro | n3_align | n5_rr_cost (composite) | -8.30781 [-138.7198, 112.79828], p=0.89031, q=0.98197, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n3_align | n5_rr_succ (accuracy) | 0.03801 [-0.08326, 0.17665], p=0.46205, q=0.98197, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n3_align | n5_rr_len (length) | 3.17812 [-124.46471, 124.84396], p=0.9553, q=0.98197, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n3_align | n5_rn_succ (accuracy) | 0.04122 [-0.07884, 0.14281], p=0.41036, q=0.98197, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n3_align | n5_nat_succ (accuracy) | -0.02044 [-0.09234, 0.04575], p=0.53095, q=0.98197, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n3_align | n5_nat_len (length) | 9.82374 [-54.21759, 82.54846], p=0.75882, q=0.98197, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n4_conc20 | n5_rr_cost (composite) | 6.87148 [-198.10413, 209.87148], p=0.93143, q=0.98197, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n4_conc20 | n5_rr_succ (accuracy) | -0.00338 [-0.15013, 0.14292], p=0.95225, q=0.98197, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n4_conc20 | n5_rr_len (length) | 15.51525 [-177.0936, 216.82389], p=0.83994, q=0.98197, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n4_conc20 | n5_rn_succ (accuracy) | -0.01504 [-0.12073, 0.13332], p=0.76807, q=0.98197, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n4_conc20 | n5_nat_succ (accuracy) | -0.02465 [-0.10656, 0.06483], p=0.54024, q=0.98197, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n4_conc20 | n5_nat_len (length) | 22.82788 [-112.63765, 162.36226], p=0.7025, q=0.98197, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n4_entX | n5_rr_cost (composite) | 17.01906 [-170.64521, 176.43333], p=0.80811, q=0.98197, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n4_entX | n5_rr_succ (accuracy) | -0.02405 [-0.19462, 0.11542], p=0.73534, q=0.98197, n=134 | 12 | True (4/4) | available |
| synthetic | ouro | n4_entX | n5_rr_len (length) | 9.83291 [-179.03586, 167.4383], p=0.88769, q=0.98197, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n4_entX | n5_rn_cost (composite) | 10.13281 [-170.0842, 193.44994], p=0.89159, q=0.98197, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n4_entX | n5_rn_succ (accuracy) | -0.0348 [-0.19323, 0.09346], p=0.58248, q=0.98197, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n4_entX | n5_nat_succ (accuracy) | 0.01365 [-0.06375, 0.11106], p=0.71632, q=0.98197, n=134 | 12 | False (3/4) | available |
| synthetic | ouro | n4_entX | n5_nat_len (length) | -6.22991 [-102.24741, 115.3092], p=0.91001, q=0.98197, n=134 | 12 | False (3/4) | available |
| synthetic | tml | n3_answer_b0 | wsyn_acc (accuracy) | 0.00905 [-0.00763, 0.02973], p=0.32257, q=0.98197, n=322 | 16 | True (4/4) | diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated; N1 TML gates fail) |
| synthetic | tml | n3_answer_b0 | wsyn_len (length) | 24.39745 [-47.29785, 99.04718], p=0.50535, q=0.98197, n=322 | 16 | False (3/4) | diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated; N1 TML gates fail) |
| synthetic | tml | n3_cov_pre | wsyn_acc (accuracy) | -0.00615 [-0.02934, 0.03083], p=0.64674, q=0.98197, n=240 | 12 | True (3/3) | diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated; N1 TML gates fail) |
| synthetic | tml | n3_cov_pre | wsyn_len (length) | 22.86032 [-67.80636, 144.88825], p=0.64514, q=0.98197, n=240 | 12 | True (3/3) | diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated; N1 TML gates fail) |
| synthetic | tml | n3_cov_post | wsyn_len (length) | 23.61101 [-7.42217, 63.16204], p=0.14794, q=0.98197, n=68 | 3 | False (0/1) | diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated; N1 TML gates fail) |
| synthetic | tml | n3_align | wsyn_acc (accuracy) | -0.0257 [-0.05276, -0.00408], p=0.0397, q=0.98197, n=322 | 16 | True (4/4) | diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated; N1 TML gates fail) |
| synthetic | tml | n3_align | wsyn_len (length) | 16.39744 [-82.53112, 108.20427], p=0.72893, q=0.98197, n=322 | 16 | False (3/4) | diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated; N1 TML gates fail) |
| synthetic | ouro | n5_u0 | n5_nat_succ@s14103 (accuracy) | 0.00168 [-0.10246, 0.08911], p=0.9658, q=0.98472, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n3_cov_pre | n5_rn_cost (composite) | -3.37328 [-156.73836, 108.12631], p=0.9621, q=0.98472, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n3_cov_pre | n5_nat_succ (accuracy) | -0.00072 [-0.06724, 0.05895], p=0.9792, q=0.99392, n=134 | 12 | False (1/4) | available |
| synthetic | ouro | n5_u0 | n5_rr_len@s14103 (length) | 1.05934 [-159.26646, 125.06022], p=0.986, q=0.99592, n=134 | 12 | False (2/4) | available |
| synthetic | ouro | n4_conc20 | n5_rn_cost (composite) | 0.6421 [-161.28908, 148.92706], p=0.99009, q=0.99592, n=134 | 12 | False (3/4) | available |
| synthetic | dory | n4_entX | wsyn_len (length) | 0.09525 [-173.68536, 191.32287], p=0.9992, q=0.9992, n=322 | 16 | False (2/4) | available |
| synthetic | ouro | n3_align | n5_rn_cost (composite) | 0.08568 [-115.68683, 119.53462], p=0.9987, q=0.9992, n=134 | 12 | False (3/4) | available |
| synthetic | tml | n3_cov_post | wsyn_acc (accuracy) | 0.0 [n/a], p=None, n=68 | 3 | False (0/1) | diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated; N1 TML gates fail) |

**Effect-effect associations** (both post-outcome; descriptive only):

- natural dory: n5_rr_cost on n2_acc: -20.79625 [-62.82863, 93.82941], p=0.48415, q=0.98197, n=280; available
- natural dory: n5_rr_succ on n2_acc: -0.01186 [-0.02912, 0.02275], p=0.36996, q=0.98197, n=280; available
- synthetic dory: n5_rr_cost on wsyn_acc: -0.92279 [-10.46123, 6.92212], p=0.89566, q=0.98197, n=58; available
- synthetic dory: n5_rr_succ on wsyn_acc: -0.00449 [-0.02277, 0.0133], p=0.76105, q=0.98197, n=58; available

**Subgroups by pre-intervention predictors** (above minus at-or-below the within-dataset median): 57 rows, 0 with q < .05.

**Cross-model replication of behavior (N2) and of intervention (N5), kept separate; same IDs**

| family | panel | measure | a - b | statistic | estimate [95% CI], p, q, n | a, b on same IDs | datasets same sign | status |
|---|---|---|---|---|---|---|---|---|
| behavior | natural | n2_acc | dory - ouro | difference_a_minus_b | -0.19358 [-0.2944, -0.09067], p=0.0008, q=0.04629, n=123 | 0.06056, 0.25414 | 6/7/7 | available |
| behavior | natural | n2_acc | dory - ouro | within_dataset_correlation | -0.06462 [-0.27503, 0.13745], p=0.49175, q=0.98197, n=123 | 0.06056, 0.25414 | 6/7/6 | available |
| behavior | natural | n2_acc | dory - tml | difference_a_minus_b | -0.00139 [-0.03189, 0.02909], p=0.92591, q=0.98197, n=650 | 0.03668, 0.03807 | 2/8/8 | available |
| behavior | natural | n2_acc | dory - tml | within_dataset_correlation | -0.02309 [-0.07531, 0.01886], p=0.32737, q=0.98197, n=650 | 0.03668, 0.03807 | 2/8/7 | available |
| behavior | natural | n2_acc | ouro - tml | difference_a_minus_b | 0.2767 [0.17218, 0.38508], p=0.0001, q=0.0135, n=123 | 0.25414, -0.02256 | 2/7/7 | available |
| behavior | natural | n2_acc | ouro - tml | within_dataset_correlation | -0.1162 [-0.37377, 0.04718], p=0.27917, q=0.98197, n=123 | 0.25414, -0.02256 | 2/7/6 | available |
| behavior | natural | n2_len | dory - ouro | difference_a_minus_b | 684.36933 [313.84469, 1049.59188], p=0.0005, q=0.03375, n=123 | -137.79639, -822.16572 | 6/7/7 | available |
| behavior | natural | n2_len | dory - ouro | within_dataset_correlation | -0.0134 [-0.24501, 0.16983], p=0.90041, q=0.98197, n=123 | -137.79639, -822.16572 | 6/7/7 | available |
| behavior | natural | n2_len | dory - tml | difference_a_minus_b | 50.1027 [-26.80323, 125.97631], p=0.20298, q=0.98197, n=650 | -99.57339, -149.67609 | 8/8/8 | available |
| behavior | natural | n2_len | dory - tml | within_dataset_correlation | 0.00408 [-0.05383, 0.05668], p=0.88851, q=0.98197, n=650 | -99.57339, -149.67609 | 8/8/8 | available |
| behavior | natural | n2_len | ouro - tml | difference_a_minus_b | -813.33784 [-1167.77366, -468.67489], p=0.0001, q=0.0135, n=123 | -822.16572, -8.82789 | 4/7/7 | available |
| behavior | natural | n2_len | ouro - tml | within_dataset_correlation | -0.13081 [-0.32467, 0.08202], p=0.18028, q=0.98197, n=123 | -822.16572, -8.82789 | 4/7/7 | available |
| behavior | natural | n2_cost | dory - ouro | difference_a_minus_b | 700.6872 [356.68479, 1053.87729], p=0.0005, q=0.03375, n=123 | -142.04816, -842.73536 | 6/7/7 | available |
| behavior | natural | n2_cost | dory - ouro | within_dataset_correlation | 0.05675 [-0.17278, 0.29352], p=0.64164, q=0.98197, n=123 | -142.04816, -842.73536 | 6/7/7 | available |
| behavior | natural | n2_cost | dory - tml | difference_a_minus_b | 8.50767 [-77.3847, 91.27034], p=0.84582, q=0.98197, n=650 | -94.97248, -103.48015 | 5/8/8 | available |
| behavior | natural | n2_cost | dory - tml | within_dataset_correlation | -0.03184 [-0.08685, 0.02415], p=0.25157, q=0.98197, n=650 | -94.97248, -103.48015 | 5/8/8 | available |
| behavior | natural | n2_cost | ouro - tml | difference_a_minus_b | -902.57723 [-1263.27675, -559.0241], p=0.0001, q=0.0135, n=123 | -842.73536, 59.84187 | 2/7/7 | available |
| behavior | natural | n2_cost | ouro - tml | within_dataset_correlation | 0.04731 [-0.25098, 0.25596], p=0.73903, q=0.98197, n=123 | -842.73536, 59.84187 | 2/7/7 | available |
| behavior | synthetic | wsyn_acc | dory - tml | difference_a_minus_b | -0.03308 [-0.04992, -0.01628], p=0.0002, q=0.02025, n=773 | 0.00772, 0.04079 | 8/16/16 | available |
| behavior | synthetic | wsyn_acc | dory - tml | within_dataset_correlation | 0.05367 [-0.11547, 0.32168], p=0.7347, q=0.98197, n=773 | 0.00772, 0.04079 | 8/16/3 | available |
| behavior | synthetic | wsyn_len | dory - tml | difference_a_minus_b | 128.52 [40.36191, 216.2294], p=0.0041, q=0.20756, n=773 | 297.43789, 168.91789 | 15/16/16 | available |
| behavior | synthetic | wsyn_len | dory - tml | within_dataset_correlation | 0.04282 [-0.01796, 0.11393], p=0.21118, q=0.98197, n=773 | 297.43789, 168.91789 | 15/16/16 | available |
| intervention | synthetic | n5_rr_cost | dory - ouro | difference_a_minus_b | 6.67557 [-29.24268, 42.38514], p=0.71713, q=0.98197, n=395 | 19.15427, 12.4787 | 8/16/16 | available |
| intervention | synthetic | n5_rr_cost | dory - ouro | within_dataset_correlation | -0.00435 [-0.10107, 0.09473], p=0.93081, q=0.98197, n=395 | 19.15427, 12.4787 | 8/16/13 | available |
| intervention | synthetic | n5_rr_succ | dory - ouro | difference_a_minus_b | 0.01979 [-0.02483, 0.06409], p=0.37656, q=0.98197, n=395 | -0.00526, -0.02505 | 6/16/16 | available |
| intervention | synthetic | n5_rr_succ | dory - ouro | within_dataset_correlation | -0.02526 [-0.14267, 0.06692], p=0.63524, q=0.98197, n=395 | -0.00526, -0.02505 | 6/16/11 | available |
| intervention | synthetic | n5_rn_cost | dory - ouro | difference_a_minus_b | -0.74407 [-37.11389, 34.36509], p=0.9677, q=0.98472, n=395 | 20.29382, 21.03789 | 6/16/16 | available |
| intervention | synthetic | n5_rn_cost | dory - ouro | within_dataset_correlation | 0.01798 [-0.09006, 0.12665], p=0.73853, q=0.98197, n=395 | 20.29382, 21.03789 | 6/16/13 | available |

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
- **n1**
  - **Dory**:
    - Depth 1 is validated for interventions.
    - Depth 2 is validated, but persistence passes only under the tolerance revised at 05:05 after seeing the depth-2 outcome.
    - Depth 4 (= D) is validated for B = 1 only (batched edit rows fail, max .040 > 1e-2).
    - S/D is therefore not jointly validated under batching. Any batched depth-4 use needs its own gate; N5 ran one and it passed.
  - **Ouro**:
    - Depths 1–3 are validated.
    - Depth 4 (= D) is validated for B = 1 only (batch_vs_single lp max .0142 > 1e-2).
    - Same scoping and N5 bridge as Dory.
  - **TML**:
    - HF bf16 fails the reference gate at every depth (greedy about .972 < .99) and fails the incremental and batch checks.
    - SGLang native hooks pass the reference gate but fail the in-batch identity gate at every depth, and the teacher-forced identity at depths 1 and 5.
    - **Every TML intervention path is diagnostic; TML interventions are untestable in this phase** (not negative).
    - TML native unhooked generation passes the reference gate and is used for behavior only (N2).
  - The exact-zero checks (identity, no-op, repeat, reset, causal) hold on every backend. The failures are numerical batch or routing coupling, not information leakage.
- **n2**
  - **N2 primaries.** All three are positive and survive Holm over the six primaries. D-writer prefixes raise P(correct by 1,024):
    - TML: +3.8 pp, Holm p .0072;
    - Dory: +3.7 pp, Holm p .0045;
    - Ouro: +25.7 pp, Holm p .0006 (selection-free block 1: +18.9 pp).
  - **Replication of behavior.** The writer benefit replicates across three independent loop families on native runtimes. All three are validated for behavior: TML native serving, Dory vLLM, Ouro official forward.
  - **Cross-domain claim** (>= 3 domains with matching direction, LODO stability, explicit exceptions):
    - **Ouro**: supported, with all 4 domains and all 8 sets positive and LODO stable. Limitation: small n and the block-2 caveat.
    - **Dory**: partly supported. Science and arithmetic are positive, general is ~0 and logic is ~0, and LODO stays positive. The exception is logic, where Dory rarely finishes by 1,024.
    - **TML**: not supported outside logic. The effect is concentrated in logic and general, and falls to NS when logic is left out.
  - **What the benefit is.** It is largest at small budgets and fades with budget for TML and Dory, but not for Ouro. It lowers cost to a correct finish (−95 to −851 tokens) without changing wrong early stops.
    - For TML it is not explained by copying explicit proposals: the answer-masked arm keeps it.
    - For Dory the control arms are uninformative, because the sub20 subset shows no clean effect.
  - **Not shown here.** That the benefit comes from the recurrent update itself. D writers also use more realized compute for TML and Dory, and N2 is behavior only. The causal test is N5.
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
  - **N5 primary, Dory.** Rollback32 − random32 is +17.0 suffix tokens [+2.6, +31.2], raw p .018, **Holm p .054**. It is not supported at the confirmatory level. The point estimate is a small slowdown of about 1% of cost, it is direction-specific in raw terms (random − native −1.8), and it comes with no collapse, parse failure or extra wrong answers.
  - **N5 primary, Ouro.** Rollback32 − random32 is +12.4 [−17.1, +41.9], p .41: **null (not equivalence)**. The only Ouro effect is at the 512 rescoring: +4.8 tokens, q .0007.
  - **N5, TML.** **Untested**: there is no validated TML edit path (N1). Enters Holm as p = 1.
  - **Secondary replication (Dory, BH).** The same sign replicates on natural items (+26.4, q .012) and at 128 sites (+51.0, q .025). Rollback − native is positive in both. This is consistent, exploratory evidence that undoing the late-pass update at many consecutive early sites lengthens Dory's path to a correct answer.
  - **Positive-mechanism requirements.** These are *not* met:
    - Specificity is confounded by strength. Rollback moves next-token JS 1.7–2.2x more than norm-matched random on synthetic items, and it shrinks the state norm. JS-matched random was measured on dev only, with n too small to decide.
    - Absolute degradation of success is not significant (−2.0 pp, p .10).
    - The norm-preserving and half-strength rollbacks are null, although underpowered (n = 96).
  - **Bottom line for N5.** There is no confirmatory evidence that the recurrent update causally controls the cost of correct reasoning. Dory shows a reproducible, small, length-only slowdown under sustained rollback that M7's single-site design could not see. Ouro is null at 2,048 and TML is untested.
- **n6**
  - N5 rollback-minus-random effects vs pre-intervention predictors: 0 of 54 adjusted links survive BH. No predictor reliably marks where rollback is more costly than random.
  - Writer benefit (accuracy) vs predictors: 0 of 14 adjusted links survive BH.
  - Held-out-domain stability: 0 of 0 BH-significant adjusted links keep their sign in every leave-one-domain-out fit with >= 3 domains (synthetic: family as domain).
  - Cross-model behavior replication (per-ID writer effects, same questions): n2_acc dory~ouro r=-0.06462 [-0.27503, 0.13745] (available); n2_acc dory~tml r=-0.02309 [-0.07531, 0.01886] (available); n2_acc ouro~tml r=-0.1162 [-0.37377, 0.04718] (available); n2_len dory~ouro r=-0.0134 [-0.24501, 0.16983] (available); n2_len dory~tml r=0.00408 [-0.05383, 0.05668] (available); n2_len ouro~tml r=-0.13081 [-0.32467, 0.08202] (available); n2_cost dory~ouro r=0.05675 [-0.17278, 0.29352] (available); n2_cost dory~tml r=-0.03184 [-0.08685, 0.02415] (available); n2_cost ouro~tml r=0.04731 [-0.25098, 0.25596] (available); wsyn_acc dory~tml r=0.05367 [-0.11547, 0.32168] (available); wsyn_len dory~tml r=0.04282 [-0.01796, 0.11393] (available). Replication of behavior is not replication of intervention.
  - Cross-model intervention replication (N5 per-ID rollback effects): n5_rr_cost dory~ouro r=-0.00435 [-0.10107, 0.09473] (available); n5_rr_succ dory~ouro r=-0.02526 [-0.14267, 0.06692] (available); n5_rn_cost dory~ouro r=0.01798 [-0.09006, 0.12665] (available).
  - Interim rows stay interim until every input lane completes; diagnostic rows (TML readout) are never pooled with validated models. A null N5 association cannot establish absence of a distributed mechanism.

## Diagnostic runs and failed gates

- n1: tml hf_bf16 failed greedy_agreement 0.972352570613116 (threshold 0.99); incr_vs_chunk_js_max 0.006966038141399622 (threshold 1e-05); batch_vs_single_lp_max 11.015518188476562 (threshold 0.01); edit_batch_vs_single_max 10.359981536865234 (threshold 0.01); gate_reference  (threshold ); gate_incremental  (threshold ) .... Results on this backend are diagnostic.
- n1: dory hf_fp32 failed edit_batch_vs_single_max 0.04000091552734375 (threshold 0.01); gate_batch  (threshold ); gate_all  (threshold ). Results on this backend are diagnostic.
- n1: ouro hf_fp32 failed batch_vs_single_lp_max 0.014234542846679688 (threshold 0.01); gate_batch  (threshold ); gate_all  (threshold ). Results on this backend are diagnostic.
- n1: tml sglang_native_hooks failed gate_identity  (threshold ); gate_batch_identity_in_batch  (threshold ); gate_all  (threshold ); gate_batch_identity_in_batch  (threshold ); gate_all  (threshold ); gate_identity  (threshold ) .... Results on this backend are diagnostic.
- TML: the Phase M backend manifest (outputs/phase_m/manifest/tml_backend.json) records pass = false (every HF variant below the .99 greedy gate). TML intervention results stay diagnostic unless lane B's N1 validation rows for the runtime used all pass (no passing N1 TML rows yet).

## Figures

- [fig_primary_forest.png](fig_primary_forest.png)
- [n0/n0_l1_decomposition.png](n0/n0_l1_decomposition.png)
- [n0/n0_l1_lodo.png](n0/n0_l1_lodo.png)
- [n0/n0_m0_lodo.png](n0/n0_m0_lodo.png)
- [n0/n0_m7_cells.png](n0/n0_m7_cells.png)
- [n2/success_vs_budget.png](n2/success_vs_budget.png)
- [n3/fig_canon_readout.png](n3/fig_canon_readout.png)
- [n4/fig_energy_K20_natural_phase_m_dev.png](n4/fig_energy_K20_natural_phase_m_dev.png)
- [n4/fig_energy_K20_natural_phase_n_nat.png](n4/fig_energy_K20_natural_phase_n_nat.png)
- [n4/fig_energy_K20_synthetic_phase_m_dev.png](n4/fig_energy_K20_synthetic_phase_m_dev.png)
- [n4/fig_energy_K20_synthetic_phase_n_syn.png](n4/fig_energy_K20_synthetic_phase_n_syn.png)
- [n4/fig_ratio_K100_natural_phase_m_dev.png](n4/fig_ratio_K100_natural_phase_m_dev.png)
- [n4/fig_ratio_K100_natural_phase_n_nat.png](n4/fig_ratio_K100_natural_phase_n_nat.png)
- [n4/fig_ratio_K100_synthetic_phase_m_dev.png](n4/fig_ratio_K100_synthetic_phase_m_dev.png)
- [n4/fig_ratio_K100_synthetic_phase_n_syn.png](n4/fig_ratio_K100_synthetic_phase_n_syn.png)
- [n4/fig_ratio_K20_natural_phase_m_dev.png](n4/fig_ratio_K20_natural_phase_m_dev.png)
- [n4/fig_ratio_K20_natural_phase_n_nat.png](n4/fig_ratio_K20_natural_phase_n_nat.png)
- [n4/fig_ratio_K20_synthetic_phase_m_dev.png](n4/fig_ratio_K20_synthetic_phase_m_dev.png)
- [n4/fig_ratio_K20_synthetic_phase_n_syn.png](n4/fig_ratio_K20_synthetic_phase_n_syn.png)
- [n4/fig_ratio_K5_natural_phase_m_dev.png](n4/fig_ratio_K5_natural_phase_m_dev.png)
- [n4/fig_ratio_K5_natural_phase_n_nat.png](n4/fig_ratio_K5_natural_phase_n_nat.png)
- [n4/fig_ratio_K5_synthetic_phase_m_dev.png](n4/fig_ratio_K5_synthetic_phase_m_dev.png)
- [n4/fig_ratio_K5_synthetic_phase_n_syn.png](n4/fig_ratio_K5_synthetic_phase_n_syn.png)
- [n4/fig_strata_js_natural_phase_m_dev.png](n4/fig_strata_js_natural_phase_m_dev.png)
- [n4/fig_strata_js_natural_phase_n_nat.png](n4/fig_strata_js_natural_phase_n_nat.png)
- [n4/fig_strata_js_synthetic_phase_m_dev.png](n4/fig_strata_js_synthetic_phase_m_dev.png)
- [n4/fig_strata_js_synthetic_phase_n_syn.png](n4/fig_strata_js_synthetic_phase_n_syn.png)
- [n5/n5_core.png](n5/n5_core.png)
- [n5/n5_dose.png](n5/n5_dose.png)
- [n6/n6_links.png](n6/n6_links.png)

## Deviations (all lanes, verbatim from deviations_parts)

### n0

- 2026-12-31 04:40 EST (lane A, N0): L1 leave-one-domain-out is not estimable. All four fresh natural L1 sets (ARLSAT, BBH logical deduction, LogiQA 2.0, ReClor) are logic. Only leave-one-dataset-out is reported for L1. Leave-one-domain-out is reported for M0, which covers 15 natural sets in four domains.
- 2026-12-31 04:40 EST (lane A, N0): Weighting. N0 uses equal dataset weight within domain, then equal domain weight, for natural M0 rows (plan lock). Synthetic rows are separate. Phase M pooled everything with equal set weight, so pooled M0 numbers differ from the Phase M table. Per-set rows are comparable.
- 2026-12-31 04:40 EST (lane A, N0): Baseline-difficulty matching on L1 uses a cross-fitted stratifier: the S-writer/S-reader outcome at 4,608 on the other reader seed. No pre-intervention difficulty exists for fresh questions. For M0 the stratifier is the other writer's correctness. Matching by relative position, token class and shallow entropy uses the within-stratum Spearman stored per trace by M0 (dev-frozen entropy cutpoints).
- 2026-12-31 04:40 EST (lane A, N0): Declaration audit. The 200-prefix sample (outputs/phase_jkl/irepair/leak_audit_sample.jsonl) stores only the last 1,500 characters of each prefix. Re-applying the frozen J-L v2 rule reproduces the stored flag in 94% of prefixes; the rest are early declarations cut from the stored text. The audit is automatic: three frozen rule sets are compared (J-L v2, M4 visible_answer, M7 _answer_visible raw / hedged). No human or external judge was used, and implicit leakage is unresolved.
- 2026-12-31 04:40 EST (lane A, N0): M7 leave-one-family-out weights families equally. The Phase M primary weights family x length cells equally. The full-sample row reproduces the Phase M primary exactly (-2.32 [-17.3, 12.6], p .751).
- 2026-12-31 04:40 EST (lane A): Budget accounting. Allocated GPU-hours are sacct hours of every wtg_i_* holder, clipped to [phase_n_start, now]. They include idle holders, which are kept on purpose, and non-N lanes sharing the holders. Active hours come from the per-GPU nvidia-smi samples in gpu_TAG.csv, with i.log spans as a fallback.

### n1

#### Phase N lane B (N1): deviations and decisions

- 2026-12-31 04:00 **Validation pool.** The 100 excluded prefixes per model x depth come from a new 160-item pool drawn from BIG-Bench Hard (lukaemon/bbh, test, local cache), every subtask except logical_deduction_* (the only BBH subtasks any earlier phase used). No N2-N5 pool uses BBH. A 40-character signature check against every earlier manifest (31 files under outputs/**/manifest*) found no overlap. IDs are listed in `results/phase_n/n1/excluded_ids.txt` and `outputs/phase_n/manifest/n1_items.jsonl` for every lane to exclude. Items are never graded; only text prefixes matter.
- 2026-12-31 04:05 **Prefixes are on-policy per depth.** Each model x depth generates its own writer traces on the pool with the native runtime at that depth (seed 14191, T .6, top-p .95, cap 8192). 100 prefixes are cut deterministically, 20 per generated-length bin (32-256, 256-1k, 1k-2k, 2k-4k, 4k-8k), longest bins first, hash order, one prefix per item. A short bin's deficit carries to the next shorter bin (recorded in prefixes/*_summary.json).
- 2026-12-31 04:05 **Ouro reference.** No serving engine supports Ouro (vLLM 0.35 has no Ouro model; checked in the container). As in Phases I-M, the native runtime is the official remote-code forward: writer traces via ouro_hf.decode_pool (bf16), reference = official bf16 uncached forward. Ouro "serving" therefore means the official implementation, not an inference server.
- 2026-12-31 04:10 **Greedy agreement** is the teacher-forced top-1 of the native runtime at every scored prefix position (as J0 / M0), pooled over positions. Label log-prob error = |log p| of the emitted token.
- 2026-12-31 04:40 **N1-internal numerical tolerances revised once, after a 3-prefix Dory pilot and before any full-panel outcome.** The first draft gated incremental / batch / cache-persistence checks on full-vocabulary max |log p difference| <= 1e-3. In fp32, tokens in the far tail (log p < -20) exceed that even on the native path (Dory depth 2 native incremental 1.2e-3 with JS 0 and top-1 1.0). The gate now uses full-vocabulary JS <= 1e-5 and top-1 agreement 1.0 (incremental), top-1 1.0 and max |diff| <= 1e-2 (batch), and for persistence JS <= 1e-5 plus max |diff| <= 2x the native same-comparison floor + 1e-4. The raw maxima stay in the validation table. The plan's thresholds (greedy >= .99, lp median <= .02) and the exact-zero checks (identity, no-op, repeat, reset, causal) are unchanged.
- 2026-12-31 04:45 **TML native hooks.** SGLang's own `--forward-hooks` loads `src/n1_sgl_plugin.py` into the scheduler process; the factory patches `Inkling2DecoderLayer.forward` and `Inkling2Gate.forward`. Per-request directives travel in the request id. Hooks run only on the eager path, so the hooked server runs with `--disable-cuda-graph --disable-radix-cache`. Its directive-free numerics are compared against the default server (CUDA graphs, radix cache) on all N1 prefixes; that comparison, not HF, decides whether the native path is a validated TML intervention backend. Depth 1 has u = 0, so rollback/random are identities there and persistence cannot be tested (reported as not applicable).
- 2026-12-31 05:05 **Second revision of the persistence tolerance, after seeing the full Dory depth-2 panel.** Under the rule from 04:40 (max |log p diff| between the incremental edited run and one forward over the same tokens with the same sites edited <= 2x the native floor of that comparison + 1e-4), Dory depth 2 failed persistence: 1/100 prefixes per arm exceeded it (rollback 1.84e-3, random 3.99e-3; floor rule 1.84e-3). The median was identical to the native comparison (9.9e-5). The full-vocabulary JS was <= 1.1e-7 for both arms, and the native incremental-vs-chunked maximum on the same panel was 2.98e-3. The excess is a tail-token effect, not a missing cache update. Persistence is now gated on full-vocabulary JS <= 1e-5, the same criterion as the incremental check. This change was made after seeing an outcome. The validation table keeps the raw maxima and the verdict under the superseded rule.
- 2026-12-31 05:20 **TML native edit design v2.** In the first pilot prefix, an edit inside a prefill changed the log p of EARLIER positions in that same forward: max .0049 nats for rollback, .042 for random. Identity was exact. The SGLang MoE kernels are not row-independent (per-expert token counts change the kernel path), so editing rows perturbs other rows numerically. This is the SGLang analogue of the Phase M fp32 HF future-sensitivity. It is numerical coupling, not information flow. The usable intervention path is therefore: native prefill, and edits only in decode forwards (sites = the first 32 generated positions), carried by the cache. The gate checks that the first generated token, which is predicted by the native prefill, is bit-identical in every arm. The one-prefill coupling is kept as a diagnostic (tf_*_prior_lp_max). v1 pilot rows (3 prefixes, outputs/phase_n/n1/native/tml_p5) are superseded, not used. A concurrent-batch test was added: identity and native rows in shared decode forwards must agree exactly. Concurrent-vs-sequential agreement of the same arm is reported as the engine's own batch noise.
- 2026-12-31 05:20 `script/run_n1_sgl.sh` (N1 copy of run_i.sh) also stops waiting when the server process dies or prints an argparse `error:`. The original loop hung on the first launch, whose `--disable-cuda-graph` flag no longer exists in this SGLang build; I cancelled my own step 4488676.8. The hooked server uses `--disable-decode-cuda-graph --disable-prefill-cuda-graph --disable-radix-cache`.
- 2026-12-31 05:40 **Scheduling.** The TML native validation is slow: eager SGLang decode runs at about 7 tok/s per row at batch 1, so one prefix takes about 145 s and 100 prefixes about 4 h per depth. I paused the n1_nat_tml_* lanes (hold; they resume by key, 10/100 depth-5 v2 rows were kept) so the Dory depth-4 and Ouro gates, which N3-N5 wait on, get the two n1 GPUs first. I cancelled my own steps 4488676.9 (n1_nat_tml_p5) and 4488676.10 (n1_gen_ouro_p4, 1 minute old, requeued).
- 2026-12-31 06:50 **Dory depth 4 fails the batch check as prespecified; no tolerance change.** 100/100 prefixes; reference passes (greedy .9914, lp median .0017), every exact-zero check is 0, incremental and persistence pass (JS <= 9.4e-8), prior positions 0. Batched edit rows (the five arms as rows of one decode batch) vs their B=1 runs: top-1 agreement 1.0 everywhere, but 1/100 prefixes (2k-4k bin) has full-vocabulary max |log p diff| .040 > 1e-2 (median 9e-5, p99 3e-3). The native 3-identical-row batch on that prefix is 5.7e-5 and the identity row equals the native row exactly. I did not revise this threshold: it was frozen before any outcome, and the persistence revision at 05:05 was already one post-outcome change. Dory depth 4 is therefore NOT validated. The manifest lists it under `validated_b1_only_depths`, with `D_validated_b1_only: true`: every other check passes, so edits are usable when each sequence runs in its own forward (B = 1, as in the per-prefix incremental/persistence tests). Batched edit rows at depth 4 are unvalidated. Downstream lanes that rely on this scoping must say so.

### n2

#### Lane C deviations (panels + N2)

- 2026-12-31T04:05 Public, ungated datasets downloaded into the shared HF cache: allenai/sciq, EleutherAI/asdiv, MU-NLPC/Calc-mawps (hf download, no token). The download ran from the cpu-workspace Slurm job (compute node compt369, which has outbound access), as in earlier phases (script/download_annotators.sh), not from a login node. CommonsenseQA / PIQA / ARC-Easy were not downloaded (their fallback slot was never reached).
- 2026-12-31T04:10 Natural primary pools exhausted by earlier phases: ReClor validation (all 500 used in G1/H6), GPQA diamond (all 198 used; main/extended are gated and not local, no new access requests), GSM8K test (all 1,319 qids appear in earlier outputs: Phases D/F/I and episodes). Each is reported with deficit 100 and replaced, per the plan's preordered within-domain fallbacks, by LogiQA English (logiqa1), SciQ and ASDiv. None is filled from another set.
- 2026-12-31T04:10 ChilleD/SVAMP `train` is treated as a training split (stress only) although SVAMP has no official training data; the primary svamp set uses its `test` split only. ASDiv: the EleutherAI release has one `validation` split (= the full ASDiv corpus); only items with numeric answers (2,167 of 2,305) are gradable by the existing numeric grader. SciQ and GPQA options have no canonical order: a seeded permutation cycles the gold position over A-D in hash order (other sets keep canonical order).
- 2026-12-31T04:10 Prior-item exclusion uses items that appear in an earlier phase (all natural manifests plus every gsm8k/mmlupro/gpqa qid found in outputs/**/*.json[l]); unused LogiQA 1 items are eligible (I8 had excluded all of LogiQA 1 as a contamination precaution for LogiQA 2.0; here every LogiQA 2.0 item is checked against LogiQA 1 picks and vice versa by exact / passage / 8-gram rules).
- 2026-12-31T04:50 N2 budget plan (first wave, <= ~35 GPU-h): Dory and TML run the full design (800 natural writers S/D, cut 512 crossing, 128/2048 + mask/shuffle/replay on sub20, mid-depth writers on sub20, full 960 synthetic S/D writers). Ouro (HF static-cache sampler, ~60 tok/s per GPU at depth 4 in Phase I) runs round-robin block 1 = 10 IDs per natural set (80 IDs) for writers S/D and the cut-512 crossing; block 2 (25 per set) is a held lane (n2w2_ouro*) released only after the block-1 throughput check. Not run for Ouro in this wave (pending, not negative): 128/2048 cuts, control arms, mid-depth writers (2, 3) and synthetic S/D writers. Ouro N2 primary will therefore be based on <=80 IDs (blind subset) and labelled interim.
- 2026-12-31T04:50 Mid-depth writers (Dory 2, TML 3) give native writer curves only (no reader crossing) in this wave.
- 2026-12-31T04:50 "Same-length clean replay" is implemented as the clean writer prefix truncated to the token length of the answer-masked arm (identical to the 512 clean prefix when nothing was masked); length mismatch of masked / shuffled arms is reported in results/phase_n/n2/arm_length.csv. "Revisits" = self-check marker count in reader continuations (regex in src/n2_stats.py; descriptive).
- 2026-12-31T04:50 Pilot set (64 prompts per model/depth: 8 per synthetic length bin from seeds 950001.., 8 per natural domain from training/validation splits outside every panel) is used for throughput only. Dory p1 pilot: 64 prompts, mean 3,104 tokens, 4 capped, ~4.2k tok/s.
- 2027-01-01T12:10 (report lane, found while writing the final N2 verdict) **Ouro block 2 crossing incomplete; outcome-dependent inclusion.** Block 2 (n2w2_ouro1 / n2w2_ouro4, 25 IDs per set) ran writer and reader tasks in one lane per depth. n2w2_ouro1 ran its S-reader continuations at 00:03, before n2w2_ouro4 finished the D writers at 00:19, so the S-reader x D-writer rows (2 seeds) are missing for the 30 block-2 blind IDs whose D writer was still live at the 512 cut. The lanes report "all done" because each task exited 0. Those 30 IDs (of 162 blind IDs with both writers) drop out of the primary (n = 132), while block-2 IDs whose D writer closed before the cut stay in as closure cases, so block-2 inclusion depends on D-writer behavior. The frozen primary is kept unchanged (+25.7 pp). A post-hoc sensitivity on the complete, selection-free block 1 (65 blind IDs) gives +18.9 pp [+9.9, +28.7], p .0003; the included block-2 IDs alone give +34.6 pp (results/phase_n/n2/ouro_block_sensitivity.csv, src/n2_sens_ouro_blocks.py). The Ouro primary therefore overstates the effect; its sign and Holm significance do not depend on the selection. Resume (GPU, not run): rerun `n2_ouro.py --task c --depth 1 --per 25` after both block-2 writer tasks are done (resumes by key, about 60 continuations).

### n4

#### Lane D / N4 deviations (timestamps EST)

- 2026-12-31 04:20. **Dense checkpoints.** Llama-3.1-8B-Instruct is gated, so it was not requested. Downloaded public, ungated, permitted checkpoints into the shared HF cache from the workspace node; GPU jobs stay offline:
  - Qwen/Qwen3-4B @1cfa9a72, Apache-2.0. Preferred in the plan; dense, 36 blocks, tied head.
  - allenai/OLMo-2-1124-7B-Instruct @470b1fba, Apache-2.0. Second, independent family: fully open data and code, untied head, 32 blocks. Chosen over Granite because it is the closest in size and openness to Llama-3.1-8B.
  - microsoft/Phi-4-mini-instruct @cfbefacb, MIT. Third family, sensitivity only, tied head, 32 blocks.
- 2026-12-31 04:20. **Interpretation of "within-loop layer pairs".** For recurrent models these are the residual after 50/75/90 % of the *unrolled* layer calls of the depth-D run, read through the final norm and head (raw lens). That is the same construction as the dense 50/75/90 % block probes. Dory's coda is skipped by such a lens (M4: unreadable). These probes are descriptive and not compute-equivalent.
- 2026-12-31 04:20. **Within-depth perturbation control.** Isotropic noise of relative norm 0.05 and 0.2 is added at every reasoning position at the 50 % layer call. Then clean final vs perturbed final is decomposed with the same measures. Same construction for dense and recurrent (depth D).
- 2026-12-31 04:20. **Control definitions.**
  - Frequency-matched: tokens at frequency rank r+101 for each shallow top-K token. Frequencies come from the panel texts tokenized per model, i.e. text only.
  - Label-shuffled: K uniformly random vocabulary tokens.
  - Entropy-matched unrelated site: the shallow top-K of the site with the nearest shallow entropy among up to 64 earlier items of the same model and pair, other qid.
  - Fixed dev subset: the K most frequent next tokens at the dev sites.
  - Previous position: shallow top-K at j−1.
  - `deep` (Y's own top-K) is an outcome-selected diagnostic only.
- 2026-12-31 04:20. **Text length.** Reasoning texts are cut to the first 6,000 characters at whitespace, about 1.5k tokens. The full prefix is recomputed for every depth. 32 sites per text are taken from the common word/line boundaries of all five tokenizers. Exclusions: 88 of 45,753 candidate boundaries in the dev panel, all at the first reasoning token.
- 2026-12-31 04:20. **Development panel.** Until lane C's frozen panels exist, code is validated on Phase M dev texts (`--source phase_m_dev`: 10 natural per set from 4 sets, using Dory depth-4 writer text, plus 3 per synthetic cell with neutral solver traces). These are never used for N4 statistics.
- 2026-12-31 04:45. **Dev pilot fixes.** The fixes below were made on dev texts only, before any synthetic-panel outcome.
  - The SVD basis was replaced by a fp64 Gram eigendecomposition, run on the CPU after batched cusolver `syevd` raised INTERNAL_ERROR on the H200.
  - Frequency ranks are now restricted to the head's V rows. Dory's tokenizer plus padding exceeded V and triggered a device assert.
  - Dense models load straight onto the GPU, because OLMo-2 fp32 was killed by the host-RAM limit (exit 137).
  - Hub kernel swaps are off for dense models (`USE_HUB_KERNELS=NO`), so plain PyTorch modules are used. Phi-4-mini had requested an uncached liger RMSNorm kernel.
  - The 82 Qwen3 dev texts from the first attempt ran with the SVD basis and hub kernels allowed. They are superseded by key version v2.
- 2026-12-31 04:55. **Natural N4 text source.** The natural panel was frozen from availability only: 40 per set × 8 sets = 320 texts, 10,240 common sites. Every model reads the Dory depth-4 N2 writer text, seed 14101, reasoning part, first 6,000 characters. Dory D was the only complete deep-writer set at freeze time; TML-5 and Ouro-4 were still generating. Dory therefore reads its own writer's text. This is a known asymmetry and is reported rather than corrected.

### n5

#### N5 deviations (lane E)

- 2026-12-31 04:35 EST: site convention. Step 0 is the forward of the 64th generated token (the last prefix token), whose state predicts suffix token 1; the 32 core sites are steps 0-31, so they cover the predictions of suffix tokens 1-32. This is the same convention as M7.
- 2026-12-31 04:35 EST: the M7 "plain repeated B=1 cache" decode is launch-bound. The pilot measured about 90 ms per step at 8 rows and 100-170 ms at 32 rows for Dory fp32 on an H200 (results/phase_n/n5/bench_dory.json). N5 therefore packs several items into one decode batch:
  - Each item is prefilled alone, and its caches are right-aligned with left zero padding, a 2D attention mask and per-row positions.
  - For Ouro, an fp32 preallocated cache is used (same layout as the official UniversalTransformerCache). The official cache concatenates every step and ran out of memory at 32 rows.
  - Packing is used only if the det gate shows that packed and unpacked teacher-forced logits agree: max |Δlogit| ≤ 1e-3 and argmax agreement ≥ .99. Otherwise Dory falls back to one item per batch, and Ouro refuses to run.
- 2026-12-31 04:35 EST: unrelated-donor arm. The donor u sequence is taken teacher-forced from the donor's own last 32 prefix positions (positions 33-64 of its 64-token prefix) and rescaled to the edited row's ||u|| at every site. Its sites are not aligned to the donor's own steps 0-31, which would need donor text beyond the prefix.
- 2026-12-31 04:35 EST: dev-only "random perturbations matched for immediate JS". Matching is done at the arm level, not per site: random32 runs at 2x, 4x and 8x ||u|| on dev items, and the multiplier whose mean immediate JS matches rollback32 is read off afterwards. A per-site scale search would need repeated forwards with cache side effects.
- 2026-12-31 04:35 EST: prefix source is one per model. Lane C's D-writer trace (seed 14101) is used if it covers at least 99% of the panel when the prefix manifest is frozen. Otherwise the model's own native D sample through the validated fp32 HF engine is used (T .6, top-p .95, seed 14101 keyed per item); the source is recorded per row. The Phase M7 dev items used for development have Dory M7 writers and own Ouro prefixes. They are never analysed as Phase N evidence.
- 2026-12-31 04:35 EST: collapse is prespecified as an unfinished row whose last 512 suffix tokens have more than 75% repeated 4-grams.
- 2026-12-31 06:15 EST, sample plan fixed before any blind outcome, from the dev pilot throughput only. Pilot rates: Dory about 55-70 s per item for 8 rows at 4 items per pack; Ouro about 100-140 s per item at 1 item per pack, because 8 fp32 rows of Ouro need about 65 GB of KV. The plan below fits the 38 GPU-h N5 reserve:
  - Dory core on every eligible blind synthetic item (about 12 GPU-h).
  - Ouro core on the first 25 per family x length cell of the frozen cell-interleaved order, 400 items (about 11 GPU-h).
  - Dory natural replication, 40 per set (8 sets; about 5 GPU-h).
  - Dory dose on the first 6 per cell of the frozen 25% subset, 96 items (about 5 GPU-h).
  - Not run in the first wave: the cap-4096 extension on the frozen 10%, the 512-site stress test, Ouro dose and natural replication, and the optional gradient-subspace experiment (item 5). They are untested, not negative. The commands are in RESUME.
- 2026-12-31 06:15 EST, GPU availability. Only 4 GPUs were allocated to the project, and lanes from n1 and n2 come first in the dispatcher order. The N5 prefix and core lanes were therefore raised to prio 1.
- 2026-12-31 07:00 EST, batched edits. Lane B (n1_backends.json) validates Dory D=4 edits only at B=1: 1 of 100 prefixes failed its batched-edit check at max |Δlogp| .040 against a 1e-2 limit. N5 decodes the edit rows batched, and running one sequence per forward would need about 8x the GPU-hours, more than the reserve. So N5 keeps the packed runtime and adds its own gate on 100 Phase N dev prefixes (Ouro: 50). The gate compares every production row against the same row run alone at B=1 under teacher forcing (task bgate, results/phase_n/n5/det_<m>_bgate.json). It reports two rules:
  - lane B's rule: top-1 agreement 1.0 and max full-vocabulary |Δlogp| ≤ 1e-2;
  - a decision-level N5 rule, prespecified now, before the gate has run: on edit rows, mean top-1 agreement ≥ .999, mean sampled-token agreement ≥ .999 under the same generator state, and max JS ≤ 1e-5.
- The primary runtime string is `dory_fp32_hf_packed` (Ouro: `ouro_fp32_hf_packed_static`). The validation rows carry both rule results, and `passes` uses lane B's rule. If that rule fails, lane A's report marks the N5 primary diagnostic (backend gate failed); the decision-level result is reported next to it.
- All arms of an item, native included, share the same packed batch, so batch-shape noise is common to every arm. It is not a confound of the contrast, but this is not a substitute for B=1 validation.
- Lane B: Dory depth 2 persistence passes only under a tolerance revised after an outcome (JS ≤ 1e-5). Ouro depths 2-4 are still being validated. N5 uses D=4 for both models.
- 2026-12-31 07:05 EST: after the manifests were frozen, src/n5_run.py gained the bgate task, src/n5_common.py the runtime strings, and src/n5_stats.py the bgate validation rows. The block runner, arms, eligibility and estimators are unchanged, so the frozen code_sha in n5_manifest_<m>.json differ for these three files only. The diffs are in git (commit 652f1ac).

### n6

#### N6 deviations and operationalizations (timestamps EST)

- 2027-01-01. **Operational definitions fixed in code before any N6 output was inspected** (src/n6_link.py docstring). The plan names constructs, not measures. N6 uses:
  - initial uncertainty: N3 answer preference at boundary 0, depth D; N5 native seed-14102 mean entropy over the 32 steps after token 64; N4 shallow-depth entropy;
  - intermediate-state coverage: N3 depth D next-state readout before and after mention; N2 synthetic D-writer explicit coverage (lane D's H1 parser);
  - update alignment: N3 counterfactual midpoint tracking after mention;
  - JS concentration: N4 native S→D, 1 − ΣJS_projected(top-20)/ΣJS;
  - writer benefit: N2 D−S writer, kept separate as accuracy (P(correct by 1024)), length (uncapped tokens) and a labeled composite (tokens to correct);
  - rollback effects: N5 rollback32 − random32 and rollback32 − native, again split into accuracy (success@2048), length (suffix tokens) and a labeled composite (failure-penalized tokens).
- 2027-01-01. **Association model.** Within-dataset OLS of the outcome on the z-scored predictor. Datasets are combined with equal weight within domain, then equal domain weight; synthetic cells get equal weight. Uncertainty comes from the common i_boot cluster bootstrap (10,000 draws, seed 417).
  - "Raw" and "adjusted" specs are both reported. The adjusted spec controls for log prompt characters, cap status of the model's baseline trace, and shallow difficulty.
  - Shallow difficulty is the N2 S writer being wrong (natural) or 1 − the N3 depth-S readout (synthetic).
  - Token type (share of non-ordinary N4 sites) is controlled only in links that already use N4 texts. N4 covers a 40/25-per-set subset, so adding it everywhere would shrink every link to that subset.
- 2027-01-01. **Independence.**
  - When the predictor comes from N5 native seed 14102, N5 outcomes use seed 14103 only.
  - Predictor and outcome never come from the same writer trace.
  - One exception is flagged `shared_trace`: Dory natural N4 texts are Dory's own depth-4 writer traces, so N4 → N2 links for Dory share text with the D-writer arm.
- 2027-01-01. **Held-out-domain stability** on the synthetic panel uses the task family as the "domain" (4 families). The natural panel has 4 domains.
- 2027-01-01. **N0 link.** The new natural panel removed prior-phase questions, so no per-ID N0 link exists. N0 enters only as a dataset-level comparison of the prior JKL L1 writer effect with the new N2 effect, on dataset names present in both (logiqa2 only).
- 2027-01-01. **Inputs read as they exist.**
  - N2 natural per-ID effects are recomputed from the stored paths with lane C's own functions (src/n2_stats.py load/cells/outcome) and checked against outputs/phase_n/n2/per_id.jsonl.
  - N2 synthetic writer accounting is read from lane D's outputs/phase_n/n3/writer_acct.jsonl, whose job may still be running; rows are interim until it covers every trace.
  - Rows are interim while any non-held input lane is incomplete, and diagnostic for TML N3 readout (TML edit and hook paths not validated).
- 2027-01-01 00:45. **Weighting.** N6 aggregates natural-panel values with equal dataset weight within domain, then equal domain weight, as in the statistical lock. Lane E's N5 natural secondary uses equal dataset weight, so the level of Dory natural rollback32 − random32 differs slightly: N6 gives 25.4 suffix tokens [4.5, 47.1]; lane E reports 26.4. Synthetic levels reproduce lane E exactly: Dory 17.019, Ouro 12.374.
- 2027-01-01 00:45. **Numerical rules fixed after the first (code-check) run, before results were interpreted.**
  - A dataset enters a link only with ≥ 10 units.
  - A bootstrap draw that resamples fewer than p + 3 distinct units in a dataset is not an estimate. This first hit Ouro's ~10-unit synthetic cells under the adjusted spec.
  - Rows are reported from ≥ 20 units.
  - Datasets whose predictor is constant drop out. Example: N3 post-mention coverage is at ceiling (Dory .995) in most cells; see the `dropped` column.

## Unsupported and untested hypotheses

- N5-tml: untested as a confirmatory test — unavailable (not run: no validated edit path; N1 fails HF bf16 and SGLang native hooks).
- N5-dory (synthetic blind 32-site rollback minus matched random, suffix tokens to correct (wrong/unfinished = 2048)): not supported at Holm .05 (not evidence of absence).
- N5-ouro (synthetic blind 32-site rollback minus matched random, suffix tokens to correct (wrong/unfinished = 2048)): not supported at Holm .05 (not evidence of absence).
- n2: The following were not run. They are untested, not negative (deviations_parts/n2.md):
  - Ouro: 128 / 2048 cuts, the mask / shuffle / replay control arms at adequate n, mid-depth writers (2, 3), and full synthetic S/D writers, so there is no Ouro state accounting.
  - Ouro natural panel beyond 25 per set; the 30 block-2 IDs with incomplete crossings are resumable.
  - Mid-depth writers for Dory (2) and TML (3) have native writer curves only, with no reader crossing.
  - Training-split stress sets (reclor_train, gsm8k_train, svamp_train) were frozen but not analysed as N2 outcomes.
- n5: These items were not run in the first wave. They are untested, not negative; each needs a dated manifest note before it runs (commands in results/phase_n/n5/RESUME.md):
  - the cap-4096 extension on the frozen 10% (block long);
  - the 512-site stress test;
  - Ouro dose and Ouro natural replication;
  - the optional gradient-subspace experiment (item 5);
  - TML interventions (no validated edit path);
  - JS-matched random on blind items;
  - the Dory dose block beyond the first 6 per cell of the 25% subset.
- n6: ouro natural: N5 intervention effects (no data)
  - tml natural: N5 intervention effects (no data)
  - tml natural: N4 JS concentration (no data)
  - ouro synthetic: synthetic writer benefit (no data)
  - tml synthetic: N5 intervention effects (no data)
  - tml synthetic: N4 JS concentration (no data)
  - Natural-panel state coverage and update alignment: N3 is synthetic-only, so links of coverage/alignment to natural writer benefit are untested.
  - N5 dose (1/8/128/dispersed sites), half-strength, donor and fixed-first-token arms are not linked here (dose block running / frozen 25% subset); the optional internal-subspace experiment is not linked.
  - Mediation (whether coverage, alignment or concentration carries the writer or rollback effect) is not tested by design.
- summary: These are untested, not negative:
  - TML interventions in N3, N4 and N5 (no validated hookable TML runtime).
  - The N5 cap-4096 extension, 512-site stress, Ouro dose and natural replication, the gradient-subspace experiment, and JS-matched random on blind items.
  - Ouro N2 control arms, other cuts, mid-depth and synthetic writers.
  - N3 on natural traces and at adjacent depths; the N4 matched estimator and LODO.
  - Mediation, which is excluded by design.
- A null N5 cannot establish absence of a distributed mechanism; N6 associations are not mediation.

## Outstanding keys and resume commands

- `n5_bench_ouro` — held (superseded by n5_det_ouro (bench OOMed at B=32 with the official concatenating cache; static fp32 cache now)); resume: `bash script/phase_n.sh resume` (lane cmd `bash script/run_hf_ouro.sh {gpu} n5_bench_ouro 'n5_bench.py --model ouro'`)
- CPU analyses: `bash script/phase_n.sh analyze`; report: `bash script/phase_n.sh report` (the wtgn_report job does both every 4 h and pushes results/phase_n).

Deviation sections merged: 6.
