# Phases J-L report — 2026-12-28 21:28 EST

Question: do extra loops reduce the explicit cost of reaching a correct answer? Plan: [docs/phase-jkl-experiments.md](../../docs/phase-jkl-experiments.md); preregistration: [manifest/PREREG.md](manifest/PREREG.md); status: [STATUS.md](STATUS.md); deviations: [deviations.md](deviations.md).

**Run state.** Lanes (68: Phase I repair + J-L): 57 completed, 3 queued, 8 running.

## Primary tests (Holm over four; unavailable or untestable = p 1 for the adjustment only)

| test | status | n | estimate | lo | hi | p | p_holm | runtime |
|---|---|---|---|---|---|---|---|---|
| L1-TML | available | 713 | 0.12816 | 0.10313 | 0.15375 | 0.0001 | 0.0004 | serving runtime (validated) |
| L1-Dory | available | 713 | 0.01407 | 0.00386 | 0.02472 | 0.0086 | 0.0258 | serving runtime (validated) |
| L2-TML | diagnostic (J0 gate failed on the HF intervention runtime) | 79 | -30.18891 | -64.8816 | -0.88932 | 0.06489 | 1.0 | HF local (J0 gate fail) |
| L2-Dory | interim (L2 blind lanes still running; not a final result) | 136 | -48.17009 | -82.58878 | -12.23763 | 0.0053 | 1.0 | HF local (J0 gate pass) |

## J0 validation (per model x depth; reference = serving runtime)

| model | depth | gpu | n_traces | greedy_agreement | lp_err_median | lp_err_p95 | lp_err_max | oneshot_vs_chunk_max | incremental_vs_chunk_max | future_change_max | identity_patch_max | restore_max | gate_pass |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| tml | 1 | NVIDIA H200 | 100 | 0.979209090168608 | 0.0010298232082277536 | 0.15697031021118157 | 6.775791645050049 | 6.822746276855469 | 7.971355438232422 | 0.0 |  | 0.0 | False |
| tml | 5 | NVIDIA H200 | 100 | 0.98358719556895 | 0.0005428456352092326 | 0.13258431553840627 | 5.6657538414001465 | 1.647672176361084 | 9.923904418945312 | 0.0 | 0.0 | 0.0 | False |
| tml_fq | 1 | NVIDIA H200 | 8 | 0.9802508799697621 | 3.3615877327974886e-05 | 0.15923044085502625 | 3.9943575859069824 | 1.5882318019866943 | 7.379190444946289 | 13.297958374023438 |  | 0.0 | False |
| tml_fq | 5 | NVIDIA H200 | 8 | 0.9850700432307292 | 2.264915019623004e-05 | 0.1399824619293213 | 1.587269902229309 | 1.924428939819336 | 9.0926513671875 | 15.875957489013672 | 0.0 | 0.0 | False |
| dory | 1 | NVIDIA H200 | 100 | 0.9887936980956329 | 0.003193594515323639 | 0.06618770956993102 | 3.207362651824951 | 0.6717087030410767 | 7.794116973876953 | 0.0 |  | 0.4485816955566406 | False |
| dory | 4 | NVIDIA H200 | 100 | 0.9874141162273717 | 0.003167111426591873 | 0.07668133974075317 | 2.78104305267334 | 1.8354988098144531 | 2.7378463745117188 | 0.0 | 0.3431377410888672 | 0.8323402404785156 | False |
| dory_fp32 | 1 | NVIDIA H200 | 100 | 0.9921706328311677 | 0.0022183209657669067 | 0.045003652572631836 | 1.7349095344543457 | 0.00023412704467773438 | 0.000698089599609375 | 0.0 |  | 0.0 | True |
| dory_fp32 | 4 | NVIDIA H200 | 100 | 0.9911463493094889 | 0.0022016242146492004 | 0.052387487888336165 | 3.037931442260742 | 0.08139872550964355 | 0.00246429443359375 | 0.0 | 0.0 | 0.0 | True |

## L1 common-reader continuation (blind, switch at 512)

