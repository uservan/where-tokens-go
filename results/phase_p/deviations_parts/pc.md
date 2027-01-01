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
