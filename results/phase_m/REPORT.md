# Phase M | Which recurrent updates change the cost of solving a problem?

Generated 2026-12-31 14:30 EST by src/m_report.py from whatever has finished ([STATUS](STATUS.md), [deviations](deviations.md), [validation](validation.csv), [coverage](coverage.csv), [costs](costs.csv), [primary](primary.csv)). Plan: docs/phase-m-representation-dynamics.md. Historical (J-L / I) items are exploratory; only the fresh M7 synthetic blind block is confirmatory.

Lanes: 35 completed, 1 held.

## Primary contrasts (M7, fresh synthetic blind; Holm over four)

| test | n | estimate | 95% CI | p | Holm p | status |
|---|---|---|---|---|---|---|
| M7-tml-rollback_minus_native | 614 | 6.01 | [-2.4, 14.5] | 0.1613 | 1.0 | diagnostic (backend gate failed) |
| M7-tml-rollback_minus_random | 614 | -1.44 | [-8.7, 5.7] | 0.6978 | 1.0 | diagnostic (backend gate failed) |
| M7-dory-rollback_minus_native | 596 | -2.68 | [-16.3, 11.5] | 0.7068 | 1.0 | available |
| M7-dory-rollback_minus_random | 596 | -2.32 | [-17.3, 12.6] | 0.7511 | 1.0 | available |

Positive = more tokens to a correct finish under rollback (wrong or unfinished counted as 2,048). Unavailable / interim / gate-failed tests enter Holm as p = 1. Non-significance is not equivalence.

## Measured facts

### M0 — measurement

Within-trace Spearman between JS(S,D) and state motion, question means (equal writer weight, datasets equal, passage-cluster bootstrap 95% CI). Legacy = the J3 statistic (argsort ranks, last-pass motion: a cross-interval pairing). Tie-aware = average ranks. Matched = motion spans the same S -> D interval as JS. TML rows use the HF runtime that failed J0 (diagnostic); Ouro is exploratory.

| model | statistic | motion | all positions | no low-entropy | JS ≥ 1e-7 |
|---|---|---|---|---|---|
| tml | legacy (reported -0.33382) | last pass | -0.334 [-0.337, -0.331] | | |
| tml | tie-aware | lastpass_cosdist | -0.334 [-0.337, -0.331] | -0.065 [-0.069, -0.061] | -0.390 [-0.394, -0.387] |
| tml | tie-aware | final_cosdist_SD | 0.275 [0.271, 0.279] | 0.427 [0.423, 0.430] | 0.213 [0.208, 0.217] |
| tml | tie-aware | loopend_cosdist_1D | -0.243 [-0.247, -0.239] | 0.079 [0.075, 0.084] | -0.282 [-0.286, -0.278] |
| tml | tie-aware | net_rel | -0.250 [-0.254, -0.246] | 0.072 [0.068, 0.076] | -0.288 [-0.292, -0.284] |
| tml | tie-aware | path_rel | -0.396 [-0.399, -0.393] | -0.095 [-0.099, -0.091] | -0.442 [-0.445, -0.439] |
| dory | legacy (reported -0.15454) | last pass | -0.155 [-0.158, -0.151] | | |
| dory | tie-aware | lastpass_cosdist | -0.155 [-0.158, -0.151] | 0.326 [0.323, 0.329] | -0.136 [-0.139, -0.132] |
| dory | tie-aware | final_cosdist_SD | 0.070 [0.066, 0.073] | 0.452 [0.449, 0.454] | 0.033 [0.029, 0.036] |
| dory | tie-aware | loopend_cosdist_1D | -0.163 [-0.166, -0.160] | 0.356 [0.353, 0.359] | -0.153 [-0.157, -0.150] |
| dory | tie-aware | net_rel | -0.147 [-0.150, -0.144] | 0.343 [0.340, 0.346] | -0.144 [-0.147, -0.141] |
| dory | tie-aware | path_rel | -0.153 [-0.157, -0.150] | 0.336 [0.333, 0.338] | -0.152 [-0.156, -0.149] |
| ouro | legacy (reported -0.20814) | last pass | -0.208 [-0.217, -0.199] | | |
| ouro | tie-aware | lastpass_cosdist | -0.208 [-0.217, -0.199] | -0.130 [-0.136, -0.124] | -0.208 [-0.218, -0.199] |
| ouro | tie-aware | final_cosdist_SD | 0.283 [0.276, 0.290] | 0.325 [0.319, 0.331] | 0.283 [0.276, 0.290] |
| ouro | tie-aware | loopend_cosdist_1D | 0.283 [0.276, 0.290] | 0.325 [0.319, 0.331] | 0.283 [0.276, 0.290] |
| ouro | tie-aware | net_rel | 0.460 [0.452, 0.468] | 0.559 [0.553, 0.565] | 0.460 [0.452, 0.467] |
| ouro | tie-aware | path_rel | 0.365 [0.357, 0.373] | 0.523 [0.517, 0.530] | 0.365 [0.356, 0.373] |