| model | budget | contrast | n | estimate | lo | hi | p | q_bh |
|---|---|---|---|---|---|---|---|---|
| tml | 640 | writer_D_minus_S_success | 713 | 0.13723 | 0.10934 | 0.167 | 0.0001 | 0.00016 |
| tml | 640 | reader_D_minus_S_success | 713 | 0.01788 | 0.01064 | 0.02509 | 0.0001 | 0.00016 |
| tml | 640 | interaction_success | 713 | -0.00846 | -0.02379 | 0.00717 | 0.27677 | 0.31889 |
| tml | 768 | writer_D_minus_S_success | 713 | 0.14009 | 0.11368 | 0.16728 | 0.0001 | 0.00016 |
| tml | 768 | reader_D_minus_S_success | 713 | 0.03202 | 0.02259 | 0.04185 | 0.0001 | 0.00016 |
| tml | 768 | interaction_success | 713 | -0.00782 | -0.02724 | 0.01159 | 0.42716 | 0.48169 |
| tml | 1024 | writer_D_minus_S_success | 713 | 0.12816 | 0.10313 | 0.15375 | 0.0001 | 0.00016 |
| tml | 1024 | reader_D_minus_S_success | 713 | 0.05832 | 0.04492 | 0.07222 | 0.0001 | 0.00016 |
| tml | 1024 | interaction_success | 713 | -0.01811 | -0.04169 | 0.00552 | 0.13409 | 0.16624 |
| tml | 1024 | writer_D_minus_S_success_both_live_noans | 406 | 0.17867 | 0.13742 | 0.22065 | 0.0001 | 0.00016 |
| tml | 1024 | writer_D_minus_S_success_both_live | 422 | 0.17134 | 0.13258 | 0.2107 | 0.0001 | 0.00016 |
| tml | 1536 | writer_D_minus_S_success | 713 | 0.0922 | 0.07122 | 0.11361 | 0.0001 | 0.00016 |
| tml | 1536 | reader_D_minus_S_success | 713 | 0.07674 | 0.06232 | 0.09145 | 0.0001 | 0.00016 |
| tml | 1536 | interaction_success | 713 | -0.0516 | -0.0785 | -0.02513 | 0.0002 | 0.00032 |
| tml | 2560 | writer_D_minus_S_success | 713 | 0.07362 | 0.05494 | 0.09295 | 0.0001 | 0.00016 |
| tml | 2560 | reader_D_minus_S_success | 713 | 0.09416 | 0.07807 | 0.11008 | 0.0001 | 0.00016 |
| tml | 2560 | interaction_success | 713 | -0.02912 | -0.05067 | -0.00686 | 0.0091 | 0.01295 |
| tml | 4608 | writer_D_minus_S_success | 713 | 0.05703 | 0.04004 | 0.0742 | 0.0001 | 0.00016 |
| tml | 4608 | reader_D_minus_S_success | 713 | 0.09786 | 0.08302 | 0.11318 | 0.0001 | 0.00016 |
| tml | 4608 | interaction_success | 713 | -0.03462 | -0.05496 | -0.01345 | 0.0019 | 0.00284 |
| tml | 4608 | writer_D_minus_S_tokens_to_correct | 713 | -368.86393 | -437.35277 | -302.20682 | 0.0001 | 0.00016 |
| tml | 4608 | reader_D_minus_S_tokens_to_correct | 713 | -335.61796 | -380.1852 | -291.73354 | 0.0001 | 0.00016 |
| dory | 640 | writer_D_minus_S_success | 713 | 0.00556 | 0.00093 | 0.01157 | 0.05119 | 0.06825 |
| dory | 640 | reader_D_minus_S_success | 713 | 0.0 | -0.00185 | 0.00185 | 1.0 | 1.0 |
| dory | 640 | interaction_success | 713 | -0.0037 | -0.00926 | 0.00093 | 0.20128 | 0.24245 |
| dory | 768 | writer_D_minus_S_success | 713 | 0.00616 | -4e-05 | 0.01389 | 0.08229 | 0.10509 |
| dory | 768 | reader_D_minus_S_success | 713 | 0.0031 | -0.00231 | 0.00866 | 0.27187 | 0.31668 |
| dory | 768 | interaction_success | 713 | -0.00064 | -0.00805 | 0.00676 | 0.89271 | 0.90988 |
| dory | 1024 | writer_D_minus_S_success | 713 | 0.01407 | 0.00386 | 0.02472 | 0.0086 | 0.01232 |
| dory | 1024 | reader_D_minus_S_success | 713 | 0.00264 | -0.00322 | 0.00847 | 0.37356 | 0.4235 |
| dory | 1024 | interaction_success | 713 | 0.00584 | -0.00652 | 0.01848 | 0.36696 | 0.41826 |
| dory | 1024 | writer_D_minus_S_success_both_live_noans | 331 | 0.00794 | -0.00215 | 0.01902 | 0.14039 | 0.17304 |
| dory | 1024 | writer_D_minus_S_success_both_live | 713 | 0.01407 | 0.00386 | 0.02472 | 0.0086 | 0.01232 |
| dory | 1536 | writer_D_minus_S_success | 713 | 0.01505 | 0.00444 | 0.0263 | 0.0072 | 0.01045 |
| dory | 1536 | reader_D_minus_S_success | 713 | 0.01974 | 0.01107 | 0.02877 | 0.0001 | 0.00016 |
| dory | 1536 | interaction_success | 713 | 0.00236 | -0.01374 | 0.01838 | 0.76912 | 0.80322 |
| dory | 2560 | writer_D_minus_S_success | 713 | 0.03825 | 0.02364 | 0.05284 | 0.0001 | 0.00016 |
| dory | 2560 | reader_D_minus_S_success | 713 | 0.04919 | 0.0374 | 0.06158 | 0.0001 | 0.00016 |
| dory | 2560 | interaction_success | 713 | 0.02191 | -0.00086 | 0.04478 | 0.06089 | 0.08018 |
| dory | 4608 | writer_D_minus_S_success | 713 | 0.02153 | 0.00848 | 0.03448 | 0.0015 | 0.00226 |
| dory | 4608 | reader_D_minus_S_success | 713 | 0.08621 | 0.07068 | 0.10259 | 0.0001 | 0.00016 |
| dory | 4608 | interaction_success | 713 | -0.00598 | -0.02903 | 0.01725 | 0.61914 | 0.67026 |
| dory | 4608 | writer_D_minus_S_tokens_to_correct | 713 | -85.40238 | -115.45373 | -56.12972 | 0.0001 | 0.00016 |
| dory | 4608 | reader_D_minus_S_tokens_to_correct | 713 | -185.11523 | -213.94561 | -158.06432 | 0.0001 | 0.00016 |


Decomposition of the writer contrast at budget 1024 (components sum to the total):


