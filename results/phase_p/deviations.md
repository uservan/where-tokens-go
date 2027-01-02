# Phase P deviations (assembled from deviations_parts; do not edit here)

<!-- deviations_parts/pa.md -->
# Phase P lane PA deviations (timestamped)

- 2027-01-01 12:50 EST: P0 validation reuses the 100 excluded N1 BBH prefixes per model x depth (outputs/phase_n/n1/prefixes, 20 per generated-length bin 32-8192) and their native references (Dory vLLM teacher-forced rep a/b; Ouro official bf16 uncached forward). These items are excluded from every P analysis (N1 BBH panel, disjoint from N3 / O1 items). No new prefixes were generated.
- 2027-01-01 12:50 EST: TML has no validated intervention path (N1: HF port greedy .972; SGLang hooks fail identity / in-batch identity). P0 builds no new TML hook path in this wave: TML is readout-only (native SGLang scoring) and the TML P1/P3 primaries are `unavailable` (p = 1 for Holm) unless an independent path later passes the same P0 gate.
- 2027-01-01 13:15 EST: fair-sharing exception for P0 only: the seven P0 validation lanes (about 0.5-1.5 GPU-h each, the gate for every Phase P lane) run at prio 0, ahead of Phase O prio-1 lanes, chained so that at most 3 run at once. Every later Phase P block uses the paired-block prio rule in script/lanes_op.json (same prio as the paired Phase O block stage; O first at equal prio).
- 2027-01-01 13:15 EST: Phase O's src/o_status.py globs script/lanes_o*.json, so it lists the phasep_ lanes (lanes_op*.json) and the Phase Q lanes (lanes_oq*.json) as Phase O lanes and counts their GPU samples as "active Phase O". Reported to the coordinator; Phase O files were not edited. src/p_status.py separates P, O, Q and earlier phases.
- 2027-01-01 16:55 EST: P0 outcome (all seven lanes complete, 100/100 prefixes each, 0 failures). There are two deviations from the frozen gates, both recorded openly:
  1. **Read-override identity failed its frozen "== 0" gate at every Dory/Ouro depth (max 4e-6 to 2e-5).** The frozen test compared a ONE-token read-override branch with the first token of an EIGHT-token native branch. That is a kernel-shape mismatch, the same fp32 noise as the future-invariance check (which passed at <= 1e-4). It is not evidence of a read-path bug: the CPU fixture shows exact equality at the same length. Post-outcome restructuring: `intervention_validated` now covers the STORAGE edit path and the Q swap (every gate passed). The read-time override gets its own flag, `read_override_validated`, set only after a re-test against a same-length native branch (== 0), plus one-token read vs storage k = 1 (<= 1e-5), on the same 100 prefixes (lanes phasep_p0_readfix_dory / _ouro). The original failing rows stay in validation_parts/pa.csv. P1, P3 and the P2 storage arms use only the storage path. P2 single-call read swaps must wait for `read_override_ok(m, P)`.
  2. **TML native SGLang readout passes the reference gate but fails the frozen strict gates.** Greedy agreement is .9955 / .9977 and the median |lp error| is 3e-5 / 1e-5. The strict gates fail: exact repeat (server nondeterminism; nonzero on 42% / 30% of prefixes, p90 .008, max .035 / .037 nats) and branch-vs-full max (.67 / .31; median .0007 / .0002). `readout_validated` stays False. A separate report-only flag, `readout_reference_gate`, is True. Any TML readout must therefore carry this scoring noise (it is a serving engine without bit-exact repeats). TML primaries are unavailable regardless, because there is no intervention path.
- 2027-01-01 17:00 EST: read-override re-test complete. On 100 prefixes at each of Dory 1/4 and Ouro 1/3/4: identity vs a same-length native branch = 0.0, and one-token read k=1 vs storage k=1 = 0.0. `read_override_validated` = True.
- 2027-01-01 17:05 EST: the Phase P reporter job 4510550 (started 12:54 with the pre-fix script) left stalled autostash rebases at 12:54 and 16:59. Both times another lane's uncommitted edits sat in the autostash until lane PA restored them from the stash (checked file by file: restored only where the working tree still equalled the stash base). A third stall at 16:52:45 came from a process outside lane PA and was restored the same way. 4510550 was cancelled (lane PA's own job). Its afterany successor runs the fixed script, which aborts a failed rebase and so restores the autostash immediately.

