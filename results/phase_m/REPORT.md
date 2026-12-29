# Phase M | Which recurrent updates change the cost of solving a problem?

Generated 2026-12-29 13:46 EST by src/m_report.py from whatever has finished ([STATUS](STATUS.md), [deviations](deviations.md), [validation](validation.csv), [coverage](coverage.csv), [costs](costs.csv), [primary](primary.csv)). Plan: docs/phase-m-representation-dynamics.md. Historical (J-L / I) items are exploratory; only the fresh M7 synthetic blind block is confirmatory.

Lanes: 2 completed, 11 held, 14 queued, 3 running.

## Primary contrasts (M7, fresh synthetic blind; Holm over four)

| test | n | estimate | 95% CI | p | Holm p | status |
|---|---|---|---|---|---|---|
| M7-tml-rollback_minus_native | 0 |  |  |  | 1.0 | unavailable (not yet run) |
| M7-tml-rollback_minus_random | 0 |  |  |  | 1.0 | unavailable (not yet run) |
| M7-dory-rollback_minus_native | 0 |  |  |  | 1.0 | unavailable (not yet run) |
| M7-dory-rollback_minus_random | 0 |  |  |  | 1.0 | unavailable (not yet run) |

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

No M1 aggregates yet.

### M2 — direction and trajectory

No M2 aggregates yet.

### M3 — output-space decomposition

No M3 aggregates yet.

### M4 — readability of intermediate results

No M4 aggregates yet.

### M5 — geometry

No M5 aggregates yet.

### M6 — attention, MLP, routing

No M6 aggregates yet.

### M7 — causal rollback

- [m7/effects.csv](m7/effects.csv) (0 rows)
- [m7/primary_rows.csv](m7/primary_rows.csv) (4 rows)
- [m7/selection.csv](m7/selection.csv) (38 rows)

## Verdicts per prediction

Measured facts are labelled by model and runtime; TML results come from a runtime that failed validation unless a validation row says otherwise, and are diagnostic.

- **Does the negative JS–motion Spearman survive tie-aware ranks and matched intervals?** tml: legacy last-pass Spearman -0.334 (negative); on the matched interval (final normalized states S vs D) the tie-aware value is 0.275 (positive), and 0.427 without low-entropy positions. [diagnostic runtime] dory: legacy last-pass Spearman -0.155 (negative); on the matched interval (final normalized states S vs D) the tie-aware value is 0.070 (positive), and 0.452 without low-entropy positions. ouro: legacy last-pass Spearman -0.208 (negative); on the matched interval (final normalized states S vs D) the tie-aware value is 0.283 (positive), and 0.325 without low-entropy positions. [exploratory]
- **A_m0**: M0 (stored J1 arrays, within-trace Spearman, question means, equal writer). - **Measured fact (reproduction).** The legacy J3 values are reproduced to within 1e-5: Dory −.155, TML −.334, Ouro −.208. Ties barely matter: the tie-aware value equals the legacy value to 3 decimals, and exact-zero JS is 0–0.5 % of positions. - **Measured fact (matched interval).** On the matched interval (cosine distance of the S and D final normalized states, which are the two states that produce the two distributions), the sign is positive in every model: Dory +.070 [.066, .073], TML +.275 (diagnostic runtime), Ouro +.283 (exploratory). - **Residual-stream measures.** For the loop-end residual endpoint pass 1 → D (recovered exactly), the sign stays negative for Dory (−.163) and TML (−.243). For Ouro it equals the final-state value, +.283, because Ouro's loop-end state is the normalized state. - **Measured fact (confound).** The negative sign is an entropy confound. Within shallow-reader entropy tertiles every motion measure correlates positively with JS: Dory final +.43, loop-end +.35, even the legacy last-pass +.26. TML is +.37 / +.17 / +.07, Ouro +.27 / +.27 / +.07. Dropping low-entropy positions has the same effect; these are positions where both readers are below 0.01 nats, 42–50 % of all positions. Dropping only numerically-zero JS does not. Low-entropy positions show near-zero JS but large state motion. - **Measured fact (overlap).** Top-q overlap with the last-pass motion is below chance (q). Relative to a within-stratum permutation control, overlap is positive for the matched measures, e.g. Dory final-state q = .10: +.098. - **Untested.** None of this establishes that motion causally affects later reasoning; that is M7. Adjacent-depth JS and FP64 recomputation need M1 (outputs/phase_m/manifest/m0_needs_m1.json).
- **Do state updates change the cost of correct reasoning (M7)?** Untested: no M7 blind result yet.

