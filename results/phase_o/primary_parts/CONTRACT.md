# Phase O primary contract (lane A, frozen 2027-01-01 before any O3/O4 blind outcome)

Source: docs/phase-o-intermediate-results.md (O3, O4, O6). Lane A's report (src/o_report.py) reads
`results/phase_o/primary_parts/<lane>.csv` with the columns
`test, model, contrast, measure, n, estimate, lo, hi, p, status, runtime` and applies **two-sided Holm over exactly the six
tests below** (alpha .05). A row counts only if `test`, `contrast` and `measure` match this file exactly; anything else
(missing, duplicated, mismatched, or status not `available`) enters Holm as **p = 1** (adjustment only; the raw estimate is
still reported). Status values: `available`, `interim ...`, `diagnostic ...`, `unavailable ...`.

S / D = native minimum / maximum depth: TML 1 / 5, Dory 1 / 4, Ouro 1 / 4. Probabilities are in [0, 1]; the report prints pp.
Inference: cluster bootstrap 10,000 draws, seed 417, centered plus-one two-sided p (src/i_boot.py; |effect| < 1e-8 -> p = 1),
resampling passages / base problems within dataset jointly across seeds, readers, arms and worlds; average within item, then
datasets equally within domain, then domains equally.

| test | model | contrast | measure | definition |
|---|---|---|---|---|
| O3-tml | tml | S_gain_minus_D_gain | p_correct@1024 | on fresh natural blind items: [P(correct by 1024 \| correct note) - P(correct by 1024 \| neutral note)] at the S reader minus the same difference at the D reader; seeds 15101/15102 averaged within item. Positive = the correct intermediate result helps the shallow reader more. |
| O3-dory | dory | S_gain_minus_D_gain | p_correct@1024 | same |
| O3-ouro | ouro | S_gain_minus_D_gain | p_correct@1024 | same |
| O4-tml | tml | G_neutral_minus_G_correct | p_success@1024 | on the same fresh natural IDs: S and D writers (seed 15100, no hints) cut at 128 tokens; each prefix x {correct, neutral} note x S/D readers x 2 suffix seeds; G(note) = P(success by 1024 total generated tokens, note excluded \| D writer, note) - P(success \| S writer, note), readers weighted equally; test G(neutral) - G(correct). Rows finished before the cut are carried unchanged through both arms. Positive = supplying the state narrows the writer gap. |
| O4-dory | dory | G_neutral_minus_G_correct | p_success@1024 | same |
| O4-ouro | ouro | G_neutral_minus_G_correct | p_success@1024 | same |

`available` requires: a validated native runtime for that model (Run contract item 4; never a failed TML HF hook path), a
frozen and committed O1 ledger / analysis code before blind outcomes, and every predeclared block of that test complete.
Everything else (O2, synthetic, other cuts, O5, historical O0) is secondary, BH within lane.

Accepted exact aliases (the strings lanes C and D already emit; the budget in `measure` must be 1024):
- O3 contrast: `S_gain_minus_D_gain` or `S_gain_minus_D_gain(correct-neutral)`; measure `p_correct@1024`.
- O4 contrast: `G_neutral_minus_G_correct` or `G(neutral)-G(correct)`; measure `p_success@1024` or
  `p_success@1024 D-writer minus S-writer, readers equal`.

Optional parts the report also assembles when present (same columns plus those named):
- `results/phase_o/evidence_parts/<lane>.csv`: `test, model, dataset, n, estimate, lo, hi, p, status` (model x dataset
  evidence matrix; otherwise the matrix uses the primary rows' `n_by_dataset`).
- `results/phase_o/budget_parts/<lane>.csv`: `test, model, condition, budget, estimate, lo, hi` (budget curves).
