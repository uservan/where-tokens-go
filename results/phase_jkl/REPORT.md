# Phases J-L report — 2026-12-29 05:40 EST

Question: do extra loops reduce the explicit cost of reaching a correct answer? Plan: [docs/phase-jkl-experiments.md](../../docs/phase-jkl-experiments.md); preregistration: [manifest/PREREG.md](manifest/PREREG.md); status: [STATUS.md](STATUS.md); deviations: [deviations.md](deviations.md).

**Run state.** Lanes (71: Phase I repair + J-L): 65 completed, 3 queued, 3 running.

## Primary tests (Holm over four; unavailable or untestable = p 1 for the adjustment only)

| test | status | n | estimate | lo | hi | p | p_holm | runtime |
|---|---|---|---|---|---|---|---|---|
| L1-TML | available | 713 | 0.12816 | 0.10313 | 0.15375 | 0.0001 | 0.0004 | serving runtime (validated) |
| L1-Dory | available | 713 | 0.01407 | 0.00386 | 0.02472 | 0.0086 | 0.0258 | serving runtime (validated) |
| L2-TML | diagnostic (J0 gate failed on the HF intervention runtime) | 385 | -12.98002 | -26.55564 | 0.23905 | 0.05819 | 1.0 | HF local (J0 gate fail) |
| L2-Dory | interim (L2 blind lanes still running; not a final result) | 443 | -1.77736 | -30.1369 | 27.01061 | 0.90381 | 1.0 | HF local (J0 gate pass) |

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
| ouro_fp32 | 1 | NVIDIA H100 NVL | 100 | 0.9959192228421898 | 2.9653427191078663e-05 | 0.029079911112785337 | 0.9538910388946533 | 6.651878356933594e-05 | 8.0108642578125e-05 | 0.0 |  | 0.0 | True |
| ouro_fp32 | 4 | NVIDIA H100 NVL | 100 | 0.9957016872505089 | 3.048282815143466e-05 | 0.03552594780921928 | 1.2941007614135742 | 0.0001856088638305664 | 0.0001277923583984375 | 0.0 | 0.0 | 0.0 | True |
| ouro_fp32 | exit_step_hist | NVIDIA H100 NVL |  |  |  |  |  |  |  |  |  |  |  |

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
| tml | blind | fp_tokens | anchor_minus_control | 385 | -12.98002 | -26.55564 | 0.23905 | 0.05819 | 0.09208 |
| tml | blind | fp_tokens | anchor_minus_identity | 385 | -9.1779 | -21.16255 | 2.64445 | 0.12889 | 0.19134 |
| tml | blind | fp_tokens | control_minus_identity | 385 | 3.80212 | -9.60477 | 17.14527 | 0.58014 | 0.74589 |
| tml | blind | correct | anchor_minus_control | 385 | 0.00279 | -0.00104 | 0.0073 | 0.20238 | 0.29143 |
| tml | blind | correct | anchor_minus_identity | 385 | 0.00231 | -0.00119 | 0.00657 | 0.26297 | 0.36064 |
| tml | blind | correct | control_minus_identity | 385 | -0.00048 | -0.00593 | 0.00466 | 0.86601 | 1.0 |
| tml | blind | next_update_present | anchor_minus_control | 385 | 0.00285 | -0.01032 | 0.01672 | 0.67613 | 0.83216 |
| tml | blind | next_update_present | anchor_minus_identity | 385 | -0.00462 | -0.0181 | 0.00923 | 0.49805 | 0.64612 |
| tml | blind | next_update_present | control_minus_identity | 385 | -0.00747 | -0.01891 | 0.00363 | 0.19098 | 0.28062 |
| tml | blind | capped | anchor_minus_control | 385 | -0.00168 | -0.00582 | 0.00156 | 0.39706 | 0.52941 |
| tml | blind | capped | anchor_minus_identity | 385 | -0.00231 | -0.00657 | 0.00119 | 0.26297 | 0.36064 |
| tml | blind | capped | control_minus_identity | 385 | -0.00064 | -0.00541 | 0.0042 | 0.80892 | 0.94703 |
| tml | blind | n_wrong | anchor_minus_control | 385 | 0.06701 | -0.01511 | 0.15196 | 0.11099 | 0.17003 |
| tml | blind | n_wrong | anchor_minus_identity | 385 | 0.06822 | 0.002 | 0.14257 | 0.05639 | 0.09022 |
| tml | blind | n_wrong | control_minus_identity | 385 | 0.00121 | -0.05645 | 0.06075 | 0.97 | 1.0 |
| tml | blind | n_suffix | anchor_minus_control | 385 | -10.96328 | -23.79002 | 1.86152 | 0.09359 | 0.14649 |
| tml | blind | n_suffix | anchor_minus_identity | 385 | -9.1779 | -21.16255 | 2.64445 | 0.12889 | 0.19134 |
| tml | blind | n_suffix | control_minus_identity | 385 | 1.78538 | -11.04488 | 14.44538 | 0.79032 | 0.93284 |
| tml | dev | fp_tokens | anchor_minus_control | 11 | -39.31818 | -39.31818 | -39.31818 | 0.0001 | 0.00016 |
| tml | dev | fp_tokens | anchor_minus_identity | 11 | -37.45455 | -37.45455 | -37.45455 | 0.0001 | 0.00016 |
| tml | dev | fp_tokens | control_minus_identity | 11 | 1.86364 | 1.86364 | 1.86364 | 0.0001 | 0.00016 |
| tml | dev | correct | anchor_minus_control | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | correct | anchor_minus_identity | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | correct | control_minus_identity | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | next_update_present | anchor_minus_control | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | next_update_present | anchor_minus_identity | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | next_update_present | control_minus_identity | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | capped | anchor_minus_control | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | capped | anchor_minus_identity | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | capped | control_minus_identity | 11 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| tml | dev | n_wrong | anchor_minus_control | 11 | -0.04545 | -0.04545 | -0.04545 | 0.0001 | 0.00016 |
| tml | dev | n_wrong | anchor_minus_identity | 11 | 0.04545 | 0.04545 | 0.04545 | 0.0001 | 0.00016 |
| tml | dev | n_wrong | control_minus_identity | 11 | 0.09091 | 0.09091 | 0.09091 | 0.0001 | 0.00016 |
| tml | dev | n_suffix | anchor_minus_control | 11 | -39.31818 | -39.31818 | -39.31818 | 0.0001 | 0.00016 |
| tml | dev | n_suffix | anchor_minus_identity | 11 | -37.45455 | -37.45455 | -37.45455 | 0.0001 | 0.00016 |
| tml | dev | n_suffix | control_minus_identity | 11 | 1.86364 | 1.86364 | 1.86364 | 0.0001 | 0.00016 |
| dory | blind | fp_tokens | anchor_minus_control | 443 | -1.77736 | -30.1369 | 27.01061 | 0.90381 | 1.0 |
| dory | blind | fp_tokens | anchor_minus_identity | 443 | 3.56799 | -21.95535 | 28.30312 | 0.78482 | 0.93284 |
| dory | blind | fp_tokens | control_minus_identity | 443 | 5.34535 | -24.05389 | 35.97863 | 0.71423 | 0.86428 |
| dory | blind | correct | anchor_minus_control | 443 | 0.00932 | -0.02703 | 0.04568 | 0.62274 | 0.77978 |
| dory | blind | correct | anchor_minus_identity | 443 | -0.01543 | -0.05105 | 0.02042 | 0.40446 | 0.53433 |
| dory | blind | correct | control_minus_identity | 443 | -0.02475 | -0.06603 | 0.01616 | 0.23588 | 0.32977 |
| dory | blind | next_update_present | anchor_minus_control | 443 | 0.00498 | -0.00799 | 0.01759 | 0.45065 | 0.58994 |
| dory | blind | next_update_present | anchor_minus_identity | 443 | 0.00604 | -0.00592 | 0.01849 | 0.33077 | 0.44515 |
| dory | blind | next_update_present | control_minus_identity | 443 | 0.00105 | -0.01141 | 0.01407 | 0.86951 | 1.0 |
| dory | blind | capped | anchor_minus_control | 443 | -0.00729 | -0.04376 | 0.02904 | 0.70323 | 0.85818 |
| dory | blind | capped | anchor_minus_identity | 443 | 0.01819 | -0.01795 | 0.05411 | 0.32537 | 0.44201 |
| dory | blind | capped | control_minus_identity | 443 | 0.02548 | -0.01558 | 0.06743 | 0.22668 | 0.32319 |
| dory | blind | n_wrong | anchor_minus_control | 443 | 0.132 | -0.02736 | 0.29596 | 0.11279 | 0.17097 |
| dory | blind | n_wrong | anchor_minus_identity | 443 | 0.0268 | -0.14921 | 0.20608 | 0.77582 | 0.93098 |
| dory | blind | n_wrong | control_minus_identity | 443 | -0.1052 | -0.27049 | 0.05466 | 0.20048 | 0.29143 |
| dory | blind | n_suffix | anchor_minus_control | 443 | -0.20599 | -28.51453 | 28.93174 | 0.9872 | 1.0 |
| dory | blind | n_suffix | anchor_minus_identity | 443 | 6.70233 | -19.00598 | 31.60501 | 0.60904 | 0.77612 |
| dory | blind | n_suffix | control_minus_identity | 443 | 6.90832 | -22.4968 | 37.64866 | 0.63454 | 0.7877 |
| dory | dev | fp_tokens | anchor_minus_control | 13 | -76.69231 | -76.69231 | -76.69231 | 0.0001 | 0.00016 |
| dory | dev | fp_tokens | anchor_minus_identity | 13 | -117.61538 | -117.61538 | -117.61538 | 0.0001 | 0.00016 |
| dory | dev | fp_tokens | control_minus_identity | 13 | -40.92308 | -40.92308 | -40.92308 | 0.0001 | 0.00016 |
| dory | dev | correct | anchor_minus_control | 13 | -0.03846 | -0.03846 | -0.03846 | 0.0001 | 0.00016 |
| dory | dev | correct | anchor_minus_identity | 13 | -0.03846 | -0.03846 | -0.03846 | 0.0001 | 0.00016 |
| dory | dev | correct | control_minus_identity | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |

