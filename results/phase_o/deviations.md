# Phase O deviations (assembled from deviations_parts; do not edit here)

<!-- deviations_parts/a.md -->
## Lane A deviations (run contract, O0, O6 reporting)

- 2027-01-01 ~12:00 EST, **user decision: keep submitting and replenishing GPU holders continuously and never cancel
  any.** This overrides the plan's "no idle holder replenishment" (Run contract item 2). The dispatcher's standing holder
  queue is left unchanged. Cost accounting stays honest. results/phase_o/costs.csv and STATUS.md report these
  separately:
  - allocated GPU count x wall time for every wtg_i_* holder since outputs/phase_o/manifest/phase_o_start.txt
    (11:49:59), idle time included;
  - active runner GPU-hours per lane and group (nvidia-smi samples), Phase O and non-O;
  - idle = allocated minus all active;
  - worst-case reservations (running holders' remaining walltime, pending holders' full limits, Phase O lanes'
    remaining).

  Idle holders consume the 96 GPU-h first-wave ceiling. At 7 allocated GPUs the ceiling is used up about 13-14 wall
  hours after the start, whatever the GPUs do.
- 2027-01-01 12:10 EST, **user instruction: no ceilings; whenever we have GPUs and runnable work, run it.** The
  coordinator removed every "hold" in script/lanes_oa.json and set every Phase O group cap to 8 in script/lanes_o.json.
  Consequences:
  - The 96 GPU-h ceiling, the >= 50% O2-O4 reserve and the 20 GPU-h O0 Ouro cap are REPORTED, not enforced.
  - The O0 block gate (src/o_status.py --release) is inert; it only ever removed holds.
  - All O0 blocks b1-b4 and s20 run without the planned progressive release. Before this instruction, lane A had
    released b1 (12:03) and, on a worst-case forecast basis, b2 + s20 and b3 (12:07; results/phase_o/o0/releases.md).
    b4 was held at that point: worst case 20.3 > 20 GPU-h.
  - Over-ceiling use is shown in STATUS.md, never hidden.
- 2027-01-01 12:03 EST, O0 pilot. No new GPU pilot was run for depths 1 and 4. The forecast (results/phase_o/o0/forecast.csv)
  uses the measured throughput of the N2 Ouro lanes instead: same code path and item distribution, including their
  64-item excluded pilot. One new 64-item excluded pilot (o0_pilot_ouro3) measures the depth-3 writer, which N2 never
  ran for Ouro. Forecast: total 13.5 GPU-h, worst case 20.3.
- 2027-01-01 12:00 EST, O0 outputs location. N2 private files are read-only, so new Ouro writer and continuation rows go
  to outputs/phase_o/o0/gen/. They use the same record format and keys as N2. The runner (src/o0_ouro.py) skips any key
  present in either place, so no valid N2 pair is regenerated. Analysis reads the union.
- 2027-01-01 12:00 EST, O0 block b0 (repair). The 30 blind IDs with both Ouro writers but an incomplete crossing lack
  only 60 reader-1 x writer-4 continuations. Cause: in N2 block 2 (n2w2_ouro1), the reader-1 lane ran its continuations
  at 00:03, before the depth-4 writers finished at 00:19. The IDs dropped are exactly those whose D writer was live at
  the cut. O0 fills them first. O0 continuation lanes depend on both writer lanes ("after"), and o0_ouro.py refuses to
  run a reader while any writer of its block is missing (exit 4), so this gap cannot recur.
- 2027-01-01 12:15 EST, **interim selection guard.** Inside a running block, IDs whose writers closed before the cut
  become complete first, because they need no continuation. That is the same bias as the N2 gap above. So every O0
  estimate uses only blocks whose O0 lanes all logged 'all done' (results/phase_o/o0/n2_blocks_included.csv). A first
  interim table at 12:13 included partial blocks. It showed an artefactual W3 - W4 = 0 on 16 early-closing s20 IDs. It
  was never committed, and it is superseded.
- O0 Ouro 3 vs 4 design. The plan says "identical readers". We use readers 1 and 4, the same two readers as the N2
  primary, on the frozen sub20 blind IDs (128; 19.7% of 650). So W4 - W3 is directly comparable with W4 - W1 on the
  same IDs. A depth-3 reader was not run; that is untested.
- O0 caps. Writer cap 8192 and continuation cap 4096 are preserved exactly, as in N2, although the primary uses only
  1024 total tokens. This keeps secondary budgets (up to 4608) and the cap statistics comparable.
- Primary contract aliases (results/phase_o/primary_parts/CONTRACT.md). Lanes C and D already emit
  `S_gain_minus_D_gain(correct-neutral)` and `G(neutral)-G(correct)` /
  `p_success@1024 D-writer minus S-writer, readers equal`. These exact strings are accepted as aliases of the canonical
  names. Any other string enters Holm as p = 1 (contract mismatch).
- N5 reconciliation is a status correction only. The estimate is recomputed with the unchanged N5 estimator, and
  results/phase_n is not touched. Phase N's primary.csv still says interim. The corrected status lives in
  results/phase_o/o0/n5_primary_side_by_side.csv.

<!-- deviations_parts/c.md -->
## Lane C (O2, O3) deviations

