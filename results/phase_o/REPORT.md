# Phase O report — 2027-01-01 20:38 EST

Plan: docs/phase-o-intermediate-results.md. Assembled by src/o_report.py from results/phase_o/*_parts (lanes A-D). Status and costs: [STATUS.md](STATUS.md), [costs.csv](costs.csv), [coverage.csv](coverage.csv).

## Six primary tests (two-sided Holm over six; contract: primary_parts/CONTRACT.md)

| test | contrast / measure | n | estimate (pp) [95% CI] | raw p | Holm p | status | verdict |
|---|---|---|---|---|---|---|---|
| O3-tml | S_gain_minus_D_gain(correct-neutral) / p_correct@1024 | 173 | -2.7 [-8.4, +0.4] | 0.44336 | 1.0 | available | not supported (Holm p >= .05; not equivalence) |
| O3-dory | S_gain_minus_D_gain(correct-neutral) / p_correct@1024 | 173 | +26.6 [+2.6, +50.6] | 0.0222 | 0.1332 | available | not supported (Holm p >= .05; not equivalence) |
| O3-ouro | S_gain_minus_D_gain(correct-neutral) / p_correct@1024 | 173 | -1.5 [-26.3, +22.9] | 0.91361 | 1.0 | available | not supported (Holm p >= .05; not equivalence) |
| O4-tml | G_neutral_minus_G_correct / p_success@1024 | 173 | +0.0 [-0.3, +0.4] | 0.93181 | 1.0 | available | not supported (Holm p >= .05; not equivalence) |
| O4-dory | G_neutral_minus_G_correct / p_success@1024 | 173 | -2.8 [-12.5, +5.7] | 0.56114 | 1.0 | available | not supported (Holm p >= .05; not equivalence) |
| O4-ouro | G_neutral_minus_G_correct / p_success@1024 | 99 | -18.9 [-42.2, -1.8] | 0.0492 | 1.0 | interim | untested: interim |

Unavailable, interim, diagnostic, ambiguous and contract-mismatched rows enter Holm as p = 1 (adjustment only). Non-significance is not equivalence. Untested is not negative.

![forest](forest.png)

![budget curves](budget_curves.png)

## Evidence matrix (model x dataset; n per cell)

| test | model | arc | asdiv | bbh_ld | logiqa1 | logiqa2 | mawps | mmlupro | obqa | sciq | svamp |
|---|---|---|---|---|---|---|---|---|---|---|---|
| O0-N2-ouro(cumulative) | ouro | 33 | 30 |  | 30 | 28 |  | 30 | 27 | 31 | 29 |
| O3-dory | dory |  | 159 (-1.9) | 3 (+50.0) |  |  | 6 (-8.3) |  |  |  | 5 (+20.0) |
| O3-ouro | ouro |  | 159 (-7.2) | 3 (+0.0) |  |  | 6 (+8.3) |  |  |  | 5 (-10.0) |
| O3-tml | tml |  | 159 (+0.6) | 3 (+0.0) |  |  | 6 (-16.7) |  |  |  | 5 (+0.0) |
| O4-dory | dory |  | 159 (+0.5) | 3 (-8.3) |  |  | 6 (+12.5) |  |  |  | 5 (-5.0) |
| O4-ouro | ouro |  | 85 (+2.6) | 3 (-25.0) |  |  | 6 (-20.8) |  |  |  | 5 (-20.0) |
| O4-tml | tml |  | 159 (+0.2) | 3 (+0.0) |  |  | 6 (+0.0) |  |  |  | 5 (+0.0) |

## Lane verdicts

<!-- verdict_parts/o0.md -->
### O0

Lane A, 2027-01-01 20:35 EST, INTERIM (15/21 O0 lanes complete; numbers below move as blocks finish). Historical and secondary: BH within lane; never one of the six Phase O primaries. Tables: results/phase_o/o0/.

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

Status 2027-01-01 17:10 EST. Source: results/phase_o/o2/o2_rows.csv (BH within file), o2_depth_curves.pdf, o2_monotonicity.csv, o2_leakage.csv.
- Blind natural: 173 items at every depth. Ouro depth 4 is partial (147 natural, 666 synthetic direct so far; lane running).
- Blind synthetic: 1048 bases x worlds A/B.
- Scoring: native SGLang / vLLM teacher-forced log-probs for TML / Dory, official uncached fp32 forward for Ouro. All validation v2 gates pass (validation_parts/c.csv).

**Natural: ceiling.** The pre-mention direct readout (value + terminator vs foil + terminator) is about 100% on ASDiv at every depth for all models. The depth-1 point estimates below 1.0 (TML .67, Ouro .67) and Dory depth 4 .83 come from the 3 BBH-LD items carrying 50% domain weight. NEXT-state prediction after mention is 100% at every depth. Most NEXT targets are the final answer (next_is_final): 140 of 162 natural items, with 22 non-final. The natural O2 therefore cannot discriminate depths.

**Synthetic (the informative sample).** Win rate of the value over the matched foil, S -> D, 95% CI:

| model | pre, direct likelihood | pre, MC (label order counterbalanced) | mention, NEXT state |
|---|---|---|---|
| TML 1 -> 5 | .839 -> .832 (-0.7 pp, p .43) | .662 -> .814 (**+15.3 pp**, q < .001) | .956 -> 1.000 (+4.4 pp, q < .001) |
| Dory 1 -> 4 | .812 -> .823 (+1.1 pp, p .16) | .670 -> .740 (**+7.0 pp**, q < .001) | .958 -> .983 (+2.5 pp, q .02) |
| Ouro 1 -> 4 | .745 -> .837 (**+8.8 pp**, q < .001) | .584 -> .785 (**+20.2 pp**, q < .001) | .779 -> .994 (**+21.5 pp**, q < .001) |

- Adjacent-depth gains sit mostly in the first step: TML 1 -> 3 MC +14.7 pp, Ouro 1 -> 2 direct +8.5 / MC +11.6 / NEXT +18.1 pp. Mid -> D gains are small: Ouro 3 -> 4 is +0.0 pp direct, +2.1 pp MC (q .005) and +0.4 pp NEXT. TML 3 -> 5 and Dory 2 -> 4 are n.s. on MC.
- Monotonicity violations among win-rate points are few (o2_monotonicity.csv); TML synthetic direct decreases slightly at both steps.
- Recall after mention is about 100% at every depth. It is recall of visible text, never new computation.
- Leakage: 812 synthetic pre-cut direct units were dropped because the value or foil is already visible in the derivation, mostly boolean families. The MC readout keeps them.

### Verdicts

- O2 earlier discriminability: **supported on synthetic items for Ouro** (direct likelihood, MC and NEXT all rise with depth). **Supported in the MC readout only for TML and Dory**, whose direct likelihood is flat across depth. Gains concentrate in the first extra loop; Ouro 3 -> 4 adds little.
- Natural: **uninformative (ceiling)**, not negative. ASDiv anchors are discriminated at every depth.
- This is discriminability only. Per O6, O2 alone does not license a bridge claim, and O3 on the same natural items shows no differential note benefit.

<!-- verdict_parts/o3.md -->
### O3

Status 2027-01-01 17:10 EST. Frozen ledger a0cc498 (sha f9093b4250e423cf). Lane C code and block manifest were committed before any blind outcome. Sources:
- results/phase_o/o3/o3_rows.csv (pre-registered weighting);
- o3_rows_arithmetic.csv (secondary, arithmetic only);
- primary_parts/c.csv, coverage.csv, o3_forest.pdf;
- validation_parts/c.csv, deviations_parts/c.md.

Natural blind coverage:
- TML 1/5 and Dory 1/4: 173/173 items, all 5 arms x 2 seeds x S/D, complete.
- Ouro 1/4: 143/173 complete. Ouro depth-4 block 4 is running, so the Ouro primary is interim.
- Synthetic blind, mid readers (TML 3, Dory 2, Ouro 2/3) and the sub10 4096 extension are queued behind other phases' GPU use. They are not yet run: untested, not negative.

**Ledger limits everything below.** Natural blind = ASDiv 159, MAWPS 6, SVAMP 5, BBH-LD 3 (lane B, transfer_limited). The pre-registered weighting gives the 3-item logic domain 50% weight.

**Primary: (correct - neutral gain at S) - (same at D), P(correct by 1024).** Pre-registered weighting, 95% cluster-bootstrap CI:

| model | n | estimate | 95% CI | p | arithmetic only (n=170 / 140) | drop BBH-LD |
|---|---|---|---|---|---|---|
| TML | 173 | -2.7 pp | [-8.4, 0.4] | .44 | -5.3 pp [-16.7, 0.8], p .45 | -5.3 pp, p .45 |
| Dory | 173 | **+26.6 pp** | [2.6, 50.6] | **.022** | **+3.3 pp [-8.4, 14.9], p .60** | +3.3 pp, p .60 |
| Ouro (interim) | 143 | -1.8 pp | [-26.2, 22.3] | .90 | -3.2 pp [-23.4, 15.6], p .75 | -3.5 pp, p .73 |

- **Dory's nominally significant primary is not robust.** It comes entirely from 3 BBH-LD items (logic-domain interaction +50 pp, n = 3) weighted at 50%. Leaving out that dataset, or restricting to arithmetic, gives +3.3 pp with p = .60. The plan requires consistent cross-domain estimates, and that requirement is not met.
- Token-length sensitivity: restricting to items whose neutral and correct notes differ by at most 25% in the model's tokens gives TML 0.0, Dory +25.1 pp (the same 3 logic items) and Ouro +0.4.

**Arithmetic-only raw P(correct by 1024)** (S clean / neutral / correct / wrong / irrelevant; then D in the same order):

| model | S reader | D reader |
|---|---|---|
| TML | .93 / .93 / .87 / .88 / .87 | .93 / .94 / .93 / .79 / .93 |
| Dory | .59 / .54 / .61 / .44 / .58 | .70 / .66 / .70 / .57 / .63 |
| Ouro | .63 / .71 / .64 / .68 / .65 | .92 / .87 / .84 / .67 / .72 |

- **The correct note does not give shallow readers a detectable gain.** Correct - neutral at S: TML -5.7 pp, Dory +6.7 pp (p .09), Ouro -6.7 pp. At D: -0.3, +3.4 and -3.4 pp.
- TML is at ceiling: about 93% at both depths even at 512 tokens. This leaves no headroom on ASDiv.
- **Wrong notes hurt, and more at the deep reader.** Wrong - neutral at D: TML -14.9 pp (p .002), Dory -9.7 (p .046), Ouro -20.3 (p .002). At S: -4.7, -9.8 and -2.5 pp. D readers also mention the wrong value more often than under the neutral note, relative to S (TML +31 vs +12 pp; Ouro +23 vs -7 pp; pre-registered weighting).
- **Ouro: notes disrupt the deep reader.** Arithmetic correct - clean at D is -8.3 pp (p .027); with logic included it is -37 pp. The failure mode is note echoing: the continuation re-emits "(Verified/Unverified note: ...)" blocks until the cap. This happens for 5-9% of D arithmetic continuations with a note, against 0% clean. So "deep performance did not simply collapse" fails for Ouro. Dory D is stable across arms (about 305/340 correct in every arm). Dory D echo under the correct note is 13%, yet its accuracy holds.
- Budgets: no arithmetic interaction at 512 or 2048. At 256, Dory is -6.8 pp (Dory almost never finishes within 256 tokens) and Ouro -36.5 pp, because neutral notes make Ouro answer earlier at both depths. Failure cost (2048) and note-inclusive budgets are in o3_rows.csv.
- Direct model differences on shared IDs (pre-registered weighting): Dory - TML +29 pp and Dory - Ouro +29 pp. Both come from the same 3 logic items.

### Verdicts

- O3 differential hint dependence (correct result helps shallow more): **not supported** on natural arithmetic for TML, Dory or Ouro (all |I| <= 5.3 pp, p >= .44, n = 170 / 140). Dory's pre-registered p = .022 rests on 3 logic items and fails leave-one-dataset-out. It should be read as fragile, not as evidence. Ouro is interim (block 4 of depth 4 running).
- Ceiling: TML is at ceiling on ASDiv, so its null is weakly informative. Dory and Ouro have headroom (54-71% at S), and their nulls are informative within arithmetic.
- Robust secondary findings: deep readers adopt wrong notes more than shallow readers (all three models). Ouro's deep reader is format-disrupted by any inserted note (note echo). A positive interaction alone could not establish internal reasoning, and there is none to interpret here.
- Untested (queued): synthetic world A, mid -> D readers (including Ouro 3 -> 4), 4096 on sub10.

<!-- verdict_parts/o4.md -->
### O4

Updated 2027-01-01T20:36 by src/o4_stats.py (results/phase_o/o4/). Primary per model (blind, cut 128, budget 1024, note excluded from the budget): G(neutral) - G(correct), G = P(success | D writer) - P(success | S writer) with readers weighted equally. Positive = the correct note narrows the writer gap.

- tml: G(neutral)-G(correct) @1024 = 0.00026 [-0.00288, 0.00367], p=0.93181, n=173 blind IDs (available); asdiv:159;bbh_ld:3;mawps:6;svamp:5
- dory: G(neutral)-G(correct) @1024 = -0.02838 [-0.12534, 0.05716], p=0.56114, n=173 blind IDs (available); asdiv:159;bbh_ld:3;mawps:6;svamp:5
- ouro: G(neutral)-G(correct) @1024 = -0.18864 [-0.42174, -0.01822], p=0.0492, n=99 blind IDs (interim); asdiv:85;bbh_ld:3;mawps:6;svamp:5

Secondary (blind, cut 128, budget 1024, point [95% CI]):

- tml: G_neutral +0.008 [-0.002, +0.023]; G_correct +0.008 [-0.002, +0.022]; G_native_writer +0.000 [-0.005, +0.005]; p_w1_neutral +0.958 [+0.903, +0.994]; p_w1_correct +0.959 [+0.903, +0.995]; p_w5_neutral +0.966 [+0.909, +0.997]; p_w5_correct +0.966 [+0.910, +0.997]; S_writer_gain_correct_minus_neutral +0.001 [-0.002, +0.003]; D_writer_gain_correct_minus_neutral +0.001 [-0.001, +0.002]; delta[both_live, n=38] +0.000 [-0.013, +0.016]; delta[no_candidate_answer, n=30] +0.003 [-0.013, +0.022]; delta[no_prior_anchor, n=12] +0.062 [-0.125, +0.271]; delta[note charged] +0.001 [-0.003, +0.004]; S_writer_gain_correct_minus_neutral@2048 -0.006 [-0.021, +0.002]; D_writer_gain_correct_minus_neutral@2048 +0.001 [-0.001, +0.002]; delta_Gneutral_minus_Gcorrect@2048 -0.007 [-0.021, +0.002]; G_sham[sub20, n=40] +0.003 [+0.000, +0.010]
- dory: G_neutral +0.010 [-0.313, +0.291]; G_correct +0.039 [-0.206, +0.275]; G_native_writer +0.148 [+0.055, +0.245]; p_w1_neutral +0.690 [+0.522, +0.830]; p_w1_correct +0.530 [+0.296, +0.712]; p_w4_neutral +0.700 [+0.461, +0.884]; p_w4_correct +0.569 [+0.425, +0.708]; S_writer_gain_correct_minus_neutral -0.160 [-0.248, -0.078]; D_writer_gain_correct_minus_neutral -0.131 [-0.250, -0.012]; delta[both_live, n=173] -0.028 [-0.125, +0.057]; delta[no_candidate_answer, n=98] -0.049 [-0.166, +0.065]; delta[no_prior_anchor, n=82] +0.073 [-0.024, +0.183]; delta[note charged] -0.029 [-0.126, +0.056]; S_writer_gain_correct_minus_neutral@2048 +0.015 [-0.026, +0.064]; D_writer_gain_correct_minus_neutral@2048 -0.042 [-0.124, +0.002]; delta_Gneutral_minus_Gcorrect@2048 +0.056 [-0.017, +0.143]; G_sham[sub20, n=40] +0.029 [+0.003, +0.058]
- ouro: G_neutral -0.002 [-0.042, +0.038]; G_correct +0.187 [+0.026, +0.425]; G_native_writer +0.553 [+0.460, +0.642]; p_w1_neutral +0.634 [+0.579, +0.685]; p_w1_correct +0.563 [+0.471, +0.646]; p_w4_neutral +0.632 [+0.577, +0.684]; p_w4_correct +0.749 [+0.630, +0.907]; S_writer_gain_correct_minus_neutral -0.071 [-0.167, +0.015]; D_writer_gain_correct_minus_neutral +0.117 [+0.003, +0.275]; delta[both_live, n=99] -0.189 [-0.422, -0.018]; delta[no_candidate_answer, n=97] -0.171 [-0.406, -0.001]; delta[no_prior_anchor, n=49] -0.102 [-0.302, +0.114]; delta[note charged] -0.185 [-0.417, -0.011]; S_writer_gain_correct_minus_neutral@2048 -0.066 [-0.150, -0.000]; D_writer_gain_correct_minus_neutral@2048 +0.075 [-0.089, +0.276]; delta_Gneutral_minus_Gcorrect@2048 -0.141 [-0.297, -0.025]; G_sham[sub20, n=28] -0.106 [-0.144, -0.065]

Coverage and prior-anchor rates: results/phase_o/o4/coverage.csv. Leave-one-out: lodo.csv. Note repetition: note_repetition.csv. Direct model differences on shared IDs: direct_model_diff.csv.

Interpretation rule (plan O4): an attenuation with a positive baseline writer gain and improved S-writer outcomes supports an information intervention, not a full mediation claim.

### Verdicts

- O4-tml: no reliable change; raw p=0.93181 (available; Holm over the six O3/O4 primaries is applied by lane A's report).
- O4-dory: no reliable change; raw p=0.56114 (available; Holm over the six O3/O4 primaries is applied by lane A's report).
- O4-ouro: negative (gap widens); raw p=0.0492 (interim; Holm over the six O3/O4 primaries is applied by lane A's report).

<!-- verdict_parts/o5.md -->
### O5

Updated 2027-01-01T20:37 by src/o5_stats.py (results/phase_o/o5/). Frozen 25% (lane B sub25), readers S/D, seeds 15101/15102, 2048 new tokens; p_correct at 1024 new tokens, readers weighted equally. Canonical prefixes are ledger text (prompted content); the trace set edits naturally generated O4 writer traces and is reported separately. Eligibility funnel: funnel.csv.

- coverage tml nat blind: 48 items, 772 continuations
- coverage tml syn blind: 278 items, 10076 continuations
- coverage tml trace blind: 3 items, 36 continuations
- coverage tml nat dev: 9 items, 144 continuations
- coverage tml syn dev: 35 items, 804 continuations
- coverage dory nat blind: 48 items, 772 continuations
- coverage dory syn blind: 278 items, 13875 continuations
- coverage dory trace blind: 13 items, 236 continuations
- coverage dory nat dev: 9 items, 144 continuations
- coverage dory syn dev: 35 items, 804 continuations
- coverage dory trace dev: 2 items, 48 continuations
- coverage ouro nat blind: 48 items, 1176 continuations
- coverage ouro syn blind: 152 items, 3758 continuations
- coverage ouro nat dev: 9 items, 144 continuations
- coverage ouro syn dev: 35 items, 804 continuations
- coverage ouro trace dev: 6 items, 132 continuations

- tml nat (blind): deleted +0.016 [+0.003, +0.032] n=48; placeholder -0.109 [-0.122, -0.093] n=48; incorrect -0.311 [-0.356, -0.263] n=48; superseded +0.000 [+0.000, +0.000] n=1 (small); deleted_minus_superseded_readers +0.000 [+0.000, +0.000]
- tml syn (blind): deleted -0.016 [-0.039, +0.007] n=278; placeholder -0.036 [-0.058, -0.013] n=278; incorrect -0.229 [-0.258, -0.201] n=213; swap -0.420 [-0.451, -0.391] n=278; superseded -0.029 [-0.053, -0.006] n=278; deleted_minus_superseded_readers +0.013 [-0.013, +0.039]; swap_follow_r1 +0.280 [+0.240, +0.320]; swap_follow_r5 +0.290 [+0.260, +0.320]
- tml trace (blind): deleted +0.000 [+0.000, +0.000] n=3 (small); incorrect -0.083 [-0.250, +0.000] n=3 (small)
- dory nat (blind): deleted -0.189 [-0.237, -0.144] n=48; placeholder -0.032 [-0.080, +0.013] n=48; incorrect -0.194 [-0.234, -0.154] n=48; superseded -0.250 [-0.250, -0.250] n=1 (small); deleted_minus_superseded_readers +0.250 [+0.250, +0.250]
- dory syn (blind): deleted +0.019 [-0.003, +0.041] n=278; placeholder -0.039 [-0.058, -0.018] n=278; incorrect -0.095 [-0.117, -0.073] n=213; swap -0.099 [-0.116, -0.082] n=278; superseded +0.011 [-0.009, +0.031] n=278; deleted_minus_superseded_readers +0.008 [-0.013, +0.029]; swap_follow_r1 +0.026 [+0.016, +0.037]; swap_follow_r4 +0.019 [+0.011, +0.028]
- dory trace (blind): deleted +0.019 [-0.077, +0.115] n=13; incorrect -0.040 [-0.208, +0.121] n=13
- ouro nat (blind): deleted +0.259 [+0.226, +0.292] n=41; placeholder -0.025 [-0.058, +0.007] n=45; incorrect -0.103 [-0.143, -0.061] n=45; superseded +0.250 [+0.250, +0.250] n=1 (small); deleted_minus_superseded_readers +0.000 [+0.000, +0.000]
- ouro syn (blind): deleted -0.023 [-0.081, +0.029] n=64; placeholder -0.089 [-0.145, -0.037] n=63; incorrect -0.167 [-0.218, -0.113] n=47; swap -0.223 [-0.273, -0.172] n=63; superseded -0.026 [-0.086, +0.034] n=63; deleted_minus_superseded_readers -0.001 [-0.053, +0.048]; swap_follow_r1 +0.162 [+0.121, +0.205]; swap_follow_r4 +0.397 [+0.306, +0.485]

### Verdicts

- O5 tml nat: deleting the anchor changes p_correct@1024 by +0.016 (BH q=0.09264); no reliable necessity effect (secondary).
- O5 tml syn: deleting the anchor changes p_correct@1024 by -0.016 (BH q=0.33808); no reliable necessity effect (secondary).
- O5 tml trace: deleting the anchor changes p_correct@1024 by +0.000 (BH q=1.0); no reliable necessity effect (secondary).
- O5 dory nat: deleting the anchor changes p_correct@1024 by -0.189 (BH q=0.00039); necessity supported (secondary).
- O5 dory syn: deleting the anchor changes p_correct@1024 by +0.019 (BH q=0.19195); no reliable necessity effect (secondary).
- O5 dory trace: deleting the anchor changes p_correct@1024 by +0.019 (BH q=1.0); no reliable necessity effect (secondary).
- O5 ouro nat: deleting the anchor changes p_correct@1024 by +0.259 (BH q=0.00039); no reliable necessity effect (secondary).
- O5 ouro syn: deleting the anchor changes p_correct@1024 by -0.023 (BH q=0.66222); no reliable necessity effect (secondary).

## Validation

330 rows in [validation.csv](validation.csv); failing rows:

- all o1_ledger d natural_nonpilot_items = 214 (threshold 1200; validation_parts/b.csv)
- all o1_ledger d natural_blind_items = 173 (threshold 960; validation_parts/b.csv)
- all o1_ledger d natural_transfer_datasets_ge10_blind = 1 (threshold 4; validation_parts/b.csv)
- all o1_ledger d natural_transfer_domains_ge10_blind = 1 (threshold 2; validation_parts/b.csv)
- ouro o4_cont d1 repeat_outcome_agree = 0.75 (threshold 0.8; validation_parts/d.csv)

Deviations: [deviations.md](deviations.md).

