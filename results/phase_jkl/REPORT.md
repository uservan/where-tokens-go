# Phases J-L report — 2026-12-28 09:08 EST

Question: do extra loops reduce the explicit cost of reaching a correct answer? Plan: [docs/phase-jkl-experiments.md](../../docs/phase-jkl-experiments.md); preregistration: [manifest/PREREG.md](manifest/PREREG.md); status: [STATUS.md](STATUS.md); deviations: [deviations.md](deviations.md).

**Run state.** Lanes (63: Phase I repair + J-L): 47 completed, 8 queued, 8 running.

## Primary tests (Holm over four; unavailable or untestable = p 1 for the adjustment only)

| test | status | n | estimate | lo | hi | p | p_holm | runtime |
|---|---|---|---|---|---|---|---|---|
| L1-TML | available | 713 | 0.12816 | 0.10313 | 0.15375 | 0.0001 | 0.0004 | serving runtime (validated) |
| L1-Dory | available | 713 | 0.01407 | 0.00386 | 0.02472 | 0.0086 | 0.0258 | serving runtime (validated) |
| L2-TML | unavailable (not yet run) | 0 |  |  |  |  | 1.0 | HF local (J0 gate fail) |
| L2-Dory | diagnostic (J0 gate failed on the HF intervention runtime) | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 | HF local (J0 gate fail) |

## J0 validation (per model x depth; reference = serving runtime)

| model | depth | gpu | n_traces | greedy_agreement | lp_err_median | lp_err_p95 | lp_err_max | oneshot_vs_chunk_max | incremental_vs_chunk_max | future_change_max | identity_patch_max | restore_max | gate_pass |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| tml | 1 | NVIDIA H200 | 100 | 0.979209090168608 | 0.0010298232082277536 | 0.15697031021118157 | 6.775791645050049 | 6.822746276855469 | 7.971355438232422 | 0.0 |  | 0.0 | False |
| tml | 5 | NVIDIA H200 | 100 | 0.98358719556895 | 0.0005428456352092326 | 0.13258431553840627 | 5.6657538414001465 | 1.647672176361084 | 9.923904418945312 | 0.0 | 0.0 | 0.0 | False |
| dory | 1 | NVIDIA H200 | 100 | 0.8022924745569574 | 0.05014306306838989 | 2.634014415740964 | 23.753538131713867 | 20.060508728027344 | 43.38538360595703 | 0.0 |  | 0.0 | False |
| dory | 4 | NVIDIA H200 | 100 | 0.806349597568607 | 0.04749472439289093 | 2.548035597801206 | 25.29412841796875 | 20.456979751586914 | 42.87047576904297 | 0.0 | 0.0 | 0.0 | False |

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
| dory | blind | fp_tokens | anchor_minus_control | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | blind | fp_tokens | anchor_minus_identity | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | blind | fp_tokens | control_minus_identity | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | blind | correct | anchor_minus_control | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | blind | correct | anchor_minus_identity | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | blind | correct | control_minus_identity | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | blind | next_update_present | anchor_minus_control | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | blind | next_update_present | anchor_minus_identity | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | blind | next_update_present | control_minus_identity | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | blind | capped | anchor_minus_control | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | blind | capped | anchor_minus_identity | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | blind | capped | control_minus_identity | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | blind | n_wrong | anchor_minus_control | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | blind | n_wrong | anchor_minus_identity | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | blind | n_wrong | control_minus_identity | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | blind | n_suffix | anchor_minus_control | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | blind | n_suffix | anchor_minus_identity | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | blind | n_suffix | control_minus_identity | 68 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | fp_tokens | anchor_minus_control | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | fp_tokens | anchor_minus_identity | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | fp_tokens | control_minus_identity | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | correct | anchor_minus_control | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | correct | anchor_minus_identity | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | correct | control_minus_identity | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | next_update_present | anchor_minus_control | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | next_update_present | anchor_minus_identity | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | next_update_present | control_minus_identity | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | capped | anchor_minus_control | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | capped | anchor_minus_identity | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | capped | control_minus_identity | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | n_wrong | anchor_minus_control | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | n_wrong | anchor_minus_identity | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | n_wrong | control_minus_identity | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | n_suffix | anchor_minus_control | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | n_suffix | anchor_minus_identity | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |
| dory | dev | n_suffix | control_minus_identity | 13 | 0.0 | 0.0 | 0.0 | 1.0 | 1.0 |


Eligibility:


| model | split | eligible | reason | n |
|---|---|---|---|---|
| dory | blind | False | next_update_before_prefix_end | 10 |
| dory | blind | False | no_matched_control | 17 |
| dory | blind | True | ok | 68 |
| dory | dev | False | next_update_before_prefix_end | 1 |
| dory | dev | False | no_matched_control | 2 |
| dory | dev | True | ok | 13 |

## K1 historical KV replacement (discovery, exploratory)

| model | kind | arm | measure | n | estimate | lo | hi | q_bh |
|---|---|---|---|---|---|---|---|---|
| dory | all | adjacent | js_next | 400 | 0.0 | 0.0 | 0.0 | 0.00045 |
| dory | all | adjacent | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | all_past | js_next | 400 | 0.0 | 0.0 | 0.0 | 0.00045 |
| dory | all | all_past | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | identity | js_next | 400 | 0.0 | 0.0 | 0.0 | 0.00045 |
| dory | all | identity | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | last32 | js_next | 400 | 0.0 | 0.0 | 0.0 | 0.00045 |
| dory | all | last32 | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | native_D | js_next | 400 | 0.0 | 0.0 | 0.0 | 0.00045 |
| dory | all | native_D | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | native_S | js_next | 400 | 0.00284 | 0.00225 | 0.00361 | 0.00045 |
| dory | all | native_S | delta_gold_margin_vs_D | 400 | 0.01112 | -0.02199 | 0.04446 | 1.0 |
| dory | all | norm_matched | js_next | 400 | 0.0 | 0.0 | 0.0 | 0.00045 |
| dory | all | norm_matched | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | question_only | js_next | 400 | 0.0 | 0.0 | 0.0 | 0.00045 |
| dory | all | question_only | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | random32 | js_next | 400 | 0.0 | 0.0 | 0.0 | 0.00045 |
| dory | all | random32 | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | reasoning_only | js_next | 400 | 0.0 | 0.0 | 0.0 | 0.00045 |
| dory | all | reasoning_only | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | single_p2 | js_next | 400 | 0.0 | 0.0 | 0.0 | 0.00045 |
| dory | all | single_p2 | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | single_p3 | js_next | 400 | 0.0 | 0.0 | 0.0 | 0.00045 |
| dory | all | single_p3 | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | single_p4 | js_next | 400 | 0.0 | 0.0 | 0.0 | 0.00045 |
| dory | all | single_p4 | delta_gold_margin_vs_D | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | last32-random32 | js_next | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | all_past-norm_matched | js_next | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | all_past-adjacent | js_next | 400 | 0.0 | 0.0 | 0.0 | 1.0 |
| dory | all | all_past-identity | js_next | 400 | 0.0 | 0.0 | 0.0 | 1.0 |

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


_not yet available_


J3 motion x JS quadrants (dev-frozen quartiles, blind positions):


_not yet available_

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