<!-- deviations_parts/pb.md -->
# Lane PB deviations (P1, P2; timestamped)

- 2027-01-01 17:05 EST: P1/P2 outcomes use lane PA's p0_backend path. Lane PB's own engine (src/p1_engine.py) was
  built first, against tiny fixtures, while P0 was pending. It now serves as the independent cross-check in the gate
  and as the P2 attention recorder. It is never a second source of outcomes.
- 2027-01-01 17:05 EST: Query convention follows CONTRACT.md: the query is the last cue/probe token, and the cue
  (except its last token) is part of the edited history. The plan's "actual next-token JS" is recorded on a separate
  text prefix (ctx, without the cue/probe) under the same edits, because with the cue in the history the query
  predicts the candidate rather than real text.
- 2027-01-01 17:05 EST: N3 candidates carry the common delimiter "." (Phase N3 scored bare values), per the plan's
  "common delimiter". The no-delimiter margin is reported as a sensitivity.
- 2027-01-01 17:05 EST: Previous-pass-only is defined as the lag-1 map (pass p <- p-1 for every p >= 2), not as "only
  the last pass".
- 2027-01-01 17:05 EST: P2 on N3 uses only the counterfactual mid-step cut of each world, to keep 34 arms affordable.
  P1 on N3 uses every pre-mention cut.
- 2027-01-01 17:05 EST: Alternate-world donors (P2) need the two worlds' histories to have identical token and prompt
  lengths. Units that fail this have alt_ok = False and no alt arms. The swap covers core layers only, at every pass
  including pass 1.
- 2027-01-01 17:05 EST: An extra secondary P2 arm, QK1 (query and history keys from pass 1 at one call), was added
  beyond the plan's list.
- 2027-01-01 17:05 EST: P2 attention mass and output norm come from a pass-through wrapper around transformers' sdpa
  function. It is bitwise pass-through (gate) and matches eager attention weights on fixtures within 1e-4.
- 2027-01-01 17:05 EST: TML P1/P2 are unavailable because no TML intervention path passed N1/P0. The TML convolution
  controls were therefore not run.
- 2027-01-01 17:05 EST: Earlier (about 16:50), PA's read-override identity check failed (2e-5 Dory / 4e-6 Ouro), which
  kept intervention_validated False. Lane PB does not use read overrides. Lane PB still waited for PA's verdict, which
  passed at 16:53 for dory 1/4 and ouro 1/3/4.
- 2027-01-01 17:20 EST: Ouro thinking header (raised by lane PC). Lane PB never calls `p0_backend.Backend.prompt_ids`.
  p1_common.Builder builds O1 prompts as chat template + enc("<think>\n") for Ouro ("" for Dory). This is the O2
  convention (o3_backend.OuroEngine.prompt_ids), asserted token-for-token against o3_common.o2_branches by
  tests/test_p1.py::test_builder_o1_matches_o2 in envs/ouro. N3 prompts follow n3_run exactly: template string +
  "<think>\n", tokenized jointly (test_builder_n3_matches_n3_pieces). Prefill, edits and scoring still go through
  p0_backend (Backend.prefill/branch on these ids).
- 2027-01-01 17:37 EST: Pilot (excluded rows) found identity arms with js_q about 1e-8 while their margins were
  bitwise equal. The cause was float32 round-off in the JS formula (log(exp(lp)) != lp). js() now returns exactly 0
  for identical inputs and otherwise computes in float64 (test_js_identity_exact). The fix landed before any blind
  lane started. Pilot JS fields predate it. Pilot rows are excluded from all analyses.
- 2027-01-01 17:37 EST: Throughput telemetry (gate/pilot): about 0.22 s per arm and about 3.2 s per P1 cut (11 arms +
  native S + actual next-token prefix). Forecast: O1 blind P1 about 2.1 GPU-h per model; N3 P1 about 7.5 GPU-h per
  model (2 shards); P2 about 3x P1 per cut. Telemetry only, no budget hold.

<!-- deviations_parts/pc.md -->
# Phase P lane PC deviations (timestamped)

