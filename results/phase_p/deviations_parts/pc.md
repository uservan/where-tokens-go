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