| model | split | component | n_in_component | estimate | lo | hi |
|---|---|---|---|---|---|---|
| tml | blind | both_finished | 127 | 0.00378 | -0.00245 | 0.01168 |
| tml | blind | one_finished | 164 | 0.0404 | 0.02641 | 0.05541 |
| tml | blind | both_live | 422 | 0.08397 | 0.06399 | 0.105 |
| tml | dev | both_finished | 36 | 0.01163 | 0.0 | 0.02907 |
| tml | dev | one_finished | 35 | 0.03222 | 0.00963 | 0.0575 |
| tml | dev | both_live | 135 | 0.06359 | 0.02969 | 0.10028 |
| dory | blind | both_finished | 0 | 0.0 | 0.0 | 0.0 |
| dory | blind | one_finished | 0 | 0.0 | 0.0 | 0.0 |
| dory | blind | both_live | 713 | 0.01407 | 0.00386 | 0.02472 |
| dory | dev | both_finished | 0 | 0.0 | 0.0 | 0.0 |
| dory | dev | one_finished | 0 | 0.0 | 0.0 | 0.0 |
| dory | dev | both_live | 206 | 0.02139 | 0.00561 | 0.04051 |


Figure: [l1/success_vs_budget.png](l1/success_vs_budget.png)

## L2 historical-state intervention (fresh synthetic)

| model | split | measure | contrast | n | estimate | lo | hi | p | q_bh |
|---|---|---|---|---|---|---|---|---|---|
| tml | blind | fp_tokens | anchor_minus_control | 79 | -30.18891 | -64.8816 | -0.88932 | 0.06489 | 0.09535 |
| tml | blind | fp_tokens | anchor_minus_identity | 79 | -3.68543 | -19.91621 | 11.75952 | 0.65163 | 0.79521 |
| tml | blind | fp_tokens | control_minus_identity | 79 | 26.50348 | -3.38185 | 61.71623 | 0.10919 | 0.15882 |
| tml | blind | correct | anchor_minus_control | 79 | 0.00769 | 0.0 | 0.02308 | 0.59114 | 0.76176 |
| tml | blind | correct | anchor_minus_identity | 79 | 0.00385 | 0.0 | 0.01154 | 0.61364 | 0.76176 |
| tml | blind | correct | control_minus_identity | 79 | -0.00385 | -0.01923 | 0.00769 | 0.83042 | 0.98827 |
| tml | blind | next_update_present | anchor_minus_control | 79 | 0.02172 | -0.02543 | 0.07585 | 0.41576 | 0.57567 |
| tml | blind | next_update_present | anchor_minus_identity | 79 | 0.03739 | -0.01836 | 0.09971 | 0.22368 | 0.31891 |
| tml | blind | next_update_present | control_minus_identity | 79 | 0.01568 | -0.02407 | 0.06078 | 0.49015 | 0.66586 |
| tml | blind | capped | anchor_minus_control | 79 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | blind | capped | anchor_minus_identity | 79 | -0.00385 | -0.01154 | 0.0 | 0.61364 | 0.76176 |
| tml | blind | capped | control_minus_identity | 79 | -0.00385 | -0.01154 | 0.0 | 0.61364 | 0.76176 |
| tml | blind | n_wrong | anchor_minus_control | 79 | -0.08741 | -0.41144 | 0.20892 | 0.61004 | 0.76176 |
| tml | blind | n_wrong | anchor_minus_identity | 79 | 0.06449 | -0.08357 | 0.26079 | 0.50495 | 0.67956 |
| tml | blind | n_wrong | control_minus_identity | 79 | 0.1519 | -0.06354 | 0.46996 | 0.37786 | 0.52827 |
| tml | blind | n_suffix | anchor_minus_control | 79 | -16.28891 | -38.4421 | 3.75023 | 0.13539 | 0.19496 |
| tml | blind | n_suffix | anchor_minus_identity | 79 | -3.68543 | -19.91621 | 11.75952 | 0.65163 | 0.79521 |
| tml | blind | n_suffix | control_minus_identity | 79 | 12.60348 | -8.41582 | 34.87256 | 0.26567 | 0.37506 |
| tml | dev | fp_tokens | anchor_minus_control | 11 | -39.31818 | -39.31818 | -39.31818 | 0.0001 | 0.00017 |
| tml | dev | fp_tokens | anchor_minus_identity | 11 | -37.45455 | -37.45455 | -37.45455 | 0.0001 | 0.00017 |
| tml | dev | fp_tokens | control_minus_identity | 11 | 1.86364 | 1.86364 | 1.86364 | 0.0001 | 0.00017 |
| tml | dev | correct | anchor_minus_control | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | correct | anchor_minus_identity | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | correct | control_minus_identity | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | next_update_present | anchor_minus_control | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | next_update_present | anchor_minus_identity | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | next_update_present | control_minus_identity | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | capped | anchor_minus_control | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | capped | anchor_minus_identity | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | capped | control_minus_identity | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | n_wrong | anchor_minus_control | 11 | -0.04545 | -0.04545 | -0.04545 | 0.0001 | 0.00017 |
| tml | dev | n_wrong | anchor_minus_identity | 11 | 0.04545 | 0.04545 | 0.04545 | 0.0001 | 0.00017 |
| tml | dev | n_wrong | control_minus_identity | 11 | 0.09091 | 0.09091 | 0.09091 | 0.0001 | 0.00017 |
| tml | dev | n_suffix | anchor_minus_control | 11 | -39.31818 | -39.31818 | -39.31818 | 0.0001 | 0.00017 |
| tml | dev | n_suffix | anchor_minus_identity | 11 | -37.45455 | -37.45455 | -37.45455 | 0.0001 | 0.00017 |
| tml | dev | n_suffix | control_minus_identity | 11 | 1.86364 | 1.86364 | 1.86364 | 0.0001 | 0.00017 |
| dory | blind | fp_tokens | anchor_minus_control | 136 | -48.17009 | -82.58878 | -12.23763 | 0.0053 | 0.00812 |
| dory | blind | fp_tokens | anchor_minus_identity | 136 | 2.39218 | -26.25316 | 31.23971 | 0.87191 | 1.0 |
| dory | blind | fp_tokens | control_minus_identity | 136 | 50.56227 | 19.54389 | 82.60758 | 0.001 | 0.0016 |
| dory | blind | correct | anchor_minus_control | 136 | 0.07638 | 0.03047 | 0.1207 | 0.0005 | 0.00082 |
| dory | blind | correct | anchor_minus_identity | 136 | 0.00534 | -0.03357 | 0.04397 | 0.79252 | 0.95102 |
| dory | blind | correct | control_minus_identity | 136 | -0.07103 | -0.12214 | -0.02628 | 0.0033 | 0.00511 |
| dory | blind | next_update_present | anchor_minus_control | 136 | 0.00202 | -0.01889 | 0.02285 | 0.84692 | 0.99964 |
| dory | blind | next_update_present | anchor_minus_identity | 136 | 0.00596 | -0.01187 | 0.02543 | 0.52985 | 0.70647 |
| dory | blind | next_update_present | control_minus_identity | 136 | 0.00395 | -0.01042 | 0.02091 | 0.60734 | 0.76176 |
| dory | blind | capped | anchor_minus_control | 136 | -0.07922 | -0.12504 | -0.03295 | 0.0004 | 0.00066 |
| dory | blind | capped | anchor_minus_identity | 136 | -0.0025 | -0.04126 | 0.03665 | 0.90061 | 1.0 |
| dory | blind | capped | control_minus_identity | 136 | 0.07672 | 0.03118 | 0.12838 | 0.0015 | 0.00237 |
| dory | blind | n_wrong | anchor_minus_control | 136 | 0.10949 | -0.1503 | 0.39855 | 0.43786 | 0.60049 |
| dory | blind | n_wrong | anchor_minus_identity | 136 | 0.02834 | -0.27058 | 0.33968 | 0.86081 | 1.0 |
| dory | blind | n_wrong | control_minus_identity | 136 | -0.08115 | -0.36489 | 0.17291 | 0.56204 | 0.74251 |
| dory | blind | n_suffix | anchor_minus_control | 136 | -47.0593 | -81.38128 | -10.89387 | 0.0091 | 0.01379 |
| dory | blind | n_suffix | anchor_minus_identity | 136 | 5.74161 | -23.81716 | 35.44883 | 0.70973 | 0.85883 |
| dory | blind | n_suffix | control_minus_identity | 136 | 52.80091 | 21.4038 | 85.35017 | 0.0009 | 0.00146 |
| dory | dev | fp_tokens | anchor_minus_control | 13 | -76.69231 | -76.69231 | -76.69231 | 0.0001 | 0.00017 |
| dory | dev | fp_tokens | anchor_minus_identity | 13 | -117.61538 | -117.61538 | -117.61538 | 0.0001 | 0.00017 |
| dory | dev | fp_tokens | control_minus_identity | 13 | -40.92308 | -40.92308 | -40.92308 | 0.0001 | 0.00017 |
| dory | dev | correct | anchor_minus_control | 13 | -0.03846 | -0.03846 | -0.03846 | 0.0001 | 0.00017 |
| dory | dev | correct | anchor_minus_identity | 13 | -0.03846 | -0.03846 | -0.03846 | 0.0001 | 0.00017 |
| dory | dev | correct | control_minus_identity | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |

