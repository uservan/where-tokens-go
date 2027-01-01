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
