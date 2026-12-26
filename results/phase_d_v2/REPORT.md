# Phase D expansion — summary report (2026-12-26)

Protocol: `docs/phase-d-expansion.md`. Frozen frame `frame_summary.json` (hash 294a9b82d267). Unit = question,
seeds averaged within question, 2000-draw question bootstrap, 95% percentile CIs, source depths never pooled.
Many cells are tested (2 models × 6 datasets × 2 sources); CIs are unadjusted, so isolated significant cells
should be read with that multiplicity in mind.

## Coverage and cost
| block | status |
|---|---|
| CPU reanalysis of pilot (R ratio, offsets, horizon, truncation 2×2, outcomes, zero-reasoning audit) | done, `reanalysis_pilot/` |
| D2 wave 1 (100/dataset × GPQA/Oly/MATH), TML + Dory | done, `reanalysis_w1new_*`, `reanalysis_w1cum_*` |
| D2 full frame, six datasets (GPQA 198, Oly 300, MATH 500, AIME 60, GSM8K 200, MMLU-Pro 300), both models | done, 0 failures, `reanalysis_fullnew/` (non-pilot), `reanalysis_all/` |
| D2 extra 2 seeds on wave-1 new items | done, `reanalysis_w1new_seeds/` |
| D1 | **isolated**: failed pre-registered split-vs-full validation at depth 5 (`d1/VALIDATION.md`); no D1 effect is reported |
| E1 text-only timing, wave 1 + wave 2 (+60 OlympiadBench, 60 AIME) | done, `e1/`, `e1_w2/` |
| E2 failure recovery, TML + Dory (40 truncations + 40 matched controls each) | done, `e2/` |

GPU cost of the v2 generation lanes (D2 + E2, from lane logs): ≈ 23 H200-hours, plus E1 and validation runs.
Raw traces stay local in `outputs/phase_d_v2/` (not committed).

## D2 — does prefix computation done at depth matter? Primary contrast R(.25) − R(.75)
R(f) = 1 − mean(deep remaining)/mean(shallow remaining). Non-pilot questions only (`reanalysis_fullnew/ratio.csv`):

| dataset | TML src1 | TML src5 | Dory src1 | Dory src4 |
|---|---|---|---|---|
| GPQA (148) | **+0.16 [0.03, 0.31]** | +0.07 [−0.07, 0.25] | +0.06 [−0.01, 0.13] | +0.03 [−0.04, 0.11] |
| OlympiadBench (250) | +0.08 [−0.03, 0.18] | −0.10 [−0.22, 0.03] | **+0.12 [0.01, 0.25]** | +0.08 [−0.02, 0.20] |
| MATH-500 (450) | +0.11 [−0.07, 0.31] | +0.09 [−0.12, 0.36] | −0.07 [−0.20, 0.06] | **+0.21 [0.01, 0.43]** |
| AIME (60) | **+0.25 [0.08, 0.44]** | +0.08 [−0.10, 0.29] | +0.08 [−0.02, 0.17] | +0.07 [−0.06, 0.19] |
| GSM8K (200) | +0.00 [−0.28, 0.39] | −0.08 [−0.51, 0.56] | **+0.23 [0.09, 0.38]** | +0.03 [−0.10, 0.17] |
| MMLU-Pro (300) | +0.13 [−0.03, 0.29] | +0.10 [−0.11, 0.37] | +0.00 [−0.09, 0.10] | **+0.13 [0.04, 0.22]** |

With 3 seeds on the 50 wave-1 new items, TML GPQA src1 is +0.29 [0.12, 0.44].

- Point estimates are mostly positive. A depth-switch made earlier tends to save a larger share of the remaining
  tokens than one made later, but only 6 of 24 cells exclude 0.
- The one effect that replicates is TML on hard sets with a shallow source (GPQA in the pilot, wave 1 and the full
  frame; AIME in the full frame). Dory shows no consistent pattern across sources or datasets.

## Truncation decomposition (full frame, f = 0, shallow source)
Share of the deep-vs-shallow token saving contributed by pairs where only the shallow continuation hit the cap:

- TML: 57–81%, e.g. GPQA 0.70, AIME 0.81, Olympiad 0.72. On hard sets most of the accuracy gain also comes from
  these pairs (GPQA 15.7 of 21.0 pp, AIME 25 of 32 pp, Olympiad 8.6 of 9.7 pp).
- Dory: 0–59%. Gains are smaller overall (≤ 10 pp).

## E1 — equal-budget timing (text-only)
- Wave 1 and wave 2 agree. Handing the reasoning to a deep reader after a short shallow segment (DS) is no different
  from staying shallow (SS), e.g. AIME correct +0.0 [−0.07, +0.08] and OlympiadBench +0.02 [−0.06, +0.11].
- Fully deep (DD) is far better: AIME +29 pp [19, 40] with −6.8k remaining tokens; OlympiadBench +20 pp [9, 30].
- The benefit of depth comes from computing at depth throughout, not from a deep window at a particular moment.

## E2 — recovery from runaway shallow traces (conditional on failure, exploratory)
| | TML trunc | TML control | Dory trunc | Dory control |
|---|---|---|---|---|
| correct, shallow → deep | 0.01 → 0.35 | 0.53 → 0.70 | 0.18 → 0.21 | 0.81 → 0.83 |
| deep − shallow correct | **+34 pp [21, 48]** | **+17.5 pp [6, 29]** | +4 pp [−6, 14] | +1 pp [−6, 8] |
| repeated 8-grams, shallow → deep | 0.57 → 0.43 | 0.08 → 0.02 | 0.11 → 0.11 | 0.02 → 0.01 |

- TML at depth 5 escapes a looping trace much more often than TML at depth 1.
- Dory's shallow truncations rarely loop on n-grams and depth does not rescue them.
- Truncation-minus-control is n.s. for both models (n = 40).

## Conclusion
- **Reduced failure rate: supported for TML.** Most of the D2 saving and accuracy gain comes from shallow traces that
  run away to the cap. E2 shows depth breaks such loops even mid-trace.
- **Earlier useful computation: not supported as a timing effect.** R(.25) − R(.75) is positive in a minority of
  cells, consistently only for TML on hard sets with a shallow source. E1 finds no benefit from a well-timed deep
  window at equal budget.
- **Unidentified:** whether depth improves reasoning on traces that never loop. The TML E2 control effect and
  neither-truncated D2 pairs give some support, but the evidence is weaker. For Dory, which mechanism (if any)
  drives its small gains is unidentified.
- **D1** (cached-state source swap) remains untested because the split-forward implementation failed validation.

## Reproduce
```
PYTHONPATH=src python src/d2_reanalysis.py --raw outputs/phase_d/d2 outputs/phase_d_v2/d2 outputs/phase_d_v2/d2_smoke outputs/phase_d_v2/d2_seeds --subset full_new --out results/phase_d_v2/reanalysis_fullnew
PYTHONPATH=src python src/e1_stats.py --raw outputs/phase_d_v2/e1_w2 --out results/phase_d_v2/e1_w2
PYTHONPATH=src python src/e2_stats.py
```
Generation resumes by exact key: re-run the lanes in `script/lanes_v3.json` via `script/dispatch_v3.py`.