Ties and low-entropy positions (question means, equal writer):

| model | JS exactly 0 | JS < 1e-7 | low-entropy share (both < 0.01 nats) | largest JS tie block |
|---|---|---|---|---|
| tml | 0.000 | 0.135 | 0.503 | 1.292 |
| dory | 0.005 | 0.179 | 0.424 | 15.194 |
| ouro | 0.000 | 0.000 | 0.423 | 1.207 |

Endpoint loop-end cosine recovered from RMS norms and net displacement (law of cosines); on adjacent pairs, where the cosine was stored, the recovery error is < 1e-5 (rounded to 0) (question-mean of per-trace max).

Top-q overlap of JS and motion (fractional tie weights) minus a within-stratum (entropy tertile × position third) permutation control, equal writer:

| model | motion | q | observed | chance | permutation control | observed − control [95% CI] |
|---|---|---|---|---|---|---|
| dory | final_cosdist_SD | 0.01 | 0.03355 | 0.01 | 0.00196 | 0.032 [0.030, 0.033] |
| dory | lastpass_cosdist | 0.01 | 0.00252 | 0.01 | 0.00041 | 0.002 [0.002, 0.003] |
| dory | loopend_cosdist_1D | 0.01 | 0.00455 | 0.01 | 0.00048 | 0.004 [0.003, 0.005] |
| dory | final_cosdist_SD | 0.05 | 0.08447 | 0.05 | 0.01554 | 0.069 [0.067, 0.070] |
| dory | lastpass_cosdist | 0.05 | 0.00887 | 0.05 | 0.00232 | 0.007 [0.006, 0.007] |
| dory | loopend_cosdist_1D | 0.05 | 0.02261 | 0.05 | 0.00411 | 0.018 [0.018, 0.019] |
| dory | final_cosdist_SD | 0.1 | 0.14687 | 0.1 | 0.049 | 0.098 [0.096, 0.099] |
| dory | lastpass_cosdist | 0.1 | 0.03681 | 0.1 | 0.01521 | 0.022 [0.021, 0.022] |
| dory | loopend_cosdist_1D | 0.1 | 0.06764 | 0.1 | 0.02026 | 0.047 [0.046, 0.049] |
| ouro | final_cosdist_SD | 0.01 | 0.07443 | 0.01 | 0.01296 | 0.061 [0.057, 0.066] |
| ouro | lastpass_cosdist | 0.01 | 0.01672 | 0.01 | 0.0046 | 0.012 [0.011, 0.013] |
| ouro | loopend_cosdist_1D | 0.01 | 0.07443 | 0.01 | 0.01266 | 0.062 [0.057, 0.066] |
| ouro | final_cosdist_SD | 0.05 | 0.19136 | 0.05 | 0.06823 | 0.123 [0.119, 0.128] |
| ouro | lastpass_cosdist | 0.05 | 0.04066 | 0.05 | 0.02136 | 0.019 [0.018, 0.021] |
| ouro | loopend_cosdist_1D | 0.05 | 0.19136 | 0.05 | 0.06858 | 0.123 [0.119, 0.127] |
| ouro | final_cosdist_SD | 0.1 | 0.26408 | 0.1 | 0.13772 | 0.126 [0.122, 0.131] |
| ouro | lastpass_cosdist | 0.1 | 0.06416 | 0.1 | 0.04804 | 0.016 [0.014, 0.018] |
| ouro | loopend_cosdist_1D | 0.1 | 0.26408 | 0.1 | 0.13781 | 0.126 [0.122, 0.131] |
| tml | final_cosdist_SD | 0.01 | 0.14606 | 0.01 | 0.01238 | 0.134 [0.127, 0.140] |
| tml | lastpass_cosdist | 0.01 | 0.00034 | 0.01 | 0.00046 | -0.000 [-0.000, 0.000] |
| tml | loopend_cosdist_1D | 0.01 | 0.00307 | 0.01 | 0.00079 | 0.002 [0.002, 0.003] |
| tml | final_cosdist_SD | 0.05 | 0.21676 | 0.05 | 0.0572 | 0.160 [0.156, 0.163] |
| tml | lastpass_cosdist | 0.05 | 0.00167 | 0.05 | 0.00259 | -0.001 [-0.001, -0.001] |
| tml | loopend_cosdist_1D | 0.05 | 0.01468 | 0.05 | 0.00546 | 0.009 [0.008, 0.010] |
| tml | final_cosdist_SD | 0.1 | 0.27081 | 0.1 | 0.11779 | 0.153 [0.150, 0.156] |
| tml | lastpass_cosdist | 0.1 | 0.00795 | 0.1 | 0.01019 | -0.002 [-0.003, -0.002] |
| tml | loopend_cosdist_1D | 0.1 | 0.04111 | 0.1 | 0.02071 | 0.020 [0.019, 0.022] |

