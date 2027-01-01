# Phase Q deviations (assembled from deviations_parts/)

## qa

# Lane QA deviations (integration, Q0, Q1, Q2)

- 2027-01-01 12:47 Q0 frozen before any Q outcome (results/phase_q/manifest/q0_manifest.json): O1 ledger f9093b4250e423cf
  verified locally (sha256, manifest at a0cc498, counts 1,200 synthetic / 214 natural; ASDiv 200, SVAMP 5, MAWPS 6,
  BBH LD 3). No blind O2/P outcome file existed at freeze -> Q analyses are confirmatory; natural rows are
  arithmetic-heavy exploratory transfer only.
- Heavy 25% subset = the O1 ledger's frozen outcome-free `sub25` flag (whole bases, ~25% per stratum, shared with O5).
  P5 had not published its own subset at freeze; q0_join will record any mismatch when it does.
- "Cache validated scores, compute only missing cells": Q1 recomputes the O2 pre/mention/down cells on the same runtime
  because it needs per-token log-probs, first-divergence ranks and next-token distributions that O2 does not store;
  O2's cached sums are used as an agreement check (validation_parts/qa.csv, q1_vs_o2_pre_margin_absdiff_median).
- Next-token JS is computed from top-256 lists plus one tail bucket (exact when tails vanish, otherwise a lower bound by
  data processing); tail mass is reported. Entropy is exact on Ouro (full vocabulary), top-256+tail elsewhere.
  First-divergence ranks are exact on Ouro and censored at 1,024 on the servers.
- 2027-01-01 ~16:55 Q1 gate revision: the first Q1 gate required overall greedy agreement >= .99 and blocked TML 1-5 and
  Dory 1 (overall .983-.988: the bf16 MoE prefill/decode near-tie noise floor measured in N1). Adopted Phase O lane C's
  revision (made by lane C before any blind outcome): agreement gated on positions with native top-2 margin >= .1
  (TML .992-.996, Dory 1 .996), overall agreement reported. No outcome of the blocked configurations existed when the
  rule changed (their score tasks wrote nothing). Rerun lanes phaseq_q1r_{tml1..5,dory1} score them.
- prompt_ids_equal is reported, not gated (it is 1.0 with lane C's fixed val_site).
- Synthetic next-unseen probe: lane C's adapter yields a next foil only for arithmetic / boolean downstream steps (600 of
  2,400 synthetic units). Q1 adds `mention_nextcf` for the rest: foil = the paired counterfactual world's next state
  under the same next cue. Dory 2/4 rows written before 16:55 already contain it.
- Tags phaseq_* in script/lanes_oqa.json; group caps q0..q4 in script/lanes_oq.json. script/phase_o.sh validate_lanes
  flags any lanes_o*.json other than lanes_o.json that sets group_caps (already true for lanes_op.json): Phase O
  lane A must whitelist lanes_op.json / lanes_oq.json for `phase_o.sh submit/resume`.
- Q2 states: read-only capture of final normalized states (query and first-divergence positions) and raw per-pass
  loop-end taps through P0's Backend (fp32). Gate: P0 readout_validated where P0 validates (Dory 1/4, Ouro 1/3/4); Dory 2
  and Ouro 2 use the N1 hf_fp32 gate. TML state measures unavailable (no validated TML HF path). Internal-layer
  residual/query/K/V/branch deltas and local sensitivity are NOT implemented in this wave (to be joined from P4 outputs
  by prefix hash); Q2 currently uses output distributions (all models) and final/raw-pass states (Dory, Ouro).
- Concurrent `git pull --autostash` by other agents once dropped lane QA's uncommitted edits to q1_run.py, q1_stats.py
  and lanes_oqa.json (~16:50); they were re-applied and committed. No data was affected.

## qb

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

