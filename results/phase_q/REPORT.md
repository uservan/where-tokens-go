# Phase Q report: where does the gain in correct-step preference accumulate? (2027-01-01 16:57 EST)

Plan: docs/phase-q-loop-accumulation.md. Units: O1 ledger f9093b4250e423cf (commit a0cc498), frozen Q0 manifest results/phase_q/manifest/q0_manifest.json. Natural rows (ASDiv 200, SVAMP 5, MAWPS 6, BBH LD 3) are arithmetic-heavy exploratory transfer only. Status: results/phase_q/STATUS.md.

## Primary family (Holm over six; unavailable = p 1)

| test | model | contrast | n | estimate [95% CI] | p | p_holm | status |
|---|---|---|---|---|---|---|---|
| Q3-H-tml | tml | final native interval |  | - |  | 1.0 | unavailable |
| Q3-R-tml | tml | final native interval |  | - |  | 1.0 | unavailable |
| Q3-H-dory | dory | final native interval |  | - |  | 1.0 | unavailable |
| Q3-R-dory | dory | final native interval |  | - |  | 1.0 | unavailable |
| Q3-H-ouro | ouro | final native interval |  | - |  | 1.0 | unavailable |
| Q3-R-ouro | ouro | final native interval |  | - |  | 1.0 | unavailable |

### Q0

- Frozen 2027-01-01T12:47:14-0500: 2614 non-pilot units (2400 synthetic = 1200 bases x worlds A/B; 214 natural), heavy sub25 683 units / 370 bases; label confirmatory. Ledger verification: True.
- Join with O2 / P (results/phase_q/q0/join.csv, unmatched_counts.csv): dory d2: Q1 629, O2 matched 629 (median |dm| 0.0), P matched 0; dory d4: Q1 624, O2 matched 624 (median |dm| 0.0), P matched 0

### Verdicts

- Q0: units frozen and verified before outcomes (available).

### Q1

- Blind coverage: 0 of 12 model x depth cells complete (results/phase_q/coverage.csv). Status: interim

| model | interval | mean g | mean abs g | d log p(correct) | d log p(foil) | cross up | cross down |
|---|---|---|---|---|---|---|---|
| dory | 2->4 | 0.23758 [0.07245, 0.40347] (n=223, p=0.0053) | 0.93764 [0.82589, 1.05726] (n=223, p=0.0001) | 0.15755 [0.08856, 0.22181] (n=223, p=0.0001) | -0.08003 [-0.24229, 0.08328] (n=223, p=0.34237) | 0.01042 [0.0, 0.02604] (n=223, p=0.20838) | 0.02584 [0.00833, 0.04691] (n=223, p=0.0112) |

- Telescoping sum g = m_D - m_S: dory synthetic blind max err 0.0; dory natural blind max err 0.0
- Depth curves (all units in grey): results/phase_q/q1/depth_curves_{synthetic,natural}.png; first stable correct depth: results/phase_q/q1/first_stable.csv; correct-rose / foil-fell categories: categories.csv.

### Verdicts

- Q1 is descriptive (no primary test); BH within lane in results/phase_q/q1/intervals.csv (q_bh). Interim: not all cells complete.

### Q2

| model | interval | x | y | Spearman [95% CI] | matched | q_bh |
|---|---|---|---|---|---|---|
| dory | 2->4 | js | g | 0.173046407055678 [0.048499579671718925, 0.2933469245453306] | 0.04833058813362004 | 0.012 |
| dory | 2->4 | js | abs_g | 0.3068265074046424 [0.19733571864255478, 0.4108267617473482] | 0.34710732667922806 | 0.0008 |

- Final-head algebra (dvec . dz vs readout logit gap; algebraic, not causal): no state captures yet
- Quadrants (dev-frozen motion/JS quartiles x gain/loss/within-noise): results/phase_q/q2/quadrants.csv; tiny updates: tiny.csv.
- TML: output-distribution measures only (no validated TML state path). Internal-layer / K / V measures: not implemented in this wave (deviations_parts/qa.md).

### Verdicts

- Q2 interim (descriptive; final-head check is an algebraic identity).

### Q3

Status (2027-01-01 17:00): code, tests and analysis frozen and committed before any Q3 outcome (commits 56cdca9,
bc55fa1, c6b2194, this one). Runtime = lane PA's p0_backend (Dory / Ouro HF fp32, B = 1); P0 verdict: intervention
validated for dory p4, ouro p3/p4 (and p1); Dory depth 2 and Ouro depth 2 are readout via Phase N1 validation only,
so path-1 cells M(2,1) are diagnostic. Lanes: gate (pilot units) -> blind grid (2 shards per model) and dev grid;
P3-span dependency vs matched control after PC's P3 runs. No outcome inspected yet.

### Verdicts

- Q3-H / Q3-R (dory 2->4, ouro 3->4): pending (lanes queued).
- Q3-H / Q3-R (tml): unavailable (no validated TML intervention path; enters Holm as p = 1).

### Q4

Status (2027-01-01 17:00): analysis frozen (src/q4_stats.py, tests/test_q4.py): arm effects vs native (success at
512/1024/2048, failure-penalized cost, first correct step, repeated work, margin), relevant - matched irrelevant,
uncensored length on matched successes, per-seed within-arm Spearman of margin drop vs extra cost (association only,
not mediation). Waiting on lane PC's P5 continuations (no src/p5_* or outputs yet); missing cases will reuse PC's
engine once it lands.

### Verdicts

- Q4: pending (no P5 records yet).

## Figures

- q1/depth_curves_natural.png
- q1/depth_curves_synthetic.png

Deviations: results/phase_q/deviations.md. Validation: results/phase_q/validation.csv. Intervals: results/phase_q/intervals.csv.