(12 more rows in `l2/effects.csv`)


Eligibility:


| model | split | eligible | reason | n |
|---|---|---|---|---|
| tml | blind | False | next_update_before_prefix_end | 2 |
| tml | blind | False | no_eligible_update | 5 |
| tml | blind | False | no_matched_control | 35 |
| tml | blind | True | ok | 79 |
| tml | dev | False | no_eligible_update | 1 |
| tml | dev | False | no_matched_control | 4 |
| tml | dev | True | ok | 11 |
| dory | blind | False | next_update_before_prefix_end | 19 |
| dory | blind | False | no_eligible_update | 1 |
| dory | blind | False | no_matched_control | 33 |
| dory | blind | True | ok | 136 |
| dory | dev | False | next_update_before_prefix_end | 1 |
| dory | dev | False | no_matched_control | 2 |
| dory | dev | True | ok | 13 |

## K1 historical KV replacement (discovery, exploratory)

| model | kind | arm | measure | n | estimate | lo | hi | q_bh |
|---|---|---|---|---|---|---|---|---|
| tml | all | adjacent | js_next | 400 | 0.0004 | 0.00029 | 0.00053 | 0.00028 |
| tml | all | adjacent | delta_gold_margin_vs_D | 400 | 0.00862 | -0.05675 | 0.07428 | 0.9134 |
| tml | all | all_past | js_next | 400 | 0.00635 | 0.00491 | 0.00792 | 0.00028 |
| tml | all | all_past | delta_gold_margin_vs_D | 400 | -0.46209 | -0.64635 | -0.27941 | 0.00028 |
| tml | all | all_past+conv | js_next | 400 | 0.00678 | 0.00527 | 0.00837 | 0.00028 |
| tml | all | all_past+conv | delta_gold_margin_vs_D | 400 | -0.4499 | -0.63561 | -0.26468 | 0.00028 |
| tml | all | identity | js_next | 400 | 0.0 | 0.0 | 0.0 | 0.00028 |
| tml | all | identity | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| tml | all | last32 | js_next | 400 | 0.00416 | 0.00303 | 0.00546 | 0.00028 |
| tml | all | last32 | delta_gold_margin_vs_D | 400 | -0.10157 | -0.18887 | -0.01797 | 0.03771 |
| tml | all | last32+conv | js_next | 400 | 0.00463 | 0.00353 | 0.00586 | 0.00028 |
| tml | all | last32+conv | delta_gold_margin_vs_D | 400 | -0.1165 | -0.20121 | -0.03511 | 0.01113 |
| tml | all | native_D | js_next | 400 | 0.0 | 0.0 | 0.0 | 0.00028 |
| tml | all | native_D | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| tml | all | native_S | js_next | 400 | 0.01017 | 0.00787 | 0.01273 | 0.00028 |
| tml | all | native_S | delta_gold_margin_vs_D | 400 | -0.77744 | -1.00699 | -0.54593 | 0.00028 |
| tml | all | norm_matched | js_next | 400 | 0.00821 | 0.00611 | 0.01052 | 0.00028 |
| tml | all | norm_matched | delta_gold_margin_vs_D | 400 | -0.45451 | -0.67336 | -0.24417 | 0.00028 |
| tml | all | question_only | js_next | 400 | 0.00026 | 0.00018 | 0.00035 | 0.00028 |
| tml | all | question_only | delta_gold_margin_vs_D | 400 | -0.22291 | -0.34523 | -0.10222 | 0.00098 |
| tml | all | random32 | js_next | 400 | 7e-05 | 4e-05 | 0.00011 | 0.00098 |
| tml | all | random32 | delta_gold_margin_vs_D | 400 | -0.04073 | -0.09403 | 0.01029 | 0.18535 |
| tml | all | reasoning_only | js_next | 400 | 0.00614 | 0.00467 | 0.00778 | 0.00028 |
| tml | all | reasoning_only | delta_gold_margin_vs_D | 400 | -0.29718 | -0.44017 | -0.15815 | 0.00028 |
| tml | all | single_p2 | js_next | 400 | 0.00019 | 0.00013 | 0.00025 | 0.00028 |
| tml | all | single_p2 | delta_gold_margin_vs_D | 400 | -0.02298 | -0.09304 | 0.04177 | 0.62583 |
| tml | all | single_p3 | js_next | 400 | 0.00038 | 0.00029 | 0.00049 | 0.00028 |
| tml | all | single_p3 | delta_gold_margin_vs_D | 400 | -0.09157 | -0.1658 | -0.02401 | 0.02266 |
| tml | all | single_p4 | js_next | 400 | 0.00056 | 0.00044 | 0.00068 | 0.00028 |
| tml | all | single_p4 | delta_gold_margin_vs_D | 400 | -0.10418 | -0.19566 | -0.01803 | 0.03748 |
| tml | all | single_p5 | js_next | 400 | 0.00178 | 0.0013 | 0.00238 | 0.00028 |
| tml | all | single_p5 | delta_gold_margin_vs_D | 400 | -0.25482 | -0.34925 | -0.16113 | 0.00028 |
| tml | all | last32-random32 | js_next | 400 | 0.00409 | 0.00297 | 0.00538 | 0.00028 |
| tml | all | all_past-norm_matched | js_next | 400 | -0.00185 | -0.00403 | 0.00027 | 0.13283 |
| tml | all | all_past-adjacent | js_next | 400 | 0.00595 | 0.00459 | 0.00744 | 0.00028 |
| tml | all | all_past-identity | js_next | 400 | 0.00635 | 0.00491 | 0.00792 | 0.00028 |
| dory | all | adjacent | js_next | 399 | 0.00025 | 0.00017 | 0.00034 | 0.00028 |
| dory | all | adjacent | delta_gold_margin_vs_D | 400 | -0.01905 | -0.03563 | -0.00256 | 0.04052 |
| dory | all | all_past | js_next | 399 | 0.00871 | 0.00671 | 0.01096 | 0.00028 |
| dory | all | all_past | delta_gold_margin_vs_D | 400 | -0.27812 | -0.38336 | -0.18097 | 0.00028 |
| dory | all | identity | js_next | 400 | 0.0 | 0.0 | 0.0 | 0.00028 |
| dory | all | identity | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | last32 | js_next | 399 | 0.00665 | 0.00478 | 0.00889 | 0.00028 |
| dory | all | last32 | delta_gold_margin_vs_D | 400 | 0.08061 | 0.03351 | 0.12281 | 0.00185 |
| dory | all | native_D | js_next | 400 | 0.0 | 0.0 | 0.0 | 0.00028 |
| dory | all | native_D | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | native_S | js_next | 399 | 0.01076 | 0.0085 | 0.01326 | 0.00028 |
| dory | all | native_S | delta_gold_margin_vs_D | 400 | -0.48514 | -0.60951 | -0.36818 | 0.00028 |
| dory | all | norm_matched | js_next | 399 | 0.01481 | 0.01143 | 0.01862 | 0.00028 |
| dory | all | norm_matched | delta_gold_margin_vs_D | 400 | 0.01762 | -0.21954 | 0.25467 | 0.99452 |
| dory | all | question_only | js_next | 399 | 0.00015 | 8e-05 | 0.00024 | 0.00207 |
| dory | all | question_only | delta_gold_margin_vs_D | 400 | -0.01027 | -0.05103 | 0.02969 | 0.73795 |
| dory | all | random32 | js_next | 399 | 2e-05 | 2e-05 | 4e-05 | 0.00052 |
| dory | all | random32 | delta_gold_margin_vs_D | 400 | -0.00786 | -0.01935 | 0.00404 | 0.26776 |
| dory | all | reasoning_only | js_next | 399 | 0.0086 | 0.0065 | 0.01102 | 0.00028 |
| dory | all | reasoning_only | delta_gold_margin_vs_D | 400 | -0.30729 | -0.40416 | -0.21907 | 0.00028 |
| dory | all | single_p2 | js_next | 399 | 1e-05 | 0.0 | 1e-05 | 0.00528 |
| dory | all | single_p2 | delta_gold_margin_vs_D | 400 | 0.00121 | -0.00088 | 0.00307 | 0.3132 |
| dory | all | single_p3 | js_next | 399 | 0.00018 | 0.00011 | 0.00028 | 0.00052 |
| dory | all | single_p3 | delta_gold_margin_vs_D | 400 | 0.02459 | 0.01606 | 0.03331 | 0.00028 |

