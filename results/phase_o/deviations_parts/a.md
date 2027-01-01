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
