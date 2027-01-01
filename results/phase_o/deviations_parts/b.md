## Lane B (O1 shared ledger) deviations

- 2027-01-01 12:29: the O1 ledger was frozen once (`src/o1_build.py build`; ledger_sha f9093b4250e423cf, code_sha e946b450d7ad966a). No Phase O outcome existed. No model was run for O1. Selection never used any model's correctness, CoT length, confidence or treatment response.
- **Natural shortfall (true deficits, not relabelled).** The target was 1,200 fresh natural items (200 per pool). Realised: **214 non-pilot items (173 blind)**: asdiv 200, svamp 5, mawps 6, bbh_ld 3. Reasons, per `results/phase_o/o1/funnel.csv`:
  - gsm8k test (all 1,319) and math500 (all 500) are historical. Every qid occurs in earlier outputs (`outputs/phase_o/manifest/o1_prior_qids.txt`).
  - olympiadbench (674/674) and bbh_ld (742/750) are historical. BBH LD stems repeat across items, so shared-passage overlap removes them.
  - svamp has 727 historical items (G1 used 400, N used 200) plus number-masked variants of ASDiv.
  - minerva has no reference solutions in the local release.
  - logiqa, reclor, arlsat and logiqa2 are natural-language arguments with no deterministic formalization. Under the rule "no guessing missing reasoning", every such item is ineligible.
  - The multiarith backup is not local. It was not downloaded: public copies carry no equations, so a derivation would have to be searched for.
  - **Natural transfer is therefore LIMITED**: one domain and one dataset have at least 10 blind items (asdiv). The manifest records `transfer_limited: true`. Natural and synthetic samples are never pooled.
- Training splits (gsm8k train, svamp "train", Calc-MAWPS train, reclor train, logiqa train) and historical items appear only in `o1_ledger_exploratory.jsonl`. That file has 755 rows: gsm8k historical 200 and train 200, bbh_ld historical 200, svamp historical 101 and train 25, asdiv historical 16, mawps train 13.
  - SVAMP "train" follows the Phase N convention (ChilleD split = training split), although SVAMP itself is an evaluation set. This is conservative.
- Backups were used in their prespecified order (mawps, multiarith, olympiadbench, minerva; arlsat, bbh_ld, logiqa2). Each backup keeps its own stratum and its own deficit. No pool was filled from another.
- Overlap tests go beyond the plan's list:
  - exact normalized text;
  - number-masked exact text (number-changed variants, the ASDiv/SVAMP/MAWPS family);
  - shared passage (>= 100 chars);
  - word 8-gram Jaccard >= .5 on number-masked text.

  They run against every earlier natural manifest (G-N, exclusion logs `*_overlap.jsonl` excluded), every earlier-used qid, and across O1 pools in frozen order. BBH LD uses prior IDs and exact text only (templated sentences; Phase I precedent).
- Candidate-level natural anchor rules (deterministic; `src/o1_arith.py`, `src/o1_logic.py`):
  - **Arithmetic.** The earliest step of the reference derivation is taken (svamp/mawps equation tree post-order; asdiv formula, including ';'-chains; gsm8k calculator annotations, exploratory only). The step must:
    - be nonfinal, with a dependent later step;
    - have a terminating value that is not the answer and is not visible in the question or the derivation;
    - have a positive value and a non-compound unit;
    - have a plausible foil that is not visible;
    - pass all note checks.

    Values are exact (`fractions.Fraction`).
  - **Units are heuristic** for svamp/mawps/asdiv (`unit_source = np_heuristic`: noun phrase after the operand mention, plus combination rules). Only gsm8k has reference-text units. A unit is a label, not a verified quantity.
  - **Logic.** Sound propagation order, checked by enumerating all permutations: a unique model that matches the gold, and zero models under negation. The anchor position differs from the queried one. The answer must still be undetermined when the anchor is derived.
- The independent second path (`src/o1_audit.py`: Python `ast` over the raw reference, the Calc-MAWPS gadget chain, grounding, unit-in-question, leakage; BBH: token-level re-parse plus brute force) was run as a **pre-selection filter**, not only as a report. 6 of 298 candidates (unsupported: 4 ASDiv "min"/"m" units not in the question, 1 ASDiv, 1 MAWPS value absent from the gadget chain) were excluded before hash selection. Ledger rows are `correct` (198) or `ambiguous` (28: implicit constants such as 60 min/h or 1000 m/km, or an operand mentioned with two nouns). The plan asked for an audit of 200 blinded anchors. All 226 blind-hashed candidates (298 with dev) were audited instead.
  - No human labels exist. The private review queue is `outputs/phase_o/review/o1_review_queue.jsonl`, with a `human_label` field.
- The pilot takes the first 8 dev-hashed eligible items per stratum in hash order (natural stratum = dataset; synthetic = family_length). Pilot rows are excluded from every analysis. Natural pilots are short: asdiv 8, svamp 1, mawps 1, bbh_ld 2.
- Notes: one sentence each, `Note: ...`.
  - correct/wrong are `expr = value unit.` and differ only in the value (wrong uses the foil).
  - neutral is `Note: The problem gives <n> <noun phrase>.` (a visible quantity, preferring non-operands). Fallback: a full declarative question sentence. For logic and synthetic items it is a visible premise or rule line.
  - irrelevant is a true identity with the same operator on numbers absent from the problem (`... in general.`). For logic/synthetic it is a definitional true fact (Phase G FACTS).
  - Length is matched in characters. The max/min ratio is <= 1.5 for 191/200 asdiv and 1,326/1,328 synthetic rows. Tokenizer lengths are reported in `o1/note_tokens.csv`.
  - Swap notes are char-matched but not token-matched (irrelevant note ~25 vs correct ~41 tokens). Lanes C/D must apply their own token-length check.
- The O2 "after one downstream step" cut reveals the final answer for 181/200 asdiv items (`anchor.next_is_final`). ASDiv anchors are mostly the first step of two-step problems.
- Synthetic: 16 cells x 75 (+8 pilot) from the unchanged Phase H generator. The seed range is 1000001 and up. Exclusions cover G2, H, JKL, M7 and N (problem text and trajectories). Every state of both worlds was re-derived by the Phase N independent verifier.
  - The bool family has no equal-length alternative (`locked.alternative = null`): only two values exist.
  - modaff value/foil token lengths differ in 20% of rows for Dory/Ouro (1- vs 2-digit). Use per-token margins or the length-matched subset.
- The pilot is drawn from the dev hash region. The dev-hashed share including the pilot is ~21% (natural 53/226, synthetic 280/1,328). Without the pilot, the dev split is 13.7% of non-pilot rows (synthetic 152/1,200; asdiv 41/200).
- Tokenizer checks (CPU, tokenizers only; `src/o1_tokcheck.py`): for TML, Dory and Ouro, `tokens(o2.pre)` is an exact prefix of `tokens(o2.pre + " " + candidate + terminator)` for every row, for both value and foil. No GPU was needed for O1.