(6 more rows in `k1/effects.csv`)

## J1 token scoring (serving runtime; discovery panel)

| model | measure | writer | n | estimate | lo | hi |
|---|---|---|---|---|---|---|
| tml | flip_rate | equal_writer | 1860 | 0.06266 | 0.06191 | 0.06342 |
| tml | frac_strengthen | equal_writer | 1860 | 0.68396 | 0.68212 | 0.68575 |
| tml | frac_suppress | equal_writer | 1860 | 0.25618 | 0.25421 | 0.25814 |
| tml | mean_abs_dlp | equal_writer | 1860 | 0.10866 | 0.10735 | 0.10993 |
| tml | mean_dlp | equal_writer | 1860 | 0.00726 | 0.00642 | 0.00808 |
| tml | sum_dlp | equal_writer | 1860 | -8.71011 | -13.5188 | -3.81213 |
| dory | flip_rate | equal_writer | 1860 | 0.06518 | 0.0646 | 0.06575 |
| dory | frac_strengthen | equal_writer | 1860 | 0.51928 | 0.51807 | 0.52044 |
| dory | frac_suppress | equal_writer | 1860 | 0.41477 | 0.4137 | 0.41586 |
| dory | mean_abs_dlp | equal_writer | 1860 | 0.10251 | 0.10157 | 0.10343 |
| dory | mean_dlp | equal_writer | 1860 | 0.00443 | 0.00405 | 0.00482 |
| dory | sum_dlp | equal_writer | 1860 | 14.42227 | 9.53961 | 19.25063 |


