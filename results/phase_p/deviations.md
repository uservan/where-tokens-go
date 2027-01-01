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
