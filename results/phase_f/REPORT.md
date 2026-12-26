# Phase F — summary report (2026-12-26)

Protocol: `docs/phase-f-experiments.md`. Raw trajectories (with token ids) are kept local under `outputs/phase_f/`.
Each stage has its own REPORT.md. Erratum to Phase D v2: `results/phase_d_v2/ERRATUM_1.md`.

## Completion matrix
| block | planned | completed | excluded / shortfall | GPU-hours (H200) |
|---|---|---|---|---|
| E2 expansion | 80 new primary pairs/model + secondary + sensitivity controls | TML 80 + 40 + 80; Dory 66 + 15 + 66; 2,192 continuations, 0 failures | Dory: 14 primary and 25 secondary pairs short (no eligible qids left; not refilled) | ≈ 4 |
| D2 three seeds | 1,558 q × 5 sites × 2 depths × 3 seeds × 2 models = 46,740 pairs | 46,740 / 46,740 | none | ≈ 16 |
| F1 decomposition | all six datasets | 120,296 continuations; audit 80/80 labeled | — | CPU (+ 0.1 for the audit) |
| F2 repeat probability | frozen sites at TML 1–5, Dory 1/2/4 | TML 7,965 sites × 5 depths; Dory 9,378 × 3; 0 failures | 1.1% of Dory sites have a candidate outside the top-4096 list (upper bounds kept) | ≈ 1.1 |
| F3 interventions | 100 held-out q/model × 2 seeds × 7 arms | TML 96 q, Dory 100 q, all arms, 0 failures | TML: 4 GPQA questions short (not refilled) | ≈ 3 |

Outstanding shards: none. A C1 answer-margin link for F2 was not run.

## Findings
- **Descriptive (D2, F1).**
  - With a shallow source, R(.25) − R(.75) is positive in most of the 24 cells, but only GPQA survives Holm, in both
    models (TML +0.22, Dory +0.10).
  - Most of the depth gain on hard sets comes from shallow traces that hit the cap. Audited loops are one part of this;
    long non-repetitive traces that fail to finish are an equal or larger part.
- **Conditional (E2).**
  - TML case − control is +11 pp, borderline after Holm (p = 0.071).
  - It reverses (−15 pp) when controls are matched on prefix length and remaining budget, and the gain is concentrated
    in cases that are not yet repetitive.
  - So depth is not a failure-specific rescue of loops.
- **Mechanistic (F2).** At identical prefixes, depth changes the probability of repeating by less than 1 point.
  Repetition propensity is a property of the prefix.
- **Prospective (F3).**
  - One 128-token deep window, whether early, random or triggered by repetition, has no effect and does not differ from
    a sham window.
  - Only sustained depth helps TML: always deep +10 pp, deep from the onset of repetition +6 pp, each at about 2.5–3.5×
    the realized loop passes.
  - Dory shows no effect.

## Conclusion
- The benefit of loop depth in TML is a sustained, cumulative effect over long decoding stretches. It is mainly visible
  as fewer traces that fail to finish, whether looping or not.
- There is no evidence that a brief or well-timed burst of depth helps.
- There is no evidence that depth acts by locally suppressing repetition.
- Dory's effects are small throughout.