Tables: [legacy_repro](m0/legacy_repro.csv), [spearman](m0/spearman.csv), [cross_interval](m0/cross_interval.csv), [strata](m0/strata.csv), [overlap](m0/overlap.csv), [ties](m0/ties.csv), [recovery](m0/recovery.csv); figure [m0_spearman.png](m0/m0_spearman.png); J4/J5 re-aggregation [m0/j45_v2](m0/j45_v2/).

### M1 — layer × pass map

- **Coverage.** Dory captured 1,395 of 1,522 traces; 126 were omitted as > 12,288 tokens; 0 failed. Ouro captured 1,208 of 1,400 traces; 191 were omitted; 0 failed. Full vectors were kept for 223 / 202 traces.
- **Motion is concentrated in the second pass and decays geometrically.**
  - Dory loop layers L8–L27, mean adjacent-pass cosine distance (natural): pass 2 .0234, pass 3 .0033, pass 4 .0013. Relative L2: .180, .052, .025.
  - Ouro (all 48 layers): .282, .096, .038. Relative L2: 1.40, .44, .25.
  - Synthetic traces: Dory .026 / .0046 / .0020; Ouro .313 / .115 / .054.
  - The endpoint distance to pass 1 therefore saturates: Dory .023 → .027 from pass 2 to pass 4; Ouro .28 → .37.
- **Where in the stack.**
  - Dory: the first loop layer (L8) moves most (cosine distance .074 at pass 2). The loop exit (L27) barely moves (.0005).
  - Ouro: L0 moves most (.87), because its input is the previous pass's L47 output.
- **Later passes repeat the same branch outputs.** Cosine of a layer's branch update to the same layer's update one pass earlier:
  - Dory attention .963 / .997 / .999 (passes 2 / 3 / 4); Dory MLP .970 / .996 / .998.
  - Ouro attention .72 / .92 / .97; Ouro MLP .62 / .86 / .94.
