# Lane QB deviations (Q3, Q4)

- 2027-01-01 (start): Phase P lanes PA/PB/PC and Phase Q lane QA had not landed any file (no src/p0_backend.py,
  src/p1_*.py, results/phase_p/, results/phase_q/, Q1 SCHEMA or QA CONTRACT). Q3 therefore carries its own
  implementation of the P1 mapping (q3_core.cap_history: donor = native pass min(p,k) of the same depth-r history,
  same physical layer and position, read from the untouched original; prelude, coda and the query's own K/V native).
  It will be cross-checked for exact equality against PB's mapping once src/p1_*.py lands; PB's is authoritative.
- Sequences: Q3 uses lane C's O2 `pre` cut (o3_common.o2_branches) on the frozen O1 ledger (f9093b4250e423cf),
  synthetic worlds A and B; history = pre[:-1], current = query token + candidate tokens (candidates never enter
  the cached history). To be aligned with QA's Q0 join when it lands (no change expected: same ledger strings).
- Runtime: Phase N validated fp32 HF paths, B = 1 (Dory 1/2/4, Ouro 1-4). Dev grid + gate lanes are released before
  P0 (diagnostic only, never primary); blind lanes carry a validity hold until PA's P0 validation part passes.
- TML: no TML HF/hook path has passed (Phase N); TML Q3 rows are `unavailable` unless PA validates one.
- Controls subset: QA's Q0 25% subset file when present, else the O1 ledger's frozen `sub25` flag (outcome-free).
- Dory raw pass 3 appears only as a donor k = 3 inside native depth 4 (ladder), never as an endpoint.
- 2027-01-01 17:20: Prompt ids. Q3/Q4 do NOT use p0_backend.Backend.prompt_ids (which omits Ouro's explicit
  "<think>\n" opener). Q3 builds ids as chat template + "<think>\n" for Ouro (nothing for Dory), identical to the
  O2 (o3_backend.OuroEngine), Q1 and P3/P5 (n5_run.prompt_ids) convention; the Q3 gate now asserts equality with
  n5_run.prompt_ids on every gate unit, and the spans task refuses a unit whose id length differs from P3's record.
  Q4 builds prefixes through P5's own code (p3_kv.KV.prompt_ids = n5_run.prompt_ids).
- 2027-01-01 17:20: P0 verdict covers Dory 1/4 and Ouro 1/3/4 only. Q3 native cells at Dory 2 and Ouro 2 rely on the
  Phase N1 HF fp32 validation (readout); intervention cells at r = 2 (M(2,1)) are flagged ok = False and excluded
  from blind statistics (path-1 sensitivity for Dory 2->4 therefore uses only ... M(2,1) unavailable -> R1/H1 for
  2->4 are not reported on blind unless PA extends P0 to depth 2). Primary H/R need only M(4,4), M(4,2) (validated
  intervention at 4) and M(2,2) (readout) for Dory, and M(4,4), M(4,3), M(3,3) for Ouro (all P0-validated).
- 2027-01-01 17:20: Q4 uses P5's items/arms/seeds; P5 does not log per-arm margins or first-step correctness, so Q4
  re-samples only the first 96 tokens of the same seeded streams (same generator seed, same sampler) for the
  first-step label and scores the margin on a separate edited copy (cue + candidate, candidate never generated).
  The immediate-step rule (first non-empty line contains the solver value and not the foil; step labels stripped)
  was frozen before outcomes.