- 2027-01-01 13:20 EST: Prompt ids. `p0_backend.Backend.prompt_ids` appends `jkl_common.HEADER` (empty for Ouro), while
  the O2 pre cut (o3_backend.OuroEngine / n5_run.prompt_ids) opens the Ouro reasoning block with `<think>\n`. The P
  contract defines the canonical prefix "exactly as the O2 pre cut builds it", so lane PC builds ids with
  n5_run.prompt_ids (identical to O2 for Dory and Ouro) and feeds them to Backend.prefill / branch. Flagged here for
  lane PA / PB (P1 uses the same prefix).
- 2027-01-01 13:20 EST: Baseline salience for control matching is operationalized as the size of the rollback itself
  (relative |K_p - K_1|, |V_p - V_1| of the span on the native cache), not attention mass: it is outcome free, defined
  for every span and directly matches the perturbation magnitude of relevant vs control edits.
- 2027-01-01 13:20 EST: Natural arithmetic: the cue (e.g. `40 + 25 =`) repeats the operands right before the query, so
  the question-side operand mentions are upstream sources and their local effect may be diluted; BBH LD anchors have
  no token-level dependency annotation (ineligible, 5 items); 67 asdiv / mawps items have an operand that is not
  grounded exactly once (ineligible: verified dependencies only).
- 2027-01-01 13:20 EST: Control availability is structural: the state component's controls are the earlier states
  (s of them), so L = 4 cells (s = 1) have at most one control set; recency cannot be matched closely for the state
  component (the parent is always the latest state). Balance (SMD) is reported.
- 2027-01-01 17:00 EST: P0 eligibility. `backend_verdict.json` marks `intervention_validated` false for every
  (model, depth) because one gate fails: `read_identity_max` (the read-time ReadOverride path used only by P2 single-call
  swaps; 4e-6 to 2e-5 instead of exact 0). Every gate of the STORAGE-edit path that P3/P4/P5 use (identity exactly 0,
  restore, mask, slots exact, future invariance, prefix property, edited incremental vs one forward, positive control,
  readout greedy / log-p / branch-vs-full, repeat) passes for Dory 4 and Ouro 4 (and Ouro 3) in
  `validation_parts/pa.csv`. Lane PC therefore gates on those storage gates (`p3_kv.storage_gate`, recorded in every row
  as `pa_gate`) and on its own integrity gate (validation_parts/pc.csv, all pass, exact identity / locality / no
  mutation). The P3 primary status uses this gate; if lane PA's report insists on `intervention_ok`, the rows can be
  re-labelled without rerunning anything.
- 2027-01-01 17:00 EST: Calipers (dev, frozen rule, committed before any blind arm): 155 / 334 Dory and 159 / 334 Ouro
  dev units have no admissible control set under the joint calipers (each covariate's q90 applied jointly). The
  rule was fixed before calibration and is kept; excluded units are counted and reported.
- 2027-01-01 17:30 EST: P5 runs on the canonical pre-mention prefix (prompt + derivation, no cue) only in this wave.
  The natural writer prefix (model's own D trace cut before the first mention) is NOT yet implemented: O4 writers are
  natural-only and come from a different runtime (vLLM / Ouro bf16), and parent spans inside free text need a separate
  verified annotation. Untested, not negative. Global k=1 in P5 rolls back the whole prefix history once (generated
  tokens' own K/V stay native), identical in form to the dependency / control arms; PB's implementation was not yet
  published as a file, so p0_backend.rollback_ops over all prefix positions is used (same EditOps as P1).
- 2027-01-01 17:30 EST: P3 discovery on N3's 400 bases is not run in this wave (replication on the O1 ledger first);
  P4 follows world A only (25 per stratum, lane PA's frozen `p4` flag). All P edits B = 1.
- 2027-01-01 17:30 EST: P4 / P5 runners passed a 1-item pilot smoke on Dory (p4: eager vs sdpa query JS 0.0; p5:
  persistence max |diff| 0.0 on every edited row, fixed-first-token arms matched the native first token). P5
  throughput ~0.09 s / token at B = 1 (Dory): roughly 60+ GPU-h per model for the sub25 blind set (4 shards per model).