- **By next-token class (weak parser, exploratory).** Digits and operators move most: Dory pass-2 cosine distance .041 natural vs .022 for ordinary tokens. Endings move least (.006). Ouro shows the same ordering.
- **Native readouts at the final state (natural).**
  - Dory, depth pairs 1→2 / 2→4: JS .0127 / .0026; top-1 flip .086 / .037; emitted-token Δlog p +.015 / −.004. Entropy .69 → .65 → .66 nats.
  - Ouro, depth pairs 1→2 / 2→3 / 3→4: JS .070 / .0082 / .0015; flip .142 / .054 / .022; Δlog p +.32 / +.03 / +.003. Entropy 1.40 → .56 → .53 → .52.
  - Stop mass does not change with depth: about 6e-4 for Dory and 1.6e-3 for Ouro.

Tables and figures: [coverage_lane_c.csv](m1/coverage_lane_c.csv) (3 rows), [layer_pass_map_dory.csv](m1/layer_pass_map_dory.csv) (14952 rows), [layer_pass_map_ouro.csv](m1/layer_pass_map_ouro.csv) (31584 rows), [native_readouts_dory.csv](m1/native_readouts_dory.csv) (30 rows), [native_readouts_ouro.csv](m1/native_readouts_ouro.csv) (40 rows), [heatmap_cosd_adj_dory.png](m1/heatmap_cosd_adj_dory.png), [heatmap_cosd_adj_ouro.png](m1/heatmap_cosd_adj_ouro.png), [heatmap_rel_attn_upd_dory.png](m1/heatmap_rel_attn_upd_dory.png), [heatmap_rel_attn_upd_ouro.png](m1/heatmap_rel_attn_upd_ouro.png), [heatmap_rel_layer_upd_dory.png](m1/heatmap_rel_layer_upd_dory.png), [heatmap_rel_layer_upd_ouro.png](m1/heatmap_rel_layer_upd_ouro.png), [heatmap_rel_mlp_upd_dory.png](m1/heatmap_rel_mlp_upd_dory.png), [heatmap_rel_mlp_upd_ouro.png](m1/heatmap_rel_mlp_upd_ouro.png).

### M2 — direction and trajectory

- **Successive updates continue; they do not reverse.**
  - The pass-to-pass update cosine cos(u_r, u_r+1) is Dory +.199 [.195, .203] natural and +.189 synthetic.
  - The independent-site control (same layer and pass, another site) is +.012 / +.016. Adjacent minus control: +.187 [.183, .191] natural, +.173 synthetic.
  - The non-adjacent cosine cos(u_r, u_r+2) is −.035 [−.038, −.033]. So the shared-endpoint artefact does not create negative angles here.
  - Reversal rate (share of successive pairs with cosine < 0): .25.
  - Each update is about .35–.37 of the norm of the previous one. Net/path is .78, and the update's projection on the net direction is .47.
  - 0 of 1.72 M update cells were below the noise floor (|u|/|h| < 1e-4).
- **Ouro has the same sign but weaker margins.**
  - Successive cosine .169 natural (control .103; difference +.066 [.061, .071]), .089 synthetic (control .083; difference +.006 [.003, .009]).
  - Reversal rate .25 natural, .37 synthetic. Norm ratio .63–.65. Net/path .62–.66.
- **Generalization.**
  - Dory: the sign is positive for both writers and every token class (.17–.23).
  - Ouro: positive in every class except digits and operators (+.019 natural, −.039 [−.044, −.033] synthetic).
  - Within problem, D-writer minus S-writer text: Dory +.019 [.013, .025] natural, +.002 [−.003, .006] synthetic. Ouro +.139 natural, +.081 synthetic.

Tables and figures: [direction_dory.csv](m2/direction_dory.csv) (84 rows), [direction_ouro.csv](m2/direction_ouro.csv) (84 rows).

### M3 — output-space decomposition

- **The head identity is exact.** Δgap = (e_a − e_b)·Δz; relative reconstruction error 4e-5 for Dory and 0 for Ouro.
- **Most of the S→D displacement lies outside the shallow top-K output subspace, but the part inside carries the output change.**
  - Energy share of Δz in the centred top-K row space (rank 4 / 19 / 99) for Dory natural, K = 5 / 20 / 100:
    - observed .011 / .050 / .136;
    - equal-rank random subspace .0016 / .0074 / .039;
    - frequency-matched subspace .0033 / .0127 / .049;
    - top-20 minus random +.043 [.042, .044].
  - Ouro top-20 energy: .023 vs random .009.
  - Full-vocabulary logit replay, K = 20, measured as JS to the D distribution:
    - Dory projected-only .00054, complement-only .0164, total JS(S, D) .0168. The 5 % of energy inside the subspace reproduces about 97 % of the output change.
    - Ouro projected-only .0126, complement-only .059, JS(S, D) .078; about 84 %.
  - Synthetic traces show the same pattern.
