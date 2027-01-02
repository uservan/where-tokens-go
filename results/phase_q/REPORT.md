# Phase Q report: where does the gain in correct-step preference accumulate? (2027-01-02 01:16 EST)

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
- Join with O2 / P (results/phase_q/q0/join.csv, unmatched_counts.csv): tml d1: Q1 2614, O2 matched 2614 (median |dm| 0.02298579690977931), P matched 0; tml d2: Q1 2614, O2 matched 0 (median |dm| ), P matched 0; tml d3: Q1 2614, O2 matched 2614 (median |dm| 0.016302920674149846), P matched 0; tml d4: Q1 2614, O2 matched 0 (median |dm| ), P matched 0; tml d5: Q1 2614, O2 matched 2614 (median |dm| 0.01918049392725152), P matched 0; dory d1: Q1 954, O2 matched 954 (median |dm| 0.0), P matched 0; dory d2: Q1 2614, O2 matched 2614 (median |dm| 0.0), P matched 0; dory d4: Q1 2614, O2 matched 2614 (median |dm| 0.0), P matched 780

### Verdicts

- Q0: units frozen and verified before outcomes (available).

### Q1

- Blind coverage: 7 of 12 model x depth cells complete (results/phase_q/coverage.csv). Status: interim

| model | interval | mean g | mean abs g | d log p(correct) | d log p(foil) | cross up | cross down |
|---|---|---|---|---|---|---|---|
| dory | 1->2 | 0.7553 [0.55644, 0.95685] (n=445, p=0.0001) | 1.58493 [1.44675, 1.73161] (n=445, p=0.0001) | 0.15664 [0.07489, 0.24632] (n=445, p=0.0007) | -0.59867 [-0.77929, -0.42058] (n=445, p=0.0001) | 0.05082 [0.03305, 0.07011] (n=445, p=0.0001) | 0.02285 [0.01119, 0.03614] (n=445, p=0.0005) |
| dory | 2->4 | 0.27428 [0.21205, 0.33803] (n=1048, p=0.0001) | 0.90383 [0.85902, 0.95145] (n=1048, p=0.0001) | 0.18612 [0.16063, 0.21189] (n=1048, p=0.0001) | -0.08816 [-0.14818, -0.02891] (n=1048, p=0.0028) | 0.02259 [0.01631, 0.02944] (n=1048, p=0.0001) | 0.02167 [0.0158, 0.02768] (n=1048, p=0.0001) |
| tml | 1->2 | 1.72147 [1.59671, 1.84069] (n=1048, p=0.0001) | 2.28715 [2.19505, 2.37797] (n=1048, p=0.0001) | 0.41688 [0.36171, 0.47339] (n=1048, p=0.0001) | -1.30459 [-1.42143, -1.18264] (n=1048, p=0.0001) | 0.05531 [0.04567, 0.06552] (n=1048, p=0.0001) | 0.03855 [0.03163, 0.04583] (n=1048, p=0.0001) |
| tml | 2->3 | 0.55316 [0.47218, 0.63254] (n=1048, p=0.0001) | 1.25431 [1.20316, 1.30656] (n=1048, p=0.0001) | 0.07145 [0.04324, 0.10317] (n=1048, p=0.0001) | -0.48171 [-0.55728, -0.40385] (n=1048, p=0.0001) | 0.02943 [0.02281, 0.03617] (n=1048, p=0.0001) | 0.02797 [0.02176, 0.03446] (n=1048, p=0.0001) |
| tml | 3->4 | 0.42043 [0.37475, 0.46672] (n=1048, p=0.0001) | 0.75655 [0.72187, 0.79161] (n=1048, p=0.0001) | 0.01327 [0.00465, 0.02226] (n=1048, p=0.0031) | -0.40717 [-0.45394, -0.36143] (n=1048, p=0.0001) | 0.01331 [0.00885, 0.01815] (n=1048, p=0.0001) | 0.018 [0.01283, 0.02337] (n=1048, p=0.0001) |
| tml | 4->5 | 0.12858 [0.0914, 0.16444] (n=1048, p=0.0001) | 0.61473 [0.58971, 0.64007] (n=1048, p=0.0001) | 0.01519 [0.00724, 0.02397] (n=1048, p=0.0007) | -0.11339 [-0.14912, -0.07628] (n=1048, p=0.0001) | 0.01323 [0.0086, 0.01838] (n=1048, p=0.0001) | 0.01189 [0.00753, 0.01672] (n=1048, p=0.0001) |

- Telescoping sum g = m_D - m_S: tml synthetic blind max err 0.0; tml natural blind max err 0.0; dory synthetic blind max err 0.0; dory natural blind max err 0.0
- Depth curves (all units in grey): results/phase_q/q1/depth_curves_{synthetic,natural}.png; first stable correct depth: results/phase_q/q1/first_stable.csv; correct-rose / foil-fell categories: categories.csv.

### Verdicts

- Q1 is descriptive (no primary test); BH within lane in results/phase_q/q1/intervals.csv (q_bh). Interim: not all cells complete.

### Q2

| model | interval | x | y | Spearman [95% CI] | matched | q_bh |
|---|---|---|---|---|---|---|
| tml | 1->2 | js | g | -0.029856421638666218 [-0.07948985126326583, 0.018996527886682678] | 0.15458610072677934 | 0.47765 |
| tml | 1->2 | js | abs_g | -0.08625455467923027 [-0.12899828456688606, -0.04454746876248844] | 0.23686303898318606 | 0.00096 |
| tml | 2->3 | js | g | -0.0312326416812435 [-0.07742267757016355, 0.01339553648599222] | 0.0399017867463792 | 0.37102 |
| tml | 2->3 | js | abs_g | -0.18201896135238316 [-0.21930858890598742, -0.14440237026992067] | 0.2542611632082556 | 0.00053 |
| tml | 3->4 | js | g | -0.014636271652523026 [-0.058781973997990795, 0.02991270180744914] | 0.1273069207501127 | 0.62937 |
| tml | 3->4 | js | abs_g | -0.18831884173784885 [-0.22576235428430697, -0.149098921447509] | 0.23662862551901548 | 0.00053 |
| tml | 4->5 | js | g | 0.0982673707120869 [0.05658609027781785, 0.13987864158467397] | 0.14285275140511045 | 0.00053 |
| tml | 4->5 | js | abs_g | -0.1659130023133435 [-0.20340974902935213, -0.12801345188149174] | 0.2546233489590666 | 0.00053 |
| dory | 1->2 | js | g | 0.2825924023172381 [0.20193416647497844, 0.3588194026253134] | 0.19381816305951383 | 0.00053 |
| dory | 1->2 | js | abs_g | 0.24654323533870645 [0.16941836540553026, 0.3186228466730206] | 0.30112713977171024 | 0.00053 |
| dory | 2->4 | js | g | 0.161936497357093 [0.11523901867526315, 0.2084902981399577] | 0.0742219268524237 | 0.00053 |
| dory | 2->4 | js | abs_g | 0.2728367089976439 [0.23337497461590961, 0.31220093454539743] | 0.24161393345310778 | 0.00053 |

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
