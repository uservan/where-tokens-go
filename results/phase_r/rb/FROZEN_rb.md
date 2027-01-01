# Phase R lane RB (R3-R6): frozen definitions

Frozen 2027-01-01 (about 14:00 EST), before any R3-R6 contrast was computed on real data. At freeze time none of the
inputs existed: Q1 0 rows, Q2 0 state rows, Q3 grid and spans 0 rows, P3 / P4 0 run rows, and P0 intervention
gates not passed for any backend. Code: `src/rb_common.py`, `src/r3_stats.py`, `src/r4_stats.py`, `src/r5_stats.py`,
`src/r5_run.py`, `src/r6_stats.py`, `src/rb_report.py`. Tests: `tests/test_r3.py` through `tests/test_r6.py`. Dev-frozen
thresholds are written once to `results/phase_r/rb/frozen_dev.json` the first time dev data exist, and never recomputed.

## Shared
- Units and sites: Q1's pre-mention query sites (O1 ledger f9093b4250e423cf). These are the exact prefixes, candidates
  and terminators of O2. The unit is (item, world) and the bootstrap cluster is the base. Synthetic and natural data are
  never pooled. Blind is the main split; dev is reported separately.
- Correctness uses lane RA's frozen rule (`src/r_common.py`). A unit is correct when m > TIE_EPS (1e-8), where
  m = log p(value+term) - log p(foil+term) over the full strings. A tie is |m| <= 1e-8. CC/CW/WC/WW groups exclude pairs
  that contain a tie; tie counts are reported. Sensitivities: `ge0` (ties count as correct) and `q1` (m > 0, no band).
  If lane RA publishes per-unit labels, RB cross-checks its own labels against them (validation row).
- Intervals are adjacent native depths that pass their gates: TML 1-5 only where native depths are validated, Dory
  1/2/4, Ouro 1-4. Dory 2->4 is one observed interval. Per-added-pass slopes (the interval value divided by b - a)
  are always labelled. Early means the first observed interval and late means the final one.
- Statistics: i_boot.Joint (10,000 draws, seed 417), worlds averaged within base, equal weight per family x length
  stratum, centered two-sided plus-one p. All differences are taken on one draw matrix. Ratios of sums take the
  numerator and denominator from the same draws. BH is applied across model x endpoint within lane RB
  (`results/phase_r/primary_parts/rb.csv`). There is no Holm correction. No analysis stops on p-values.

## R3
js = next-token JS between depths a and b at the query (top-256 plus a tail bucket, which makes it a lower bound).
motion = cosine distance between z_a and z_b. rel_l2 = ||z_b - z_a|| / ||z_a||. upd_pp = ||z_b - z_a|| / (b - a).
upd_ratio_sum = sum upd_pp(interval) / sum upd_pp(previous interval), taken over units that have both. The next-state
margin is m_b. Groups: transition (CC/CW/WC/WW); trajectory on common-ID units (persistent correct, persistent wrong or
mixed); start state at a, classed as low entropy when H_a <= the dev q25 for that model x kind x interval
(confident_wrong, low_entropy_correct, correct_other, wrong_other). Endpoints: JS for WC - WW on the final interval
(`R3-trans`), and late - early upd_pp over all units (`R3-motion`). Raw Q2 pass taps are labelled RAW PASS TAPS.

## R4
These measures use the first diverging candidate token, the final normalized states zd at native depths, and
dvec = W_value - W_foil, which includes Dory's per-token logit scale. Dory and Ouro heads have no bias and no softcap.
dz = zd_b - zd_a. proj = dvec . dz. The pre-softcap identity is proj == the change in logit gap, with a per-unit
tolerance of 1e-3 * max(1, |dgap|). The post-softcap gap (log-softmax) is reported separately. The noise floor is
tau = max(1e-4, 2 x q95 of the dev |repeat - original| first-diverging-token gap) on the Q1 native runtime. If no dev
repeats exist, tau falls back to 0.02 and is labelled. Alignment is the ratio of sums sum(proj) / sum(|w||dz|) over
units with |dgap| >= tau. Excluded units and the excluded |dgap| mass are reported. Small late updates are final-interval
units with |dz| / |zd_a| <= the dev q25. For these we report the mean dgap, share > tau, share < -tau, the mean Q1
full-likelihood g_seq, and share g_seq > 0. Endpoints: `R4-dz` (late - early per-pass |dz|) and `R4-small` (mean dgap
among small late updates). Sequence gains are never attributed to one vector.

## R5
(a) P4 rows: per pass p, parent units minus their first matched control set. Measures: K/V drift vs the previous pass
and vs pass 1 (mean over core layers), attention mass at the query, and the causal swap p <- p-1 (dm, query JS).
(b) dep = mean_j margin(control set j capped) - margin(parents capped), the P3 sign, at each cell M(r,k):
(D,1) from P3, (D,prev D) from Q3 spans, and (r,prev r), (r,1) for r < D from the RB extension (`src/r5_run.py`, with
identical spans, controls, sub25 units and code path). A cell is available only if its runtime gate passed;
otherwise it is diagnostic. Endpoints: `R5-dep-<m>-M(r,k)`.

## R6
Q3 cells M(r,k) use only validated cells (diagnostic rows also show all cells). q3_core.decompose gives g, H, R, path-1
R1/H1 and the interaction. Per-pass x_pp = x / (b - a). Early is the first non-final interval with decomposable
validated cells; late is q3_core.FINAL. Per unit, D_x = x_pp(late) - x_pp(early). The identity D_g = D_H + D_R is checked
per unit (<= 1e-9) and on the bootstrap means. Endpoints: `R6-H`, `R6-R`, `R6-g`. R includes coda and mixed-cache
effects and is never called local computation.