- **Interpretation limit.** The plan already says orthogonal to the head does not mean irrelevant to future reasoning; M7 is the causal test of that.

Tables and figures: [output_space_dory.csv](m3/output_space_dory.csv) (46 rows), [output_space_ouro.csv](m3/output_space_ouro.csv) (46 rows).

### M4 — readability of intermediate results

- **The raw logit lens is unreadable inside the loop.**
  - Final norm + head applied after core-layer quartiles gives JS to the final D distribution of .62–.69 (ln 2 = .693).
  - Top-1 agreement with D: Dory ≤ .08 at every core quartile and pass (L27, the loop exit, .00), because Dory's coda layers are skipped. Ouro ≤ .18 at L12–L35.
  - The exceptions are Ouro L47 (the loop exit), with agreement .85 / .94 / .98 / 1.00 at passes 1–4, and Ouro L0 at passes ≥ 2 (.70–.72), whose input is the previous exit.
  - The true readout (native depth, whole prefix recomputed) gives emitted-token log p of −.45 (depth 1) and −.44 (depth 4) for Dory natural, and −.76 → −.40 for Ouro.
- **Natural MC answer readout at 0 / 128 / 512 / 1024 reasoning tokens** (native close + answer cue, true readout per native depth). Censored cuts per question: Dory .04, Ouro .40.
  - Dory accuracy at depth 4: .47 / .47 / .53 / .57. Depth 1: .43 / .44 / .47 / .55.
  - Ouro accuracy at depth 4: .54 / .56 / .58 / .53. Depth 1: .35 / .35 / .41 / .39.
  - With traces whose answer is visible in the text excluded (n falls to 138–259 for Dory), Dory depth 4 is .48 at 128 tokens, .48 at 512 and .46 at 1024. That is no gain over cut 0 (.47); Ouro behaves the same (.56 / .52 / .50). The rise in the all-trace accuracy is therefore not seen without literal answer mentions. These are different trace subsets, so this is not a paired estimate.
- **Stable readout comes early.**
  - Correct and stable from some cut through the last observed cut (only cuts up to 1024 are probed): Dory .58 (depth 4) / .56 (depth 1); Ouro .58 / .43.
  - First stable-correct cut: Dory depth 4 255 [213, 298] tokens, depth 1 306. Ouro depths 2–4: 190–210.
  - Tokens remaining after that cut: about 5,600 (Dory) and 5,450–5,550 (Ouro).
  - Wrong and stable: .20–.24.
- **Not implemented.** Solver-state readability on synthetic tasks (next / previous / foil state at update cuts) was not implemented.

Tables and figures: [lens_dory.csv](m4/lens_dory.csv) (124 rows), [lens_ouro.csv](m4/lens_ouro.csv) (124 rows), [lens_tml.csv](m4/lens_tml.csv) (0 rows), [mc_readout_dory.csv](m4/mc_readout_dory.csv) (40 rows), [mc_readout_ouro.csv](m4/mc_readout_ouro.csv) (53 rows).

### M5 — geometry

- **Same physical layer across passes is nearly the same representation.** Linear CKA on dev:
  - Dory pass 1 vs pass 4: .90–.99 by layer (pass 3 vs 4 ≥ .98). Final state, depth 1 vs depth 4: .991.
  - Ouro pass 1 vs 2: .42 (L0) to .94 (L35). Pass 3 vs 4 ≥ .97. Final state, depth 1 vs 4: .863.
  - The shuffled-correspondence control is .003–.10.
