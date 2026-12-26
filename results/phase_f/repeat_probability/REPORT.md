# F2 — probability of completing a repeated n-gram vs loop depth (descriptive, 2026-12-26)

**Setup.** Sites were frozen before scoring (`src/f2_sites.py`, `manifest_*.json`).
- **Items.** Every E2 case/control prefix (legacy + Phase F); 100 unselected GPQA/OlympiadBench questions × both source
  traces; 50 MATH-500 questions with correct short traces.
- **Sites.** Up to 16 repeat opportunities per item, evenly spaced over progress: TML 7,965 sites, Dory 9,378.
- **Scoring.** Each site is scored on identical input ids at every depth (TML 1–5, Dory 1/2/4), at temperature 1,
  which gives raw probabilities (`src/f2_score.py`). 0 failed items; about 1 GPU-hour in total.
- **Probability coverage.**
  - TML: exact candidate gather (`share_exact` = 1).
  - Dory: from the top-4096 list. 1.1% of sites have a candidate outside the list; for those, upper bounds are kept
    (`mass*_hi`) and missing values are never set to zero.
- **Depth validity.** Mean log p of the observed token changes monotonically with depth (TML −0.230 → −0.258 from 1 to
  5 passes; Dory −0.256 → −0.269), so the intermediate depths behave consistently. The traces scored here were
  mostly generated at depth 1.
- **Sampler check.** In 32 fresh samples at T 0.6 / top-p 0.95, the share that completes a repeated 8-gram matches the
  sampler mass predicted from the raw list to within 0.01 in every group and depth (`sampler.csv`).

**Results.** Probability mass on completing a repeated 8-gram (mass8); each unit is a question.

| group | TML depth 1 | TML depth 5 | Δ (5 − 1) | Dory depth 1 | Dory depth 4 | Δ (4 − 1) |
|---|---|---|---|---|---|---|
| E2 cases (pre-cap, failed later) | 0.799 | 0.797 | −0.002 [−0.005, 0.001] | 0.723 | 0.718 | −0.005 [−0.008, −0.002] |
| E2 matched controls | 0.594 | 0.591 | −0.003 [−0.010, 0.005] | 0.662 | 0.662 | −0.001 |
| sensitivity controls (long prefix) | 0.746 | 0.738 | −0.007 [−0.011, −0.004] | 0.704 | 0.698 | −0.006 |
| unselected GPQA/OlympiadBench | 0.612 | 0.604 | −0.008 [−0.015, −0.002] | 0.688 | 0.686 | −0.002 |
| MATH-500 correct | 0.552 | 0.550 | −0.002 | 0.660 | 0.660 | −0.001 |

- At identical prefixes, extra loop passes barely change the probability of repeating, by under 1 point everywhere. The
  top-1 token still changes at 3.5–8% of sites (`contrast.csv`, `top1_changed`).
- Repetition probability is mainly a property of the prefix, not of the depth. Prefixes that later failed (0.80) are much
  more repetition-prone than controls (0.59), and long-prefix controls sit in between (0.75).
- Recent high- vs low-repetition sites show no consistent depth difference within candidate-set-size × progress strata
  (`recent.csv`).
- The probability of stopping (the end-of-reasoning token) at these sites is ~0 at every depth.
- So depth does not act by lowering the next-token probability of repeating at a given point. The D2/E2 differences must
  arise from trajectories diverging over many steps (the effect compounds), not from a local anti-repetition shift. The
  C1 answer-margin link was not run in this pass.

Figure: `repeat_mass_by_depth.png`. Tables: `depth_curve.csv`, `contrast.csv`, `recent.csv`, `sampler.csv`, `validity.csv`.
