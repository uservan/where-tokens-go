# Phase O report — 2027-01-01 12:21 EST

Plan: docs/phase-o-intermediate-results.md. Assembled by src/o_report.py from results/phase_o/*_parts (lanes A-D). Status and costs: [STATUS.md](STATUS.md), [costs.csv](costs.csv), [coverage.csv](coverage.csv).

## Six primary tests (two-sided Holm over six; contract: primary_parts/CONTRACT.md)

| test | contrast / measure | n | estimate (pp) [95% CI] | raw p | Holm p | status | verdict |
|---|---|---|---|---|---|---|---|
| O3-tml |  /  | 0 |  |  | 1.0 | unavailable (no primary row yet) | untested: unavailable (no primary row yet) |
| O3-dory |  /  | 0 |  |  | 1.0 | unavailable (no primary row yet) | untested: unavailable (no primary row yet) |
| O3-ouro |  /  | 0 |  |  | 1.0 | unavailable (no primary row yet) | untested: unavailable (no primary row yet) |
| O4-tml | G(neutral)-G(correct) / p_success@1024 D-writer minus S-writer, readers equal | 0 |  |  | 1.0 | unavailable (no complete blind items) | untested: unavailable (no complete blind items) |
| O4-dory | G(neutral)-G(correct) / p_success@1024 D-writer minus S-writer, readers equal | 0 |  |  | 1.0 | unavailable (no complete blind items) | untested: unavailable (no complete blind items) |
| O4-ouro | G(neutral)-G(correct) / p_success@1024 D-writer minus S-writer, readers equal | 0 |  |  | 1.0 | unavailable (no complete blind items) | untested: unavailable (no complete blind items) |

Unavailable, interim, diagnostic, ambiguous and contract-mismatched rows enter Holm as p = 1 (adjustment only). Non-significance is not equivalence. Untested is not negative.

![forest](forest.png)

![budget curves](budget_curves.png)

## Evidence matrix (model x dataset; n per cell)

| test | model | arc | asdiv | logiqa1 | logiqa2 | mmlupro | obqa | sciq | svamp |
|---|---|---|---|---|---|---|---|---|---|
| O0-N2-ouro(cumulative) | ouro | 23 | 20 | 22 | 19 | 21 | 17 | 21 | 19 |

## Lane verdicts

<!-- verdict_parts/o0.md -->
### O0

Lane A, 2027-01-01 12:21 EST, INTERIM (4/21 O0 lanes complete; numbers below move as blocks finish). Historical and secondary: BH within lane; never one of the six Phase O primaries. Tables: results/phase_o/o0/.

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
| b1 | 80 | 28 | 52 | 322 (+ writers missing: 2) |
| b2 | 120 | 24 | 96 | 367 (+ writers missing: 83) |
| b3 | 200 | 29 | 171 | 695 (+ writers missing: 155) |
| b4 | 88 | 0 | 88 | 176 (+ writers missing: 176) |
| s20 | 128 | 72 | 56 | 131 (+ writers missing: 31) |

Ouro D − S writer, p_correct@1024 (initial, incremental and cumulative kept apart; the cumulative set contains the initial 132 and is **not** an independent confirmation):

| set | estimate |
|---|---|
| N2 original 132 (as reported in N) | +25.7 [+18.4, +33.4] pp, p 0.0001, n 132 |
| b0 repair only (30 IDs whose D writer was live at the cut) | -19.7 [-24.0, -15.9] pp, p 0.0001, n 30 |
| N2 blocks 1+2 repaired (162; selection-free replacement for the N2 132) | +19.3 [+13.4, +25.3] pp, p 0.0001, n 162 |
| incremental = b0 + b1..b4 (new in O0) | -19.7 [-24.0, -15.9] pp, p 0.0001, n 30 |
| cumulative (up to 650) | +19.3 [+13.4, +25.3] pp, p 0.0001, n 162 |

Decomposition (cumulative, p_correct@1024; component contributions sum to the total):

- both_finished: +1.3 [+0.0, +3.2] pp, p 0.2394, n 162 (IDs in component 38)
- one_finished: +11.5 [+7.4, +15.9] pp, p 0.0001, n 162 (IDs in component 52)
- both_live: +6.5 [+2.4, +10.8] pp, p 0.0026, n 162 (IDs in component 72)
- subset both_live: +16.5 [+7.8, +28.6] pp, p 0.0027, n 72
- subset both_live_no_explicit_answer: +18.6 [+5.5, +31.7] pp, p 0.006, n 54

Per-domain, leave-one-domain/dataset-out, failure and cap tables: n2_per_domain.csv, n2_lodo.csv, n2_failures.csv, n2_caps.csv; budgets 640-4608: n2_budgets.csv and n2_cells.csv.

Frozen 20% (128 sub20 blind IDs), Ouro writer 3 vs 4 with identical readers 1 and 4:

- W3v4: — (no complete crossing yet)
- W1v3: — (no complete crossing yet)
- W1v4: — (no complete crossing yet)

### Verdicts

- N5-ouro: available (all predeclared checks verified by key), null; no Phase N verdict changes.
- N2-ouro +25.7 pp on 132 was inflated by selection: the 30 IDs dropped by the N2 ordering gap go the other way, and the repaired 162 give a smaller (still positive) writer effect. Use the repaired and cumulative estimates, not the 132. (interim: blocks still running)
- Ouro 3 vs 4: see above; if W3−W4 is small while W1−W4 is large, the Ouro writer gap is driven by the weak depth-1 writer rather than by depth in general. (pending)

<!-- verdict_parts/o4.md -->
### O4

Updated 2027-01-01T12:21 by src/o4_stats.py (results/phase_o/o4/). Primary per model (blind, cut 128, budget 1024, note excluded from the budget): G(neutral) - G(correct), G = P(success | D writer) - P(success | S writer) with readers weighted equally. Positive = the correct note narrows the writer gap.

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

Updated 2027-01-01T12:21 by src/o5_stats.py (results/phase_o/o5/). Frozen 25% (lane B sub25), readers S/D, seeds 15101/15102, 2048 new tokens; p_correct at 1024 new tokens, readers weighted equally. Canonical prefixes are ledger text (prompted content); the trace set edits naturally generated O4 writer traces and is reported separately. Eligibility funnel: funnel.csv.



### Verdicts

- O5: untested so far (no blind continuations).

## Validation

33 rows in [validation.csv](validation.csv); failing rows:

- none

Deviations: [deviations.md](deviations.md).

