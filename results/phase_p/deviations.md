# Phase P deviations (assembled from deviations_parts; do not edit here)

<!-- deviations_parts/pa.md -->
# Phase P lane PA deviations (timestamped)

- 2027-01-01 12:50 EST: P0 validation reuses the 100 excluded N1 BBH prefixes per model x depth (outputs/phase_n/n1/prefixes, 20 per generated-length bin 32-8192) and their native references (Dory vLLM teacher-forced rep a/b; Ouro official bf16 uncached forward). These items are excluded from every P analysis (N1 BBH panel, disjoint from N3 / O1 items). No new prefixes were generated.
- 2027-01-01 12:50 EST: TML has no validated intervention path (N1: HF port greedy .972; SGLang hooks fail identity / in-batch identity). P0 builds no new TML hook path in this wave: TML is readout-only (native SGLang scoring) and the TML P1/P3 primaries are `unavailable` (p = 1 for Holm) unless an independent path later passes the same P0 gate.
- 2027-01-01 13:15 EST: fair-sharing exception for P0 only: the seven P0 validation lanes (about 0.5-1.5 GPU-h each, the gate for every Phase P lane) run at prio 0, ahead of Phase O prio-1 lanes, chained so that at most 3 run at once. Every later Phase P block uses the paired-block prio rule in script/lanes_op.json (same prio as the paired Phase O block stage; O first at equal prio).
- 2027-01-01 13:15 EST: Phase O's src/o_status.py globs script/lanes_o*.json, so it lists the phasep_ lanes (lanes_op*.json) and the Phase Q lanes (lanes_oq*.json) as Phase O lanes and counts their GPU samples as "active Phase O". Reported to the coordinator; Phase O files were not edited. src/p_status.py separates P, O, Q and earlier phases.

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
