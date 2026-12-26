# F1 degeneration decomposition — interim (2026-12-26 14:40)

**Status.** These tables are not final; they will be rerun once the D2 three-seed grid is complete.
- Built from the cached per-continuation features (`src/f1_decomp.py --cache_only`): 102,284 continuations.
- 32,752 paired continuations at core sites. Phase F seeds 1–2 are only partly generated, so replicate counts differ
  across cells.
- Descriptive only. A capped trace is not automatically a degenerate one.
- rep8 is measured within the continuation (word 8-grams), because D2 rows do not store the source text.

**Accuracy gain from depth at f = 0, source 1 (τ = 0.25), by the shallow continuation's category.**
Each entry is the accuracy contribution in pp, normalized over all pairs, so the categories sum to the total.

| cell | total pp | from shallow normal-incorrect | from shallow repetitive cap | from shallow non-repetitive cap | lost from shallow correct |
|---|---|---|---|---|---|
| TML GPQA | 25.1 | 9.3 | 10.3 | 8.4 | −3.1 |
| TML AIME | 24.7 | 4.8 | 5.5 | 17.1 | −2.7 |
| TML OlympiadBench | 12.4 | 4.3 | 3.5 | 6.0 | −1.3 |
| TML MMLU-Pro | 10.7 | 10.0 | 2.0 | 0.9 | −2.7 |
| Dory AIME | 13.0 | 3.3 | 4.3 | 8.7 | −3.3 |
| Dory GPQA | 4.4 | 5.6 | 0.2 | 4.1 | −5.6 |
| Dory OlympiadBench | 5.6 | 1.8 | 1.1 | 4.5 | −1.8 |

**First reading.**
- Cap-hit traces carry a large part of the gain on the hard sets. Most of those capped traces are *not* repetitive by the
  word-8-gram measure (TML AIME/OlympiadBench, all Dory cells); TML GPQA is the exception.
- So "runaway repetition" is only part of the truncation story. Long non-repetitive reasoning that fails to finish
  matters as much or more.
- Depth also turns some shallow wrong answers right without any cap involvement: TML GPQA +9.3 pp, MMLU-Pro +10.0 pp.

Tables: `transitions.csv`, `lengths.csv`, `survival.csv`, `survival_*.png`. The blinded audit sample is stored locally;
the LLM audit runs after the final pass.
