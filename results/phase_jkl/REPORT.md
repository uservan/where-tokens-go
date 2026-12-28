# Phases J-L report — 2026-12-28 00:51 EST

Question: do extra loops reduce the explicit cost of reaching a correct answer? Plan: [docs/phase-jkl-experiments.md](../../docs/phase-jkl-experiments.md); preregistration: [manifest/PREREG.md](manifest/PREREG.md); status: [STATUS.md](STATUS.md); deviations: [deviations.md](deviations.md).

**Run state.** Lanes (50: Phase I repair + J-L): 26 completed, 23 queued, 1 running.

## Primary tests (Holm over four; unavailable or untestable = p 1 for the adjustment only)

| test | status | n | estimate | lo | hi | p | p_holm | runtime |
|---|---|---|---|---|---|---|---|---|
| L1-TML | unavailable (not yet run) | 0 |  |  |  |  | 1.0 | serving runtime (validated) |
| L1-Dory | unavailable (not yet run) | 0 |  |  |  |  | 1.0 | serving runtime (validated) |
| L2-TML | unavailable (not yet run) | 0 |  |  |  |  | 1.0 | HF local (J0 gate pending) |
| L2-Dory | unavailable (not yet run) | 0 |  |  |  |  | 1.0 | HF local (J0 gate pending) |

## J0 validation (per model x depth; reference = serving runtime)

_no rows yet_

## L1 common-reader continuation (blind, switch at 512)

_not yet available_


Decomposition of the writer contrast at budget 1024 (components sum to the total):


_not yet available_


Figure: [l1/success_vs_budget.png](l1/success_vs_budget.png)

## L2 historical-state intervention (fresh synthetic)

_no rows yet_


Eligibility:


_no rows yet_

## K1 historical KV replacement (discovery, exploratory)

_no rows yet_

## J1 token scoring (serving runtime; discovery panel)

_not yet available_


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