HF full-vocabulary metrics and J2 motion (diagnostic where the J0 gate failed):


| model | measure | writer | n | estimate | lo | hi | j0_gate |
|---|---|---|---|---|---|---|---|
| tml | final_cosdist_SD | equal_writer | 1769 | 0.03548 | 0.03525 | 0.03571 | fail_or_pending (diagnostic) |
| tml | flip_rate_hf | equal_writer | 1769 | 0.06168 | 0.06091 | 0.06245 | fail_or_pending (diagnostic) |
| tml | js_share_top10 | equal_writer | 1769 | 0.71823 | 0.71558 | 0.72093 | fail_or_pending (diagnostic) |
| tml | mean_abs_dlp_hf | equal_writer | 1769 | 0.10791 | 0.10659 | 0.10921 | fail_or_pending (diagnostic) |
| tml | mean_cosdist_p12 | equal_writer | 1769 | 0.06838 | 0.06805 | 0.06872 | fail_or_pending (diagnostic) |
| tml | mean_cosdist_p23 | equal_writer | 1769 | 0.05609 | 0.05578 | 0.05641 | fail_or_pending (diagnostic) |
| tml | mean_cosdist_p34 | equal_writer | 1769 | 0.0187 | 0.01852 | 0.01887 | fail_or_pending (diagnostic) |
| tml | mean_cosdist_p45 | equal_writer | 1769 | 0.01186 | 0.01173 | 0.012 | fail_or_pending (diagnostic) |
| tml | mean_dent | equal_writer | 1769 | -0.03754 | -0.0381 | -0.03696 | fail_or_pending (diagnostic) |
| tml | mean_dstop | equal_writer | 1769 | 0.00037 | 0.00035 | 0.00039 | fail_or_pending (diagnostic) |
| tml | mean_js | equal_writer | 1769 | 0.01326 | 0.01308 | 0.01344 | fail_or_pending (diagnostic) |
| tml | mean_net_over_path | equal_writer | 1769 | 0.3472 | 0.34687 | 0.34752 | fail_or_pending (diagnostic) |
| tml | mean_path | equal_writer | 1769 | 265.04081 | 264.49588 | 265.60539 | fail_or_pending (diagnostic) |
| tml | mean_rell2_p12 | equal_writer | 1769 | 0.36649 | 0.36576 | 0.36722 | fail_or_pending (diagnostic) |
| tml | mean_rell2_p23 | equal_writer | 1769 | 0.39254 | 0.3915 | 0.39359 | fail_or_pending (diagnostic) |
| tml | mean_rell2_p34 | equal_writer | 1769 | 0.17001 | 0.16933 | 0.1707 | fail_or_pending (diagnostic) |
| tml | mean_rell2_p45 | equal_writer | 1769 | 0.1291 | 0.12844 | 0.12977 | fail_or_pending (diagnostic) |
| tml | spearman_js_motion | equal_writer | 1769 | -0.33382 | -0.33719 | -0.33051 | fail_or_pending (diagnostic) |
| tml | top10_overlap | equal_writer | 1769 | 0.00761 | 0.00699 | 0.00824 | fail_or_pending (diagnostic) |
| tml | top10_overlap_expected | equal_writer | 1769 | 0.09897 | 0.09893 | 0.09901 | fail_or_pending (diagnostic) |
| dory | final_cosdist_SD | equal_writer | 1769 | 0.02619 | 0.02603 | 0.02635 | fail_or_pending (diagnostic) |
| dory | flip_rate_hf | equal_writer | 1769 | 0.06457 | 0.06398 | 0.06515 | fail_or_pending (diagnostic) |
| dory | js_share_top10 | equal_writer | 1769 | 0.70378 | 0.70147 | 0.70604 | fail_or_pending (diagnostic) |
| dory | mean_abs_dlp_hf | equal_writer | 1769 | 0.10154 | 0.10057 | 0.10249 | fail_or_pending (diagnostic) |
| dory | mean_cosdist_p12 | equal_writer | 1769 | 0.0005 | 0.0005 | 0.0005 | fail_or_pending (diagnostic) |
| dory | mean_cosdist_p23 | equal_writer | 1769 | 0.00013 | 0.00013 | 0.00013 | fail_or_pending (diagnostic) |
| dory | mean_cosdist_p34 | equal_writer | 1769 | 7e-05 | 7e-05 | 7e-05 | fail_or_pending (diagnostic) |
| dory | mean_dent | equal_writer | 1769 | -0.02038 | -0.02074 | -0.02003 | fail_or_pending (diagnostic) |
| dory | mean_dstop | equal_writer | 1769 | -1e-05 | -1e-05 | -0.0 | fail_or_pending (diagnostic) |
| dory | mean_js | equal_writer | 1769 | 0.01069 | 0.01056 | 0.01082 | fail_or_pending (diagnostic) |
| dory | mean_net_over_path | equal_writer | 1769 | 0.77507 | 0.77436 | 0.77579 | fail_or_pending (diagnostic) |
| dory | mean_path | equal_writer | 1769 | 0.18463 | 0.1838 | 0.18549 | fail_or_pending (diagnostic) |
| dory | mean_rell2_p12 | equal_writer | 1769 | 0.02963 | 0.02952 | 0.02974 | fail_or_pending (diagnostic) |
| dory | mean_rell2_p23 | equal_writer | 1769 | 0.01112 | 0.01106 | 0.01118 | fail_or_pending (diagnostic) |
| dory | mean_rell2_p34 | equal_writer | 1769 | 0.00669 | 0.00664 | 0.00673 | fail_or_pending (diagnostic) |
| dory | spearman_js_motion | equal_writer | 1769 | -0.15454 | -0.15771 | -0.1514 | fail_or_pending (diagnostic) |
| dory | top10_overlap | equal_writer | 1769 | 0.03663 | 0.03559 | 0.03765 | fail_or_pending (diagnostic) |
| dory | top10_overlap_expected | equal_writer | 1769 | 0.09979 | 0.09978 | 0.0998 | fail_or_pending (diagnostic) |