- **Effective rank (dev) barely changes with pass.** Dory core layers 177–237 at every pass, loop exit L27 ≈ 31, final state ≈ 284. Ouro rises from pass 1 to pass 2 at L0 (97 → 231) and L47 (88 → 146), then is flat.
- **Skipped.** SVCCA, t-SNE and UMAP were skipped, as allowed.

Tables and figures: [cka_matrix_dory.csv](m5/cka_matrix_dory.csv) (23 rows), [cka_matrix_ouro.csv](m5/cka_matrix_ouro.csv) (24 rows), [geometry_dory.csv](m5/geometry_dory.csv) (23 rows), [geometry_ouro.csv](m5/geometry_ouro.csv) (24 rows), [cka_dory.png](m5/cka_dory.png), [cka_ouro.png](m5/cka_ouro.png), [pca_traj_dory.png](m5/pca_traj_dory.png), [pca_traj_ouro.png](m5/pca_traj_ouro.png).

### M6 — attention, MLP, routing

- **Setup.** One late-pass branch output (the middle core layer at the last pass, fixed in advance) is replaced by its first-pass output at the first step-start event after 64 reasoning tokens, and at a matched ordinary position. n = 200 Dory (113 natural, 87 synthetic) and 198 Ouro (81 natural, 117 synthetic). Identity Δ = 0 exactly.
- **No measurable effect.**
  - Immediate ΔNLL is within ±.006 nats for every arm (attention, MLP, both, norm-matched random), site and model. Next-32 ΔNLL is within ±.0002. Top-1 flips are ≤ .034.
  - The next-token JS between the swapped and native distributions is .00004–.0006 nats. That is the same order as the norm-matched random swap (.00007–.0005).
  - No attention / MLP / both arm differs from the random control in ΔNLL, margin or flips (all CIs include 0). Some JS-next-32 differences from random are BH-significant but smaller than 1e-5 nats, with both signs; in Ouro the real arms are below random.
  - Isolated BH-significant cells, all tiny: Ouro natural event MLP answer margin +.041 [.017, .068] (q = .011); Ouro synthetic ordinary MLP / both next-32 ΔNLL +.0002 (q = .03 / .01).
- **Not applicable.** Routing maps do not apply: Dory and Ouro are dense, and TML is not hooked.
- **Not computed.** Relating branch norms and alignment to JS, verified corrections and future text cost was not computed.

Tables and figures: [branch_swap_dory.csv](m6/branch_swap_dory.csv) (184 rows), [branch_swap_ouro.csv](m6/branch_swap_ouro.csv) (184 rows).

### M7 — causal rollback

- [effects.csv](m7/effects.csv) (3602 rows)
- [primary_rows.csv](m7/primary_rows.csv) (4 rows)
- [selection.csv](m7/selection.csv) (76 rows)
- [m7_contrasts.png](m7/m7_contrasts.png)

## Verdicts per prediction

Measured facts are labelled by model and runtime; TML results come from a runtime that failed validation unless a validation row says otherwise, and are diagnostic.

