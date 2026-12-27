# Phase H frozen rules (written 2026-12-26 23:14 EST, before any H2 expansion output exists)

- H2 manifest: outputs/phase_h/manifest/h2_instances.jsonl sha dba05cde9dd977b9 (4,800 + 32 pilot). H6 manifest sha a4e0e355372c89bb.
- Parser: src/h1_parse.py sha256[:16] = 4fa6d899d9f15bde. Developed on H2 wave-1 traces (first 50 per cell, h2_idx < 50, dev + blind,
  seed 8101). While developing it, per-model aggregate coverage on wave 1 was seen.
- Therefore the **primary blind analysis uses blind instances with h2_idx >= 50 only** (never seen during parser
  development); all blind instances (h2_idx < 300) are a reported sensitivity analysis. Wave-1 blind items are
  exploratory.
- Primary outcomes (per model, blind, seed 8101, S vs D, paired correct uncapped runs): (1) D - S explicit intermediate
  coverage (present / eligible; ambiguous steps count as absent, with the ambiguity upper bound reported); (2) S - D
  first-update tokens per aligned update (steps present in both runs; a segment holding several first updates split
  equally). Equal-weight family x length cells, instance average first, cluster bootstrap by base (10,000, seed 417),
  Holm over the four tests.
- Any parser change after this point is logged here with its reason and reported as a deviation.

## Logged change — parser v2 (swap notation), 2026-12-26 23:58 EST

- Reason: the blinded Qwen audit of the frozen v1 sample showed swap recall .50 (precision .96): the judge's evidence
  quotes showed abbreviated notations the v1 parser ignored (`b1=A`, `box2 M`, letter tuples `(A,H,B,G,L)`, name
  tuples in parentheses). Patterns for these notations were added (src/h1_parse.py, "v2" block in m_swap). Other
  families unchanged. All swap accounting rows were recomputed.
- Exposure: the change was made before any primary-sample (blind, h2_idx >= 50) S-vs-D contrast was computed, but
  the per-model swap coverage printed while checking the fix included about 140 TML depth-1 expansion traces
  (S side only). No D-side or contrast value from the primary sample was seen.
- Validation: (a) the first sample re-scored under v2 with v1-strata weights (in-sample for swap: the patterns were
  designed from these judge quotes), and (b) a fresh out-of-sample swap audit (50 dev items not in the first sample,
  stratified by v2 prediction; outputs/phase_h/h1/audit_frozen_swapv2.jsonl) labelled by both judges.
  Parser sha256[:16] v2 = 4c84f969888b8237.