J3 motion x JS quadrants (dev-frozen quartiles, blind positions):


| model | quadrant | n_positions | frac_positions | mean_abs_dlp | n_questions |
|---|---|---|---|---|---|
| tml | highMotion_highJS | 34597 | 0.0042 | 0.5696 | 1111 |
| tml | highMotion_lowJS | 892388 | 0.1073 | 0.0 | 1432 |
| tml | lowMotion_highJS | 910016 | 0.1094 | 0.4188 | 1432 |
| tml | lowMotion_lowJS | 241822 | 0.0291 | 0.0 | 1432 |
| tml | middle | 6239572 | 0.7501 | 0.1155 | 1432 |
| dory | highMotion_highJS | 848490 | 0.0542 | 0.5697 | 1420 |
| dory | highMotion_lowJS | 1833872 | 0.1172 | 0.0 | 1431 |
| dory | lowMotion_highJS | 504568 | 0.0323 | 0.3748 | 1431 |
| dory | lowMotion_lowJS | 879583 | 0.0562 | 0.0 | 1431 |
| dory | middle | 11575006 | 0.74 | 0.1265 | 1431 |

## I-repair (exploratory; Phase I readouts in three views)

| source | split | task | model | view | contrast | n | estimate | lo | hi |
|---|---|---|---|---|---|---|---|---|---|
| hist | all | i3 | tml | full | reader_effect | 1371 | 0.02998 | 0.01677 | 0.04307 |
| hist | all | i3 | tml | full | writer_effect | 1371 | 0.06486 | 0.04514 | 0.08424 |
| hist | all | i3 | tml | both_live | reader_effect | 564 | 0.03942 | 0.02161 | 0.05683 |
| hist | all | i3 | tml | both_live | writer_effect | 564 | 0.10879 | 0.01492 | 0.20606 |
| hist | all | i3 | tml | both_live_noans | reader_effect | 530 | 0.04112 | 0.02258 | 0.05948 |
| hist | all | i3 | tml | both_live_noans | writer_effect | 530 | 0.13724 | 0.05508 | 0.24103 |
| hist | all | i5 | tml | full | reader_effect | 1371 | 0.03075 | 0.01789 | 0.04356 |
| hist | all | i5 | tml | full | writer_effect | 1371 | 0.06266 | 0.04275 | 0.0828 |
| hist | all | i5 | tml | both_live | reader_effect | 564 | 0.03646 | 0.01921 | 0.05389 |
| hist | all | i5 | tml | both_live | writer_effect | 564 | 0.10047 | 0.00725 | 0.1982 |
| hist | all | i5 | tml | both_live_noans | reader_effect | 530 | 0.03718 | 0.0193 | 0.05551 |
| hist | all | i5 | tml | both_live_noans | writer_effect | 530 | 0.13201 | 0.04921 | 0.23499 |
| hist | all | i3 | dory | full | reader_effect | 1371 | 0.02315 | 0.01169 | 0.03468 |
| hist | all | i3 | dory | full | writer_effect | 1371 | 0.02849 | 0.01192 | 0.04541 |
| hist | all | i3 | dory | both_live | reader_effect | 1312 | 0.02326 | 0.01158 | 0.03491 |
| hist | all | i3 | dory | both_live | writer_effect | 1312 | 0.02954 | 0.01247 | 0.04701 |
| hist | all | i3 | dory | both_live_noans | reader_effect | 458 | 0.03356 | 0.00671 | 0.06048 |
| hist | all | i3 | dory | both_live_noans | writer_effect | 458 | 0.01427 | -0.03483 | 0.06208 |
| hist | all | i5 | dory | full | reader_effect | 1371 | 0.02182 | 0.00988 | 0.03397 |
| hist | all | i5 | dory | full | writer_effect | 1371 | 0.02578 | 0.00885 | 0.04255 |
| hist | all | i5 | dory | both_live | reader_effect | 1312 | 0.02192 | 0.00983 | 0.03416 |
| hist | all | i5 | dory | both_live | writer_effect | 1312 | 0.02673 | 0.00938 | 0.04397 |
| hist | all | i5 | dory | both_live_noans | reader_effect | 458 | 0.03315 | 0.00563 | 0.06099 |
| hist | all | i5 | dory | both_live_noans | writer_effect | 458 | 0.00969 | -0.03987 | 0.05817 |
| i8 | eval | i3 | tml | full | reader_effect | 726 | 0.04519 | 0.02362 | 0.06666 |
| i8 | eval | i3 | tml | full | writer_effect | 726 | 0.07496 | 0.05181 | 0.09794 |
| i8 | eval | i3 | tml | both_live | reader_effect | 455 | 0.07436 | 0.04005 | 0.10932 |
| i8 | eval | i3 | tml | both_live | writer_effect | 455 | 0.09476 | 0.0553 | 0.1359 |
| i8 | eval | i3 | tml | both_live_noans | reader_effect | 428 | 0.0832 | 0.04422 | 0.1228 |
| i8 | eval | i3 | tml | both_live_noans | writer_effect | 428 | 0.0826 | 0.0409 | 0.12663 |
| i8 | eval | i5 | tml | full | reader_effect | 726 | 0.05059 | 0.03149 | 0.06984 |
| i8 | eval | i5 | tml | full | writer_effect | 726 | 0.08606 | 0.06005 | 0.1126 |
| i8 | eval | i5 | tml | both_live | reader_effect | 455 | 0.08559 | 0.05234 | 0.11864 |
| i8 | eval | i5 | tml | both_live | writer_effect | 455 | 0.11521 | 0.07285 | 0.15942 |
| i8 | eval | i5 | tml | both_live_noans | reader_effect | 428 | 0.08719 | 0.04975 | 0.12428 |
| i8 | eval | i5 | tml | both_live_noans | writer_effect | 428 | 0.10278 | 0.05767 | 0.15064 |
| i8 | eval | i3 | dory | full | reader_effect | 726 | 0.02198 | 0.00259 | 0.04158 |
| i8 | eval | i3 | dory | full | writer_effect | 726 | 0.01954 | -0.00223 | 0.04201 |
| i8 | eval | i3 | dory | both_live | reader_effect | 725 | 0.02205 | 0.00262 | 0.04168 |
| i8 | eval | i3 | dory | both_live | writer_effect | 725 | 0.0196 | -0.00222 | 0.04213 |
| i8 | eval | i3 | dory | both_live_noans | reader_effect | 325 | 0.04443 | 0.00983 | 0.08071 |
| i8 | eval | i3 | dory | both_live_noans | writer_effect | 325 | 0.01967 | -0.01685 | 0.05688 |
| i8 | eval | i5 | dory | full | reader_effect | 726 | 0.02062 | 0.00169 | 0.03985 |
| i8 | eval | i5 | dory | full | writer_effect | 726 | 0.01545 | -0.00619 | 0.03729 |
| i8 | eval | i5 | dory | both_live | reader_effect | 725 | 0.02069 | 0.00176 | 0.03996 |
| i8 | eval | i5 | dory | both_live | writer_effect | 725 | 0.01552 | -0.00617 | 0.03738 |
| i8 | eval | i5 | dory | both_live_noans | reader_effect | 325 | 0.04588 | 0.01188 | 0.08079 |
| i8 | eval | i5 | dory | both_live_noans | writer_effect | 325 | 0.02027 | -0.01374 | 0.0554 |