- **Does the negative JS–motion Spearman survive tie-aware ranks and matched intervals?** tml: legacy last-pass Spearman -0.334 (negative); on the matched interval (final normalized states S vs D) the tie-aware value is 0.275 (positive), and 0.427 without low-entropy positions. [diagnostic runtime] dory: legacy last-pass Spearman -0.155 (negative); on the matched interval (final normalized states S vs D) the tie-aware value is 0.070 (positive), and 0.452 without low-entropy positions. ouro: legacy last-pass Spearman -0.208 (negative); on the matched interval (final normalized states S vs D) the tie-aware value is 0.283 (positive), and 0.325 without low-entropy positions. [exploratory]
- **A_m0**: M0 (stored J1 arrays, within-trace Spearman, question means, equal writer). - **Measured fact (reproduction).** The legacy J3 values are reproduced to within 1e-5: Dory −.155, TML −.334, Ouro −.208. Ties barely matter: the tie-aware value equals the legacy value to 3 decimals, and exact-zero JS is 0–0.5 % of positions. - **Measured fact (matched interval).** On the matched interval (cosine distance of the S and D final normalized states, which are the two states that produce the two distributions), the sign is positive in every model: Dory +.070 [.066, .073], TML +.275 (diagnostic runtime), Ouro +.283 (exploratory). - **Residual-stream measures.** For the loop-end residual endpoint pass 1 → D (recovered exactly), the sign stays negative for Dory (−.163) and TML (−.243). For Ouro it equals the final-state value, +.283, because Ouro's loop-end state is the normalized state. - **Measured fact (confound).** The negative sign is an entropy confound. Within shallow-reader entropy tertiles every motion measure correlates positively with JS: Dory final +.43, loop-end +.35, even the legacy last-pass +.26. TML is +.37 / +.17 / +.07, Ouro +.27 / +.27 / +.07. Dropping low-entropy positions has the same effect; these are positions where both readers are below 0.01 nats, 42–50 % of all positions. Dropping only numerically-zero JS does not. Low-entropy positions show near-zero JS but large state motion. - **Measured fact (overlap).** Top-q overlap with the last-pass motion is below chance (q). Relative to a within-stratum permutation control, overlap is positive for the matched measures, e.g. Dory final-state q = .10: +.098. - **Untested.** None of this establishes that motion causally affects later reasoning; that is M7. Adjacent-depth JS and FP64 recomputation need M1 (outputs/phase_m/manifest/m0_needs_m1.json).
- **m1_m6**: M1–M6 (lane C hooks; Dory fp32 and Ouro fp32 passed the hook gate; TML has no validated hook backend, so TML M1–M6 is missing, not diagnostic). All numbers are question means with 95% passage/base-problem cluster-bootstrap CIs, natural (n = 336 Dory / 289 Ouro) and synthetic (n = 382 / 400). Ouro is exploratory. Historical panel, so all of M1–M6 is exploratory. Coordinates are a pass inside one D forward (Dory D = 4, Ouro D = 4); native depths enter only through readouts.
  - **M1, where do recurrent updates happen?** Measured fact (Dory, Ouro). Pass 2 carries most of the motion, which then decays geometrically (Dory adjacent cosine distance .023 → .003 → .001). It is largest at the loop entry and at digit/operator tokens. Later passes reapply nearly the same branch outputs (Dory cos ≥ .96). The native-readout change follows the same decay (Dory JS 1→2 .013 vs 2→4 .003).
  - **M2, are successive updates corrections (reversals)?** Not supported. Successive updates point the same way (Dory +.20 vs control +.01; non-adjacent −.035) and shrink by about 3× per pass. Reversals occur in 25 % of pairs, the same across writers and token classes. Negative angles are not evidence of correction (plan rule), and positive ones dominate. Ouro agrees with weaker margins; Ouro synthetic digits/operators are the only negative class.
  - **M3, is the movement visible at the output?** Mostly not, but the visible part is the effective part. About 5 % of the displacement energy lies in the shallow top-20 output subspace (Dory ≈ 7× an equal-rank random subspace; Ouro 2 %, ≈ 2.5×). Replaying only that component reproduces about 97 % (Dory) / 84 % (Ouro) of the S→D output change. Complement-only replay leaves the output where S was. Whether the invisible 95 % matters for later reasoning is M7's question.
  - **M4, when do intermediate results become readable?** Raw-lens readability inside the loop is not supported: the core layers are unreadable without the coda or exit (agreement ≤ .08 for Dory). Answers are readable early. A stable correct MC readout appears by about 200–300 reasoning tokens in the 56–58 % of traces where it occurs, and about 5,500 tokens of reasoning follow it. Accuracy gains with more reasoning are not seen once traces with literal answer mentions are excluded. Depth helps Ouro a lot (depth 1 .35 vs depth 4 .54 at cut 0) and Dory a little (.43 vs .47); these are level CIs only, with no paired test. Solver-state readability is untested.
  - **M5, does the geometry reorganize across passes?** Not supported. Same-layer CKA across passes is .90–.99 for Dory and ≥ .97 for Ouro after pass 2. Effective rank is flat after pass 1 (Ouro) or throughout (Dory). Geometry changes once, at pass 2, and is then stable.
  - **M6, which branch carries the late-pass effect?** No branch is detectable. Replacing one late-pass attention or MLP output with its first-pass output changes immediate NLL by < .006 nats and next-32 by < .0002, indistinguishable from a norm-matched random swap. This is consistent with M1: late branch outputs already equal pass-1 outputs up to cos ≥ .96. It does not show that branches are unimportant, only that late-vs-first-pass branch differences at one layer are not. The relation to future text cost is untested.
  - **TML (all of M1–M6).** Untested: there is no validated hook backend (lane B gate failed in every variant).
