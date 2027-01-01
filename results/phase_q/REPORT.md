# Phase Q report: where does the gain in correct-step preference accumulate? (2027-01-01 17:07 EST)

Plan: docs/phase-q-loop-accumulation.md. Units: O1 ledger f9093b4250e423cf (commit a0cc498), frozen Q0 manifest results/phase_q/manifest/q0_manifest.json. Natural rows (ASDiv 200, SVAMP 5, MAWPS 6, BBH LD 3) are arithmetic-heavy exploratory transfer only. Status: results/phase_q/STATUS.md.

## Primary family (Holm over six; unavailable = p 1)

| test | model | contrast | n | estimate [95% CI] | p | p_holm | status |
|---|---|---|---|---|---|---|---|
| Q3-H-tml | tml | 4->5 | 0 | - |  | 1.0 | unavailable |
| Q3-R-tml | tml | 4->5 | 0 | - |  | 1.0 | unavailable |
| Q3-H-dory | dory | 2->4 | 0 | - |  | 1.0 | unavailable |
| Q3-R-dory | dory | 2->4 | 0 | - |  | 1.0 | unavailable |
| Q3-H-ouro | ouro | 3->4 | 0 | - |  | 1.0 | unavailable |
| Q3-R-ouro | ouro | 3->4 | 0 | - |  | 1.0 | unavailable |

### Q0

- Frozen 2027-01-01T12:47:14-0500: 2614 non-pilot units (2400 synthetic = 1200 bases x worlds A/B; 214 natural), heavy sub25 683 units / 370 bases; label confirmatory. Ledger verification: True.
- Join with O2 / P (results/phase_q/q0/join.csv, unmatched_counts.csv): dory d2: Q1 829, O2 matched 829 (median |dm| 0.0), P matched 0; dory d4: Q1 815, O2 matched 815 (median |dm| 0.0), P matched 149

### Verdicts

- Q0: units frozen and verified before outcomes (available).

### Q1

- Blind coverage: 0 of 12 model x depth cells complete (results/phase_q/coverage.csv). Status: interim

| model | interval | mean g | mean abs g | d log p(correct) | d log p(foil) | cross up | cross down |
|---|---|---|---|---|---|---|---|
| dory | 2->4 | 0.25239 [0.11532, 0.38655] (n=386, p=0.0007) | 0.93995 [0.84573, 1.03777] (n=386, p=0.0001) | 0.16015 [0.11724, 0.20342] (n=386, p=0.0001) | -0.09225 [-0.22497, 0.04852] (n=386, p=0.19138) | 0.01753 [0.00682, 0.03017] (n=386, p=0.0054) | 0.0281 [0.01418, 0.04415] (n=386, p=0.0007) |

- Telescoping sum g = m_D - m_S: dory synthetic blind max err 0.0; dory natural blind max err 0.0
- Depth curves (all units in grey): results/phase_q/q1/depth_curves_{synthetic,natural}.png; first stable correct depth: results/phase_q/q1/first_stable.csv; correct-rose / foil-fell categories: categories.csv.

### Verdicts

- Q1 is descriptive (no primary test); BH within lane in results/phase_q/q1/intervals.csv (q_bh). Interim: not all cells complete.

### Q2

| model | interval | x | y | Spearman [95% CI] | matched | q_bh |
|---|---|---|---|---|---|---|
| dory | 2->4 | js | g | 0.11281180971877908 [0.01713270715964532, 0.2081587854447024] | 0.05302255369934864 | 0.0426 |
| dory | 2->4 | js | abs_g | 0.2732884196694197 [0.18710136785842052, 0.35426259009793426] | 0.2564800317200872 | 0.0008 |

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
