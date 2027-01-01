# Phase O report — 2027-01-01 16:29 EST

Plan: docs/phase-o-intermediate-results.md. Assembled by src/o_report.py from results/phase_o/*_parts (lanes A-D). Status and costs: [STATUS.md](STATUS.md), [costs.csv](costs.csv), [coverage.csv](coverage.csv).

## Six primary tests (two-sided Holm over six; contract: primary_parts/CONTRACT.md)

| test | contrast / measure | n | estimate (pp) [95% CI] | raw p | Holm p | status | verdict |
|---|---|---|---|---|---|---|---|
| O3-tml | S_gain_minus_D_gain(correct-neutral) / p_correct@1024 | 173 | -2.7 [-8.4, +0.4] | 0.44336 | 1.0 | available | not supported (Holm p >= .05; not equivalence) |
| O3-dory | S_gain_minus_D_gain(correct-neutral) / p_correct@1024 | 173 | +26.6 [+2.6, +50.6] | 0.0222 | 0.1332 | available | not supported (Holm p >= .05; not equivalence) |
| O3-ouro | S_gain_minus_D_gain(correct-neutral) / p_correct@1024 | 99 | -1.7 [-26.8, +23.3] | 0.90831 | 1.0 | interim | untested: interim |
| O4-tml | G_neutral_minus_G_correct / p_success@1024 | 0 |  |  | 1.0 | unavailable (no complete blind items) | untested: unavailable (no complete blind items) |
| O4-dory | G_neutral_minus_G_correct / p_success@1024 | 0 |  |  | 1.0 | unavailable (no complete blind items) | untested: unavailable (no complete blind items) |
| O4-ouro | G_neutral_minus_G_correct / p_success@1024 | 0 |  |  | 1.0 | unavailable (no complete blind items) | untested: unavailable (no complete blind items) |

Unavailable, interim, diagnostic, ambiguous and contract-mismatched rows enter Holm as p = 1 (adjustment only). Non-significance is not equivalence. Untested is not negative.

![forest](forest.png)

![budget curves](budget_curves.png)

## Evidence matrix (model x dataset; n per cell)

| test | model | arc | asdiv | bbh_ld | logiqa1 | logiqa2 | mawps | mmlupro | obqa | sciq | svamp |
|---|---|---|---|---|---|---|---|---|---|---|---|
| O0-N2-ouro(cumulative) | ouro | 33 | 30 |  | 30 | 28 |  | 30 | 27 | 31 | 29 |
| O3-dory | dory |  | 159 (-1.9) | 3 (+50.0) |  |  | 6 (-8.3) |  |  |  | 5 (+20.0) |
| O3-ouro | ouro |  | 85 (-8.2) | 3 (+0.0) |  |  | 6 (+8.3) |  |  |  | 5 (-10.0) |
| O3-tml | tml |  | 159 (+0.6) | 3 (+0.0) |  |  | 6 (-16.7) |  |  |  | 5 (+0.0) |

## Lane verdicts

<!-- verdict_parts/o0.md -->
### O0

Lane A, 2027-01-01 16:27 EST, INTERIM (15/21 O0 lanes complete; numbers below move as blocks finish). Historical and secondary: BH within lane; never one of the six Phase O primaries. Tables: results/phase_o/o0/.

**(a) N5 Ouro status.** Phase N marked N5-ouro interim only because the held benchmark lane n5_bench_ouro (superseded by n5_det_ouro; it ran out of memory at B = 32 with the official concatenating cache and feeds no estimator) never logged 'all done'. O0 re-verified every predeclared check directly (n5_checks.csv): 31/31 pass — the 400 expected keys of the frozen cell-interleaved order are all present with no extra or duplicate keys (16 cells x 25), every item has the full 4-arm x 2-seed grid with consistent outcomes, edits hit 32/32 intended sites, identity reproduces the native suffix exactly, every record is fp32 with the packed static cache at layer 23, the det gate (static fp32 vs official cache max |dlogit| 8.7e-4 <= 1e-3) and the packed-vs-B1 gate (0/350 rows fail) pass, and the blind lanes started after the committed freeze. Recomputing with n5_stats reproduces N exactly.

| test | N status | N Holm p | O0 status | O0 Holm p |
|---|---|---|---|---|
| N2-tml | available | 0.0072 | available | 0.0072 |
| N2-dory | available | 0.0045 | available | 0.0045 |
| N2-ouro | available | 0.0006 | available | 0.0006 |
| N5-tml | unavailable (not run: no validated edit path; N1 fails HF bf | 1.0 | unavailable (not run: no validated edit  | 1.0 |
| N5-dory | available | 0.0543 | available | 0.0543 |
| N5-ouro | available | 0.82652 | available (O0: every predeclared check a | 0.82652 |

N5-ouro becomes **available and null**: +12.4 [−17.1, +41.9] suffix tokens, raw p .41, Holm p .83 over the six Phase N primaries (N5-dory's Holm p is .054 either way). The correction changes no Phase N verdict.

**(b) N2 reconstruction.** The N2 blind panel is the 650 natural IDs of n2_common.items('nat') (hash manifest_hashes.json); TML and Dory primaries used all 650. Ouro had writers for 162 blind IDs and the full crossing for 132. The missing 518 were verified by key: 30 IDs (b0) had both writers but lacked 60 reader-1 x writer-4 continuations, because in N2 block 2 the reader-1 lane ran before the depth-4 writers finished (so exactly the IDs whose D writer was still live at the cut fell out); 488 had no Ouro writer.

All three writers on the original common 132 (N2 data, N2 estimator, p_correct@1024, D − S writer):

| model | S/D | D − S | S level | D level |
|---|---|---|---|---|
| tml | 1/5 | -1.3 [-6.6, +2.9] pp, p 0.5762, n 132 | +79.5 | +78.2 |
| dory | 1/4 | +6.1 [+1.4, +11.8] pp, p 0.0216, n 132 | +24.9 | +30.9 |
| ouro | 1/4 | +25.7 [+18.4, +33.4] pp, p 0.0001, n 132 | +39.2 | +65.0 |

The 132 were selected by Ouro's own behaviour (they are easier for TML, whose levels there are near .8), so the cross-model comparison on them is descriptive only.

Ouro top-up (same seeds 14101 / 14102 / 14103, cut 512, writer cap 8192, continuation cap 4096, N2 graders, keys identical to N2; no valid N2 pair regenerated; new rows only under outputs/phase_o/o0/gen):

| block | IDs | complete | pending | known pending keys |
|---|---|---|---|---|
| b0 | 30 | 30 | 0 | 0 |
| b1 | 80 | 76 | 4 | 10 |
| b2 | 120 | 26 | 94 | 469 (+ writers missing: 33) |
| b3 | 200 | 45 | 155 | 958 (+ writers missing: 6) |
| b4 | 88 | 10 | 78 | 431 (+ writers missing: 31) |
| s20 | 128 | 99 | 29 | 62 |

Ouro D − S writer, p_correct@1024 (initial, incremental and cumulative kept apart; the cumulative set contains the initial 132 and is **not** an independent confirmation):

| set | estimate |
|---|---|
| N2 original 132 (as reported in N) | +25.7 [+18.4, +33.4] pp, p 0.0001, n 132 |
| b0 repair only (30 IDs whose D writer was live at the cut) | -19.7 [-24.0, -15.9] pp, p 0.0001, n 30 |
| N2 blocks 1+2 repaired (162; selection-free replacement for the N2 132) | +19.3 [+13.4, +25.3] pp, p 0.0001, n 162 |
| incremental = b0 + b1..b4 (new in O0) | +19.2 [+11.8, +27.0] pp, p 0.0001, n 106 |
| cumulative (up to 650) | +22.5 [+17.3, +27.7] pp, p 0.0001, n 238 |

Decomposition (cumulative, p_correct@1024; component contributions sum to the total):

- both_finished: +1.7 [+0.0, +3.8] pp, p 0.1059, n 238 (IDs in component 66)
- one_finished: +13.2 [+9.7, +16.9] pp, p 0.0001, n 238 (IDs in component 73)
- both_live: +7.6 [+4.0, +11.4] pp, p 0.0002, n 238 (IDs in component 99)
- subset both_live: +18.6 [+10.0, +30.1] pp, p 0.0009, n 99
- subset both_live_no_explicit_answer: +22.0 [+10.2, +34.2] pp, p 0.0003, n 72

Per-domain, leave-one-domain/dataset-out, failure and cap tables: n2_per_domain.csv, n2_lodo.csv, n2_failures.csv, n2_caps.csv; budgets 640-4608: n2_budgets.csv and n2_cells.csv.

Frozen 20% (128 sub20 blind IDs), Ouro writer 3 vs 4 with identical readers 1 and 4:

- W3v4: +6.2 [+0.0, +14.6] pp, p 0.1833, n 34
- W1v3: +16.4 [+6.3, +26.4] pp, p 0.0002, n 34
- W1v4: +22.7 [+11.6, +34.0] pp, p 0.0001, n 34

### Verdicts

- N5-ouro: available (all predeclared checks verified by key), null; no Phase N verdict changes.
- N2-ouro +25.7 pp on 132 was inflated by selection: the 30 IDs dropped by the N2 ordering gap go the other way, and the repaired 162 give a smaller (still positive) writer effect. Use the repaired and cumulative estimates, not the 132. (interim: blocks still running)
- Ouro 3 vs 4: see above; if W3−W4 is small while W1−W4 is large, the Ouro writer gap is driven by the weak depth-1 writer rather than by depth in general. (pending)

<!-- verdict_parts/o1.md -->
### O1

Frozen 2027-01-01 12:29, before any Phase O outcome: `outputs/phase_o/manifest/o1_ledger.jsonl` (private, 1,554 rows), hash manifest `results/phase_o/manifest/o1_manifest.json` (ledger_sha f9093b4250e423cf, code_sha e946b450d7ad966a), schema `results/phase_o/o1/LEDGER_SCHEMA.md`. The O1 step used no model and no GPU.

| set | pilot | dev | blind | target (non-pilot) | deficit |
|---|---|---|---|---|---|
| natural asdiv | 8 | 41 | 159 | 200 | 0 |
| natural svamp | 1 | 0 | 5 | 200 | 195 |
| natural mawps (backup) | 1 | 0 | 6 | 200 | 194 |
| natural bbh_ld (backup) | 2 | 0 | 3 | 200 | 197 |
| natural gsm8k / math500 / logiqa / reclor / olympiadbench / minerva / arlsat / logiqa2 / multiarith | 0 | 0 | 0 | 200 each | 200 each |
| synthetic (4 families x 4 lengths) | 128 | 152 | 1,048 | 1,200 | 0 |

Why the natural pools are short (`o1/funnel.csv`):
- gsm8k test, math500, olympiadbench and bbh_ld are fully or almost fully used in F-N (historical).
- svamp is mostly historical or a number-changed variant of ASDiv.
- The natural-language logic pools have no deterministic formalization, so every item is ineligible rather than guessed.
- minerva has no reference solutions.
- multiarith is not local.

Historical and training-split items with valid anchors (755) are in `o1_ledger_exploratory.jsonl` only.

Anchor validity:
- Every ledger anchor has a deterministic primary verification:
  - exact Fraction re-evaluation of the reference derivation, with dependency on a later step;
  - or, for BBH LD, a unique permutation model in which the negation has zero models;
  - or, for synthetic items, the Phase N independent text simulator.
- An independent second path (Python `ast` over the raw reference, the Calc-MAWPS gadget chain, grounding, unit-in-question and leakage tests) was run on all 298 natural candidates (226 of them blind-hashed):
  - correct 259 (86.9%), ambiguous 33, unsupported 6, leaking 0;
  - the 6 unsupported were excluded;
  - ledger rows: correct 198, ambiguous 28.
- No human review labels exist. The queue is exported privately (`outputs/phase_o/review/o1_review_queue.jsonl`).
- Units for svamp/asdiv/mawps are heuristic labels (`unit_source = np_heuristic`). Values and dependencies are solver-verified.

Notes: every row passes the syntax, unit, plausibility and leakage checks. Character-length ratio <= 1.5 holds for 90% of natural and 99.9% of synthetic rows. Token-length statistics per model are in `o1/note_tokens.csv`: swap notes are not token-matched, and asdiv neutral notes are ~5 tokens shorter.

### Verdicts

- **O1 ledger: frozen and valid for use.** All IDs, splits, pilot, blocks (`rank`) and subsets (`sub10/20/25`) are fixed by stable hashes. No group straddles splits and there are no duplicate IDs. Tests: `PYTHONPATH=src .venv/bin/python tests/test_o1.py` (12 pass, including the ledger checks).
- **Natural transfer is LIMITED.** Only one domain (arithmetic) and one dataset (asdiv, 159 blind items) reach 10 or more blind items; svamp, mawps and bbh_ld hold 5, 6 and 3. The plan's bar is two domains and four datasets. Natural O2-O4 primaries therefore rest on asdiv; this is untested transfer, not negative evidence. Synthetic results must be reported separately and never pooled to hide the natural shortfall.
- Natural two-step dominance: the downstream step is the final step for 181/200 asdiv items. The O2 post-downstream cut therefore reveals the answer for those items.

<!-- verdict_parts/o2.md -->
### O2

Pending: no lane C outcomes yet (O1 ledger not frozen at 2027-01-01 12:23). Code, tests and held lanes are committed (script/lanes_oc.json).

### Verdicts

- O2: untested (not negative).

<!-- verdict_parts/o3.md -->
### O3

Pending: no lane C outcomes yet (O1 ledger not frozen at 2027-01-01 12:23). Code, tests and held lanes are committed (script/lanes_oc.json).

### Verdicts

- O3: untested (not negative).

<!-- verdict_parts/o4.md -->
### O4

Updated 2027-01-01T16:28 by src/o4_stats.py (results/phase_o/o4/). Primary per model (blind, cut 128, budget 1024, note excluded from the budget): G(neutral) - G(correct), G = P(success | D writer) - P(success | S writer) with readers weighted equally. Positive = the correct note narrows the writer gap.

- no complete blind items yet

Secondary (blind, cut 128, budget 1024, point [95% CI]):


Coverage and prior-anchor rates: results/phase_o/o4/coverage.csv. Leave-one-out: lodo.csv. Note repetition: note_repetition.csv. Direct model differences on shared IDs: direct_model_diff.csv.

Interpretation rule (plan O4): an attenuation with a positive baseline writer gain and improved S-writer outcomes supports an information intervention, not a full mediation claim.

### Verdicts

- O4-tml: untested (unavailable (no complete blind items)).
- O4-dory: untested (unavailable (no complete blind items)).
- O4-ouro: untested (unavailable (no complete blind items)).

<!-- verdict_parts/o5.md -->
### O5

Updated 2027-01-01T16:28 by src/o5_stats.py (results/phase_o/o5/). Frozen 25% (lane B sub25), readers S/D, seeds 15101/15102, 2048 new tokens; p_correct at 1024 new tokens, readers weighted equally. Canonical prefixes are ledger text (prompted content); the trace set edits naturally generated O4 writer traces and is reported separately. Eligibility funnel: funnel.csv.

- coverage tml nat dev: 9 items, 144 continuations
- coverage tml syn dev: 35 items, 804 continuations
- coverage dory nat dev: 9 items, 144 continuations
- coverage dory syn dev: 35 items, 804 continuations
- coverage ouro nat dev: 9 items, 144 continuations
- coverage ouro syn dev: 35 items, 804 continuations
- coverage ouro trace dev: 6 items, 132 continuations


### Verdicts

- O5: untested so far (no blind continuations).

## Validation

238 rows in [validation.csv](validation.csv); failing rows:

- all o1_ledger d natural_nonpilot_items = 214 (threshold 1200; validation_parts/b.csv)
- all o1_ledger d natural_blind_items = 173 (threshold 960; validation_parts/b.csv)
- all o1_ledger d natural_transfer_datasets_ge10_blind = 1 (threshold 4; validation_parts/b.csv)
- all o1_ledger d natural_transfer_domains_ge10_blind = 1 (threshold 2; validation_parts/b.csv)

Deviations: [deviations.md](deviations.md).