- 2027-01-01 12:10 (user instruction, relayed by the coordinator): no budget ceilings. Whenever GPUs and runnable work exist, run it. Lane C blind blocks are therefore not held for budget. They are released as soon as the validity gates pass: frozen O1 ledger, lane C analysis code committed before any blind outcome, the 100-site validation and the pilot. The plan's 96 GPU-hour first-wave ceiling and the 10/25/50 budget-gated release no longer bind lane C. Block order, the frozen stable-hash ranks and the "never expand because of significance" rule are kept. Throughput and cost forecasts are still written to results/phase_o/o3/forecast.md, for reporting only.
- 2027-01-01: block boundaries follow results/phase_o/o1/LEDGER_SCHEMA.md (block sizes 10 / 25 / 50 per stratum = ledger ranks [0,10), [10,35), [35,85), then the rest). The 20% and 10% subsets are the ledger's frozen `sub20` / `sub10`, shared with lane D.
- 2027-01-01: O3 "repeat with 4096 on a frozen 10%" is implemented as a continuation of the same sampled path. Each sub10 output capped at 2048 is continued for 2048 more tokens from prompt + prefix + its own 2048 tokens, with a derived seed. Outputs that finished before 2048 carry unchanged. This is cheaper than a fresh 4096 run and keeps the "same paths" property. A fresh resample would not be identical under batched engines anyway.
- 2027-01-01: O2 NEXT-state probe. The ledger has no next-state foil. The competitor is the downstream value recomputed exactly with the foil in place of the anchor value: the state a reader holding the foil would write next. Items where that cannot be computed exactly (logic relations, the value absent from the step's left-hand side, or equality with the true next value) have no NEXT probe. The count is reported. NEXT is scored only at the mention cut, because after the downstream step it is already visible.
- 2027-01-01: the note block is "\n\n(Unverified note: <ledger note>)\n\n". It is byte-identical to lane D's O4 (o4_common.NOTE_WRAP), so ledger notes that begin with "Note:" read "(Unverified note: Note: ...)". It was kept identical across lanes rather than edited.
- 2027-01-01: Ouro runtimes. O2 scoring uses one uncached official forward per sequence, fp32 and B = 1 (the N1-validated HF fp32 path at every depth, including depth 4). O3 generation uses the Phase I / N2 bf16 static-cache continuous-batching sampler (ouro_hf.decode_pool), the path N2 used at depth 4. N1's depth-4 batch gate failure (batch_vs_single lp max .0142 > 1e-2) concerns fp32 edit scoring, and it is carried as a caveat for Ouro depth-4 generation.
- 2027-01-01: BH is applied within each of the O2 and O3 secondary files separately (two lane-C families), not over their union.

<!-- deviations_parts/d.md -->
### Lane D (O4, O5) deviations

- 2027-01-01 12:10 (user-instructed, relayed by the coordinator): no budget ceilings. Lane D blind blocks are NOT put on a budget "hold"; they are released as soon as the frozen ledger, committed analysis code, dev continuation validity (validation_parts/d.csv) and the pilot pass. Throughput and cost forecasts are still recorded (results/phase_o/o4/forecast.md) for reporting. Validity gates are unchanged.
- 2027-01-01 (design, frozen before outcomes) O4 writers are capped at 2048 generated tokens (= the O4 total budget). This is all that is needed to carry closure outcomes (writer closed at or before the cut) and gives the native writer gap at budgets up to 2048 as a descriptive baseline.
- O4 sampler seeds: suffix seeds 15101 / 15102 (as O3); the per-row sampler seed is keyed by item x writer x cut x seed and shared across readers AND note arms (common random numbers). The plan does not fix this detail.
- O4 sham (no-note replay) runs on the ledger's frozen sub20 only (at cuts 128, 256, 512), the same 20% that carries the 256 / 512 repeats. The plan's 15,360 blind-suffix maximum per model is used entirely by the main correct / neutral x 2 writers x 2 readers x 2 seeds design; sham and other cuts are additive.
- O4 note block: identical to lane C's O3 wrapper, "\n\n(Unverified note: <notes.arm>)\n\n", appended as its own token sequence after the first 128 writer reasoning tokens (writer ids reused verbatim; no role reset). The cut can fall inside a word; it is "independent of what was written" as the plan requires.
- O4 prior-anchor coverage, the no-prior-anchor subset and note repetition use a heuristic string match of the ledger anchor value (numeric equality of number tokens; whole-phrase match otherwise). They are descriptive, not solver-verified.
- O4 / O5 Ouro depth 4 generation uses the Phase N2 batched bf16 static-cache sampler (ouro_hf.decode_pool). N1 validated Ouro depth 4 "for B = 1 only" on the fp32 EDIT path (batch lp max .0142 > 1e-2); generation has no edits, and the same sampler produced the accepted N2 Ouro results. Batch-vs-single differences only perturb samples, they do not bias arms (every arm shares the path).
- O5 "neutral placeholder" = the ledger's masked statement (cue + " [MASK]" + terminator). "Deletion of an equally long superseded fact" = deletion of the earlier derivation line whose character length is closest to the anchor statement (ratio within [0.5, 2]; items without one are ineligible for that arm and counted in funnel.csv). Synthetic "incorrect substitution" uses locked.alternative (neither world's midpoint); the paired-world midpoint swap (B midpoint, = ledger foil) is its own arm with world B's gold as the propagated consequence. Fixed bridge: "\nLet me continue.\n".
- O5 natural-trace localization is heuristic: the solver-verified value's first occurrence in an O4 writer's reasoning must sit on a line showing an operand of the anchor expression (that line or the one before), the value must not occur in the question, and no explicit answer proposal may precede it. Logic anchors (non-numeric) are ineligible. The writer's correctness is never used.
