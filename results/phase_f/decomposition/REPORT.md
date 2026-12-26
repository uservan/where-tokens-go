# F1 — reasoning-degeneration decomposition (final, descriptive, 2026-12-26)

**Data.** 120,296 D2 continuations, of which 46,740 are paired at core sites with three seeds.
- Category is assigned by the shallow continuation.
- Repetition is measured within the continuation: the fraction of repeated word 8-grams, with τ = 0.25 as the primary
  threshold (0.50 and 0.10 are in the tables).

**Validity of the repetition flag** (blinded LLM audit, Qwen3.6-35B; 20 flagged + 20 unflagged capped traces per model,
`audit.csv`):
- Flagged traces: 40/40 were judged degenerate loops making no progress.
- Unflagged capped traces: 6/40 were loops. The rest were productive long reasoning (25), equations/boilerplate (6) or
  verification (3), and 34/40 were still making progress.
- So the flag is specific but misses a few loops.

**Accuracy gain from depth at f = 0, source 1, attributed by the shallow outcome** (pp; sums to the total; three seeds):

| cell | total | shallow wrong → | shallow repetitive cap → | shallow non-repetitive cap → | shallow correct → lost |
|---|---|---|---|---|---|
| TML GPQA | 24.4 | 8.8 | 10.8 | 7.7 | −3.0 |
| TML AIME | 23.9 | 3.9 | 6.7 | 15.6 | −2.2 |
| TML OlympiadBench | 11.9 | 4.0 | 3.4 | 5.7 | −1.2 |
| TML MMLU-Pro | 10.1 | 9.4 | 2.0 | 0.9 | −2.7 |
| TML MATH-500 | 4.7 | 2.8 | 1.5 | 1.0 | −0.5 |
| Dory AIME | 11.7 | 3.3 | 2.8 | 8.9 | −3.3 |
| Dory GPQA | 4.5 | 6.1 | 0.3 | 3.2 | −5.0 |
| Dory OlympiadBench | 5.0 | 1.9 | 1.0 | 4.0 | −1.9 |

**Reading.**
- Truncated shallow traces account for most of the depth gain on the hard sets.
- Audited repetitive loops are a real part of it, notably TML GPQA at 10.8 pp, but long non-repetitive traces that fail
  to finish contribute as much or more: AIME, OlympiadBench and all of Dory.
- On MMLU-Pro and GSM8K, and for Dory GPQA, the gain comes mostly from shallow wrong answers becoming right, with no
  cap involvement. These are partly offset by right answers lost.

Tables: `transitions.csv`, `lengths.csv` (median/p90/p95, restricted means, cap rates; strata all /
both_new_correct / neither_capped), `survival.csv`, `survival_*.png`, `audit.csv`. `INTERIM.md` is the earlier partial
version.