(12 more rows in `l2/effects.csv`)


Eligibility:


| model | split | eligible | reason | n |
|---|---|---|---|---|
| tml | blind | False | next_update_before_prefix_end | 23 |
| tml | blind | False | no_eligible_update | 24 |
| tml | blind | False | no_matched_control | 156 |
| tml | blind | True | ok | 385 |
| tml | dev | False | no_eligible_update | 1 |
| tml | dev | False | no_matched_control | 4 |
| tml | dev | True | ok | 11 |
| dory | blind | False | anchor_unmapped | 4 |
| dory | blind | False | next_update_before_prefix_end | 68 |
| dory | blind | False | no_eligible_update | 8 |
| dory | blind | False | no_matched_control | 124 |
| dory | blind | True | ok | 443 |
| dory | dev | False | next_update_before_prefix_end | 1 |
| dory | dev | False | no_matched_control | 2 |
| dory | dev | True | ok | 13 |

## K1 historical KV replacement (discovery, exploratory)

| model | kind | arm | measure | n | estimate | lo | hi | q_bh |
|---|---|---|---|---|---|---|---|---|
| tml | all | adjacent | js_next | 400 | 0.0004 | 0.00029 | 0.00053 | 0.00032 |
| tml | all | adjacent | delta_gold_margin_vs_D | 400 | 0.00862 | -0.05675 | 0.07428 | 0.95964 |
| tml | all | all_past | js_next | 400 | 0.00635 | 0.00491 | 0.00792 | 0.00032 |
| tml | all | all_past | delta_gold_margin_vs_D | 400 | -0.46209 | -0.64635 | -0.27941 | 0.00032 |
| tml | all | all_past+conv | js_next | 400 | 0.00678 | 0.00527 | 0.00837 | 0.00032 |
| tml | all | all_past+conv | delta_gold_margin_vs_D | 400 | -0.4499 | -0.63561 | -0.26468 | 0.00032 |
| tml | all | identity | js_next | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| tml | all | identity | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| tml | all | last32 | js_next | 400 | 0.00416 | 0.00303 | 0.00546 | 0.00032 |
| tml | all | last32 | delta_gold_margin_vs_D | 400 | -0.10157 | -0.18887 | -0.01797 | 0.04066 |
| tml | all | last32+conv | js_next | 400 | 0.00463 | 0.00353 | 0.00586 | 0.00032 |
| tml | all | last32+conv | delta_gold_margin_vs_D | 400 | -0.1165 | -0.20121 | -0.03511 | 0.01211 |
| tml | all | native_D | js_next | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| tml | all | native_D | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| tml | all | native_S | js_next | 400 | 0.01017 | 0.00787 | 0.01273 | 0.00032 |
| tml | all | native_S | delta_gold_margin_vs_D | 400 | -0.77744 | -1.00699 | -0.54593 | 0.00032 |
| tml | all | norm_matched | js_next | 400 | 0.00821 | 0.00611 | 0.01052 | 0.00032 |
| tml | all | norm_matched | delta_gold_margin_vs_D | 400 | -0.45451 | -0.67336 | -0.24417 | 0.00032 |
| tml | all | question_only | js_next | 400 | 0.00026 | 0.00018 | 0.00035 | 0.00032 |
| tml | all | question_only | delta_gold_margin_vs_D | 400 | -0.22291 | -0.34523 | -0.10222 | 0.0011 |
| tml | all | random32 | js_next | 400 | 7e-05 | 4e-05 | 0.00011 | 0.0011 |
| tml | all | random32 | delta_gold_margin_vs_D | 400 | -0.04073 | -0.09403 | 0.01029 | 0.19753 |
| tml | all | reasoning_only | js_next | 400 | 0.00614 | 0.00467 | 0.00778 | 0.00032 |
| tml | all | reasoning_only | delta_gold_margin_vs_D | 400 | -0.29718 | -0.44017 | -0.15815 | 0.00032 |
| tml | all | single_p2 | js_next | 400 | 0.00019 | 0.00013 | 0.00025 | 0.00032 |
| tml | all | single_p2 | delta_gold_margin_vs_D | 400 | -0.02298 | -0.09304 | 0.04177 | 0.6602 |
| tml | all | single_p3 | js_next | 400 | 0.00038 | 0.00029 | 0.00049 | 0.00032 |
| tml | all | single_p3 | delta_gold_margin_vs_D | 400 | -0.09157 | -0.1658 | -0.02401 | 0.02451 |
| tml | all | single_p4 | js_next | 400 | 0.00056 | 0.00044 | 0.00068 | 0.00032 |
| tml | all | single_p4 | delta_gold_margin_vs_D | 400 | -0.10418 | -0.19566 | -0.01803 | 0.04042 |
| tml | all | single_p5 | js_next | 400 | 0.00178 | 0.0013 | 0.00238 | 0.00032 |
| tml | all | single_p5 | delta_gold_margin_vs_D | 400 | -0.25482 | -0.34925 | -0.16113 | 0.00032 |
| tml | all | last32-random32 | js_next | 400 | 0.00409 | 0.00297 | 0.00538 | 0.00032 |
| tml | all | all_past-norm_matched | js_next | 400 | -0.00185 | -0.00403 | 0.00027 | 0.14184 |
| tml | all | all_past-adjacent | js_next | 400 | 0.00595 | 0.00459 | 0.00744 | 0.00032 |
| tml | all | all_past-identity | js_next | 400 | 0.00635 | 0.00491 | 0.00792 | 0.00032 |
| dory | all | adjacent | js_next | 399 | 0.00025 | 0.00017 | 0.00034 | 0.00032 |
| dory | all | adjacent | delta_gold_margin_vs_D | 400 | -0.01905 | -0.03563 | -0.00256 | 0.04361 |
| dory | all | all_past | js_next | 399 | 0.00871 | 0.00671 | 0.01096 | 0.00032 |
| dory | all | all_past | delta_gold_margin_vs_D | 400 | -0.27812 | -0.38336 | -0.18097 | 0.00032 |
| dory | all | identity | js_next | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | identity | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | last32 | js_next | 399 | 0.00665 | 0.00478 | 0.00889 | 0.00032 |
| dory | all | last32 | delta_gold_margin_vs_D | 400 | 0.08061 | 0.03351 | 0.12281 | 0.00204 |
| dory | all | native_D | js_next | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | native_D | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | native_S | js_next | 399 | 0.01076 | 0.0085 | 0.01326 | 0.00032 |
| dory | all | native_S | delta_gold_margin_vs_D | 400 | -0.48514 | -0.60951 | -0.36818 | 0.00032 |
| dory | all | norm_matched | js_next | 399 | 0.01481 | 0.01143 | 0.01862 | 0.00032 |
| dory | all | norm_matched | delta_gold_margin_vs_D | 400 | 0.01762 | -0.21954 | 0.25467 | 1.0 |
| dory | all | question_only | js_next | 399 | 0.00015 | 8e-05 | 0.00024 | 0.00229 |
| dory | all | question_only | delta_gold_margin_vs_D | 400 | -0.01027 | -0.05103 | 0.02969 | 0.77696 |
| dory | all | random32 | js_next | 399 | 2e-05 | 2e-05 | 4e-05 | 0.00059 |
| dory | all | random32 | delta_gold_margin_vs_D | 400 | -0.00786 | -0.01935 | 0.00404 | 0.28467 |
| dory | all | reasoning_only | js_next | 399 | 0.0086 | 0.0065 | 0.01102 | 0.00032 |
| dory | all | reasoning_only | delta_gold_margin_vs_D | 400 | -0.30729 | -0.40416 | -0.21907 | 0.00032 |
| dory | all | single_p2 | js_next | 399 | 1e-05 | 0.0 | 1e-05 | 0.00579 |
| dory | all | single_p2 | delta_gold_margin_vs_D | 400 | 0.00121 | -0.00088 | 0.00307 | 0.33257 |
| dory | all | single_p3 | js_next | 399 | 0.00018 | 0.00011 | 0.00028 | 0.00059 |
| dory | all | single_p3 | delta_gold_margin_vs_D | 400 | 0.02459 | 0.01606 | 0.03331 | 0.00032 |