The full-policy writer effect includes early completion and is never read as pure text quality. both_live conditions on survival (selection). both_live_noans additionally removes prefixes with an explicit proposed answer (rule v2); with Dory, almost every both-live prefix states an answer, so that cell is tiny.

Leak flag rates and transitions: `irepair/leak_rates.csv`, `irepair/transitions.csv`, `irepair/gap_curves.csv`.

## Cohorts

Fresh natural: logiqa2 250 (blind 207, deficit 0), arlsat 247 (blind 177, deficit 3), bbh_ld 172 (blind 135, deficit 78), reclor 250 (blind 194, deficit 0). Fresh synthetic: 1600 (1304 blind). Discovery: `manifest/discovery_summary.json`.

## Evidence table

| claim | observation | intervention | alternative explanation | scope |
|---|---|---|---|---|
| deep readers score answers earlier | I-repair reader effect, J1 dlp at early positions | – | early completion, format | discovery / Phase I panels |
| deep-written text is more useful | L1 writer contrast at equal budget | reader swap at 512 | leakage of proposed answers, early finish | fresh natural blind |
| historical state carries information | K1 JS / margin changes | pass-1 KV restore at anchors (L2) | off-distribution edits, conv channel (TML) | fresh synthetic blind |
| generic compression | outcome mix, caps, wrong early exits | – | – | all |


Null and opposite effects are reported as estimated; see the CSVs for every grid.