- **m7**: ## M7 — causal rollback (final, 2026-12-31)
  - **M7, do state updates change the cost of correct reasoning?** Not supported, for Dory, the validated primary model.
    - Undoing the last-pass update at a step start moves the next-token distribution 3.7× more than a random displacement of the same norm.
    - It still leaves failure-penalized cost unchanged (−2.7 tokens, CI ±14, Holm p 1.0).
    - There is no dose response. It does not differ from donor, fixed-next-token or ordinary-site controls, and it does not transfer to natural items.
    - The only reliable downstream effect is a small delay: about 2 pp more traces unfinished at 2,048, most of which finish correctly by 4,096. It is not direction-specific in B.
    - The benefit of the extra depth (D vs S: −91 tokens, +10 pp) is therefore not carried by the late-pass displacement u at the site, read as a single-site causal handle.
  - **TML (M7).** Diagnostic only.
    - The HF backend failed the M0 gate, and bf16 batch noise is as large as the intervention.
    - Point estimates are null and both TML primaries enter Holm as p = 1.
  - **Scope.**
    - One site per item, one layer, pass D only.
    - Earlier passes and positions are unchanged by design.
    - A multi-site or every-step rollback was not tested.

## Diagnostic runs

- tml hf_bf16: failed greedy_agreement_vs_serving 0.979209 (threshold 0.99); greedy_agreement_vs_serving 0.983587 (threshold 0.99). Every result on this backend is diagnostic.
- tml hf_fp32: failed greedy_agreement_vs_serving 0.979522 (threshold 0.99); greedy_agreement_vs_serving 0.983916 (threshold 0.99). Every result on this backend is diagnostic.
- tml hf_fp32_no_hub_kernels: failed greedy_agreement_vs_serving 0.979543 (threshold 0.99); greedy_agreement_vs_serving 0.983791 (threshold 0.99). Every result on this backend is diagnostic.
- tml hf_bf16_nvfp4_fakequant_pilot8: failed greedy_agreement_vs_serving 0.980251 (threshold 0.99); greedy_agreement_vs_serving 0.98507 (threshold 0.99). Every result on this backend is diagnostic.
- tml hf_bf16_J1_panel: failed greedy_agreement_vs_serving 0.978349 (threshold 0.99); greedy_agreement_vs_serving 0.982288 (threshold 0.99). Every result on this backend is diagnostic.
- M7 TML blocks B/C/N/L ran on HF bf16 as diagnostics (lanes released 2026-12-30). bf16 batch-shape noise (max |Δlogit| 1.6–2.2) is as large as the median rollback (1.27). Both TML primaries enter Holm as p = 1; see m7/effects.csv (model = tml).

## Untested hypotheses

- TML M1–M6: there is no validated hook backend.
- M4 solver-state readability on synthetic tasks (next / previous / foil state) was not implemented.
- M6: relating branch norms and alignment to JS, verified corrections and future text cost was not computed; routing maps do not apply (Dory and Ouro are dense).
- M7: multi-site or every-step rollback, other layers, and passes before D were not tested.

## Outstanding work and resume

- `m_tml_dump_fp32` — held (36/40 traces dumped; the longest 4 OOM at an 8k fp32 one-shot forward; cross-check done on 36 (see deviations_parts/tml.md)); resume: `bash script/phase_m.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m_tml_dump_fp32 'm_tml_diag.py --task dump --n 2' 'm_tml_diag.py --task dump --n 40'`)

Deviation sections merged: 4.