(36 more rows in `k1/effects.csv`)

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
| dory | final_cosdist_SD | equal_writer | 1769 | 0.02619 | 0.02603 | 0.02635 | pass |
| dory | flip_rate_hf | equal_writer | 1769 | 0.06457 | 0.06398 | 0.06515 | pass |
| dory | js_share_top10 | equal_writer | 1769 | 0.70378 | 0.70147 | 0.70604 | pass |
| dory | mean_abs_dlp_hf | equal_writer | 1769 | 0.10154 | 0.10057 | 0.10249 | pass |
| dory | mean_cosdist_p12 | equal_writer | 1769 | 0.0005 | 0.0005 | 0.0005 | pass |
| dory | mean_cosdist_p23 | equal_writer | 1769 | 0.00013 | 0.00013 | 0.00013 | pass |
| dory | mean_cosdist_p34 | equal_writer | 1769 | 7e-05 | 7e-05 | 7e-05 | pass |
| dory | mean_dent | equal_writer | 1769 | -0.02038 | -0.02074 | -0.02003 | pass |
| dory | mean_dstop | equal_writer | 1769 | -1e-05 | -1e-05 | -0.0 | pass |
| dory | mean_js | equal_writer | 1769 | 0.01069 | 0.01056 | 0.01082 | pass |
| dory | mean_net_over_path | equal_writer | 1769 | 0.77507 | 0.77436 | 0.77579 | pass |
| dory | mean_path | equal_writer | 1769 | 0.18463 | 0.1838 | 0.18549 | pass |
| dory | mean_rell2_p12 | equal_writer | 1769 | 0.02963 | 0.02952 | 0.02974 | pass |
| dory | mean_rell2_p23 | equal_writer | 1769 | 0.01112 | 0.01106 | 0.01118 | pass |
| dory | mean_rell2_p34 | equal_writer | 1769 | 0.00669 | 0.00664 | 0.00673 | pass |
| dory | spearman_js_motion | equal_writer | 1769 | -0.15454 | -0.15771 | -0.1514 | pass |
| dory | top10_overlap | equal_writer | 1769 | 0.03663 | 0.03559 | 0.03765 | pass |
| dory | top10_overlap_expected | equal_writer | 1769 | 0.09979 | 0.09978 | 0.0998 | pass |
| ouro | final_cosdist_SD | equal_writer | 670 | 0.27789 | 0.27599 | 0.27974 | pass |
| ouro | flip_rate_hf | equal_writer | 670 | 0.08858 | 0.08635 | 0.0908 | pass |
| ouro | js_share_top10 | equal_writer | 670 | 0.74261 | 0.73606 | 0.74924 | pass |
| ouro | mean_abs_dlp_hf | equal_writer | 670 | 0.25015 | 0.24346 | 0.25709 | pass |
| ouro | mean_cosdist_p12 | equal_writer | 670 | 0.14292 | 0.14202 | 0.14382 | pass |
| ouro | mean_cosdist_p23 | equal_writer | 670 | 0.05572 | 0.05502 | 0.05643 | pass |
| ouro | mean_cosdist_p34 | equal_writer | 670 | 0.01716 | 0.01694 | 0.01739 | pass |
| ouro | mean_dent | equal_writer | 670 | -0.4801 | -0.49783 | -0.46295 | pass |
| ouro | mean_dstop | equal_writer | 670 | 3e-05 | 2e-05 | 4e-05 | pass |
| ouro | mean_js | equal_writer | 670 | 0.04293 | 0.04168 | 0.0442 | pass |
| ouro | mean_net_over_path | equal_writer | 670 | 0.7492 | 0.74775 | 0.75063 | pass |
| ouro | mean_path | equal_writer | 670 | 44.63127 | 44.4249 | 44.83564 | pass |
| ouro | mean_rell2_p12 | equal_writer | 670 | 0.57949 | 0.57609 | 0.58294 | pass |
| ouro | mean_rell2_p23 | equal_writer | 670 | 0.32168 | 0.31963 | 0.32374 | pass |
| ouro | mean_rell2_p34 | equal_writer | 670 | 0.16859 | 0.16745 | 0.1697 | pass |
| ouro | spearman_js_motion | equal_writer | 670 | -0.20814 | -0.21733 | -0.19893 | pass |
| ouro | top10_overlap | equal_writer | 670 | 0.06402 | 0.06101 | 0.06716 | pass |
| ouro | top10_overlap_expected | equal_writer | 670 | 0.09972 | 0.09969 | 0.09974 | pass |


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
| ouro | highMotion_highJS | 198385 | 0.0352 | 0.7125 | 536 |
| ouro | highMotion_lowJS | 401203 | 0.0712 | 0.0 | 536 |
| ouro | lowMotion_highJS | 424196 | 0.0753 | 0.577 | 536 |
| ouro | lowMotion_lowJS | 352247 | 0.0625 | 0.0 | 536 |
| ouro | middle | 4255773 | 0.7557 | 0.1197 | 536 |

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