## Diagnostic runs

- No gate failure recorded in validation_parts yet. Inherited from J-L: the TML HF runtime failed J0 (greedy .979/.984 < .99); M0 TML rows use it and are diagnostic.

## Untested hypotheses

- M7-tml-rollback_minus_native: unavailable (not yet run).
- M7-tml-rollback_minus_random: unavailable (not yet run).
- M7-dory-rollback_minus_native: unavailable (not yet run).
- M7-dory-rollback_minus_random: unavailable (not yet run).

## Outstanding work and resume

- `m_gate_dory` — queued; resume: `bash script/phase_m.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m_gate_dory 'm1_capture.py --model dory --task gate --n_gate 8' 'm1_capture.py --model dory --task gate'`)
- `m_gate_ouro` — queued; resume: `bash script/phase_m.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} m_gate_ouro 'm1_capture.py --model ouro --task gate --n_gate 8' 'm1_capture.py --model ouro --task gate'`)
- `m1_dory_s0` — queued; resume: `bash script/phase_m.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m1_dory_s0 'm1_capture.py --model dory --task capture --shard 0/2 --limit 8' 'm1_capture.py --model dory --task capture --shard 0/2'`)
- `m1_dory_s1` — queued; resume: `bash script/phase_m.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m1_dory_s1 'm1_capture.py --model dory --task capture --shard 1/2 --limit 8' 'm1_capture.py --model dory --task capture --shard 1/2'`)
- `m6_dory` — queued; resume: `bash script/phase_m.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m6_dory 'm1_capture.py --model dory --task m6 --limit 4' 'm1_capture.py --model dory --task m6'`)
- `m1_ouro_s0` — queued; resume: `bash script/phase_m.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} m1_ouro_s0 'm1_capture.py --model ouro --task capture --shard 0/2 --limit 8' 'm1_capture.py --model ouro --task capture --shard 0/2'`)
- `m1_ouro_s1` — queued; resume: `bash script/phase_m.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} m1_ouro_s1 'm1_capture.py --model ouro --task capture --shard 1/2 --limit 8' 'm1_capture.py --model ouro --task capture --shard 1/2'`)
- `m6_ouro` — queued; resume: `bash script/phase_m.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf_ouro.sh {gpu} m6_ouro 'm1_capture.py --model ouro --task m6 --limit 4' 'm1_capture.py --model ouro --task m6'`)
- `m7_w_tml5` — running; resume: `bash script/phase_m.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} tml 5 m7_w_tml5 'm7_gen.py --limit 4' 'm7_gen.py'`)
- `m7_B_dory_s0` — held (rebuilding Dory sites with the committed explicit-answer rule (lane D)); resume: `bash script/phase_m.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m7_B_dory_s0 'm7_run.py --model dory --task run --block B --split dev --limit 4 --shard 0/2' 'm7_run.py --model dory --task run --block B --split dev --shard 0/2' 'm7_run.py --model dory --task run --block B --split blind --shard 0/2'`)
- `m7_B_dory_s1` — held (rebuilding Dory sites with the committed explicit-answer rule (lane D)); resume: `bash script/phase_m.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m7_B_dory_s1 'm7_run.py --model dory --task run --block B --split dev --limit 4 --shard 1/2' 'm7_run.py --model dory --task run --block B --split dev --shard 1/2' 'm7_run.py --model dory --task run --block B --split blind --shard 1/2'`)
- `m7_C_dory` — held (rebuilding Dory sites with the committed explicit-answer rule (lane D)); resume: `bash script/phase_m.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m7_C_dory 'm7_run.py --model dory --task run --block C --split dev' 'm7_run.py --model dory --task run --block C --split blind'`)
- `m7_N_dory` — held (rebuilding Dory sites with the committed explicit-answer rule (lane D)); resume: `bash script/phase_m.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m7_N_dory 'm7_run.py --model dory --task run --block N --split dev' 'm7_run.py --model dory --task run --block N --split blind'`)
- `m7_L_dory` — held (rebuilding Dory sites with the committed explicit-answer rule (lane D)); resume: `bash script/phase_m.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m7_L_dory 'm7_run.py --model dory --task run --block L --split dev' 'm7_run.py --model dory --task run --block L --split blind'`)
- `m7_det_tml` — held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)); resume: `bash script/phase_m.sh resume` (lane cmd `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_det_tml 'm7_run.py --model tml --task sites' 'm7_run.py --model tml --task det'`)
- `m7_B_tml_s0` — held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)); resume: `bash script/phase_m.sh resume` (lane cmd `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_B_tml_s0 'm7_run.py --model tml --task run --block B --split dev --limit 4 --shard 0/2' 'm7_run.py --model tml --task run --block B --split dev --shard 0/2' 'm7_run.py --model tml --task run --block B --split blind --shard 0/2'`)
- `m7_B_tml_s1` — held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)); resume: `bash script/phase_m.sh resume` (lane cmd `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_B_tml_s1 'm7_run.py --model tml --task run --block B --split dev --limit 4 --shard 1/2' 'm7_run.py --model tml --task run --block B --split dev --shard 1/2' 'm7_run.py --model tml --task run --block B --split blind --shard 1/2'`)
- `m7_C_tml` — held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)); resume: `bash script/phase_m.sh resume` (lane cmd `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_C_tml 'm7_run.py --model tml --task run --block C --split dev' 'm7_run.py --model tml --task run --block C --split blind'`)
- `m7_N_tml` — held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)); resume: `bash script/phase_m.sh resume` (lane cmd `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_N_tml 'm7_run.py --model tml --task run --block N --split dev' 'm7_run.py --model tml --task run --block N --split blind'`)
- `m7_L_tml` — held (TML HF backend not validated: release only if lane B writes outputs/phase_m/manifest/tml_backend.json with pass=true (then set the runtime env here)); resume: `bash script/phase_m.sh resume` (lane cmd `TML_BACKEND_FROM_LANE_B=1 bash script/run_hf.sh {gpu} m7_L_tml 'm7_run.py --model tml --task run --block L --split dev' 'm7_run.py --model tml --task run --block L --split blind'`)
- `m_j0_tml_fp32` — running; resume: `bash script/phase_m.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m_j0_tml_fp32 'jkl_hf.py --model tml --task j0 --n_j0 8' 'jkl_hf.py --model tml --task j0'`)
- `m_tml_det_fp32` — running; resume: `bash script/phase_m.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m_tml_det_fp32 'm_tml_diag.py --task determinism --n 2' 'm_tml_diag.py --task determinism --n 8'`)
- `m_tml_det_bf16` — queued; resume: `bash script/phase_m.sh resume` (lane cmd `bash script/run_hf.sh {gpu} m_tml_det_bf16 'm_tml_diag.py --task determinism --n 2' 'm_tml_diag.py --task determinism --n 8'`)
- `m_tml_det_fp32_det` — queued; resume: `bash script/phase_m.sh resume` (lane cmd `JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m_tml_det_fp32_det 'm_tml_diag.py --task determinism --n 2 --deterministic' 'm_tml_diag.py --task determinism --n 8 --deterministic'`)
- `m_tml_serve1` — queued; resume: `bash script/phase_m.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} tml 1 m_tml_serve1 'm_tml_diag.py --task serve --n 100'`)
- `m_tml_serve5` — queued; resume: `bash script/phase_m.sh resume` (lane cmd `bash script/run_i.sh {gpu} {port} tml 5 m_tml_serve5 'm_tml_diag.py --task serve --n 100'`)
- `m_tml_det_fp32_nok` — queued; resume: `bash script/phase_m.sh resume` (lane cmd `USE_HUB_KERNELS=NO JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m_tml_det_fp32_nok 'm_tml_diag.py --task determinism --n 2' 'm_tml_diag.py --task determinism --n 8'`)
- `m_j0_tml_fp32_nok` — queued; resume: `bash script/phase_m.sh resume` (lane cmd `USE_HUB_KERNELS=NO JKL_J0_TAG=_nokernels JKL_DTYPE=fp32 bash script/run_hf.sh {gpu} m_j0_tml_fp32_nok 'jkl_hf.py --model tml --task j0 --n_j0 8' 'jkl_hf.py --model tml --task j0'`)

Deviation sections merged: 2.
