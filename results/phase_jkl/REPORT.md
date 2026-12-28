# Phases J-L report — 2026-12-28 05:02 EST

Question: do extra loops reduce the explicit cost of reaching a correct answer? Plan: [docs/phase-jkl-experiments.md](../../docs/phase-jkl-experiments.md); preregistration: [manifest/PREREG.md](manifest/PREREG.md); status: [STATUS.md](STATUS.md); deviations: [deviations.md](deviations.md).

**Run state.** Lanes (63: Phase I repair + J-L): 41 completed, 18 queued, 4 running.

## Primary tests (Holm over four; unavailable or untestable = p 1 for the adjustment only)

| test | status | n | estimate | lo | hi | p | p_holm | runtime |
|---|---|---|---|---|---|---|---|---|
| L1-TML | available | 713 | 0.12816 | 0.10313 | 0.15375 | 0.0001 | 0.0004 | serving runtime (validated) |
| L1-Dory | available | 581 | 0.01451 | 0.00368 | 0.02629 | 0.0131 | 0.0393 | serving runtime (validated) |
| L2-TML | unavailable (not yet run) | 0 |  |  |  |  | 1.0 | HF local (J0 gate fail) |
| L2-Dory | unavailable (not yet run) | 0 |  |  |  |  | 1.0 | HF local (J0 gate fail) |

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
| tml | 640 | interaction_success | 713 | -0.00846 | -0.02379 | 0.00717 | 0.27677 | 0.31806 |
| tml | 768 | writer_D_minus_S_success | 713 | 0.14009 | 0.11368 | 0.16728 | 0.0001 | 0.00016 |
| tml | 768 | reader_D_minus_S_success | 713 | 0.03202 | 0.02259 | 0.04185 | 0.0001 | 0.00016 |
| tml | 768 | interaction_success | 713 | -0.00782 | -0.02724 | 0.01159 | 0.42716 | 0.48139 |
| tml | 1024 | writer_D_minus_S_success | 713 | 0.12816 | 0.10313 | 0.15375 | 0.0001 | 0.00016 |
| tml | 1024 | reader_D_minus_S_success | 713 | 0.05832 | 0.04492 | 0.07222 | 0.0001 | 0.00016 |
| tml | 1024 | interaction_success | 713 | -0.01811 | -0.04169 | 0.00552 | 0.13409 | 0.17216 |
| tml | 1024 | writer_D_minus_S_success_both_live_noans | 406 | 0.17867 | 0.13742 | 0.22065 | 0.0001 | 0.00016 |
| tml | 1024 | writer_D_minus_S_success_both_live | 422 | 0.17134 | 0.13258 | 0.2107 | 0.0001 | 0.00016 |
| tml | 1536 | writer_D_minus_S_success | 713 | 0.0922 | 0.07122 | 0.11361 | 0.0001 | 0.00016 |
| tml | 1536 | reader_D_minus_S_success | 713 | 0.07674 | 0.06232 | 0.09145 | 0.0001 | 0.00016 |
| tml | 1536 | interaction_success | 713 | -0.0516 | -0.0785 | -0.02513 | 0.0002 | 0.00032 |
| tml | 2560 | writer_D_minus_S_success | 713 | 0.07362 | 0.05494 | 0.09295 | 0.0001 | 0.00016 |
| tml | 2560 | reader_D_minus_S_success | 713 | 0.09416 | 0.07807 | 0.11008 | 0.0001 | 0.00016 |
| tml | 2560 | interaction_success | 713 | -0.02912 | -0.05067 | -0.00686 | 0.0091 | 0.01305 |
| tml | 4608 | writer_D_minus_S_success | 713 | 0.05703 | 0.04004 | 0.0742 | 0.0001 | 0.00016 |
| tml | 4608 | reader_D_minus_S_success | 713 | 0.09786 | 0.08302 | 0.11318 | 0.0001 | 0.00016 |
| tml | 4608 | interaction_success | 713 | -0.03462 | -0.05496 | -0.01345 | 0.0019 | 0.00284 |
| tml | 4608 | writer_D_minus_S_tokens_to_correct | 713 | -368.86393 | -437.35277 | -302.20682 | 0.0001 | 0.00016 |
| tml | 4608 | reader_D_minus_S_tokens_to_correct | 713 | -335.61796 | -380.1852 | -291.73354 | 0.0001 | 0.00016 |
| dory | 640 | writer_D_minus_S_success | 581 | 0.0062 | 0.00103 | 0.01291 | 0.0479 | 0.06387 |
| dory | 640 | reader_D_minus_S_success | 581 | 0.0 | -0.00207 | 0.00207 | 1.0 | 1.0 |
| dory | 640 | interaction_success | 581 | -0.00413 | -0.01033 | 0.00103 | 0.19998 | 0.24613 |
| dory | 768 | writer_D_minus_S_success | 581 | 0.00681 | -0.00032 | 0.01498 | 0.07349 | 0.09554 |
| dory | 768 | reader_D_minus_S_success | 581 | 0.00455 | -0.0001 | 0.01023 | 0.09349 | 0.12078 |
| dory | 768 | interaction_success | 581 | -0.0029 | -0.01116 | 0.00433 | 0.50295 | 0.55351 |
| dory | 1024 | writer_D_minus_S_success | 581 | 0.01451 | 0.00368 | 0.02629 | 0.0131 | 0.01841 |
| dory | 1024 | reader_D_minus_S_success | 581 | 0.00443 | -0.0018 | 0.01075 | 0.16638 | 0.20848 |
| dory | 1024 | interaction_success | 581 | 0.00512 | -0.00802 | 0.01834 | 0.44176 | 0.49137 |
| dory | 1024 | writer_D_minus_S_success_both_live_noans | 273 | 0.00919 | -0.00268 | 0.02156 | 0.13699 | 0.17481 |
| dory | 1024 | writer_D_minus_S_success_both_live | 581 | 0.01451 | 0.00368 | 0.02629 | 0.0131 | 0.01841 |
| dory | 1536 | writer_D_minus_S_success | 581 | 0.01727 | 0.0062 | 0.02922 | 0.0037 | 0.00546 |
| dory | 1536 | reader_D_minus_S_success | 581 | 0.02016 | 0.01091 | 0.02954 | 0.0001 | 0.00016 |
| dory | 1536 | interaction_success | 581 | 0.0065 | -0.00978 | 0.02219 | 0.41636 | 0.47324 |
| dory | 2560 | writer_D_minus_S_success | 581 | 0.03841 | 0.02299 | 0.05459 | 0.0001 | 0.00016 |
| dory | 2560 | reader_D_minus_S_success | 581 | 0.05358 | 0.0401 | 0.06791 | 0.0001 | 0.00016 |
| dory | 2560 | interaction_success | 581 | 0.01799 | -0.00562 | 0.0418 | 0.14239 | 0.18059 |
| dory | 4608 | writer_D_minus_S_success | 581 | 0.02051 | 0.00566 | 0.03545 | 0.0068 | 0.00982 |
| dory | 4608 | reader_D_minus_S_success | 581 | 0.08729 | 0.07047 | 0.10422 | 0.0001 | 0.00016 |
| dory | 4608 | interaction_success | 581 | -0.01039 | -0.03559 | 0.01537 | 0.42816 | 0.48139 |
| dory | 4608 | writer_D_minus_S_tokens_to_correct | 581 | -89.95071 | -120.81472 | -59.90223 | 0.0001 | 0.00016 |
| dory | 4608 | reader_D_minus_S_tokens_to_correct | 581 | -192.46622 | -225.44564 | -161.95204 | 0.0001 | 0.00016 |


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
| dory | blind | both_live | 581 | 0.01451 | 0.00368 | 0.02629 |
| dory | dev | both_finished | 0 | 0.0 | 0.0 | 0.0 |
| dory | dev | one_finished | 0 | 0.0 | 0.0 | 0.0 |
| dory | dev | both_live | 169 | 0.01541 | 0.00202 | 0.03154 |


Figure: [l1/success_vs_budget.png](l1/success_vs_budget.png)

## L2 historical-state intervention (fresh synthetic)

_no rows yet_


Eligibility:


_no rows yet_

## K1 historical KV replacement (discovery, exploratory)

_no rows yet_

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
