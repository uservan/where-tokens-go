# Phase P primary contract (lane PA; frozen 2027-01-01, before any P intervention outcome)

This contract is read by `src/p_report.py`. Lanes PB (P1) and PC (P3) each write one row per model to
`results/phase_p/primary_parts/<lane>.csv`, with columns
`test, model, contrast, measure, n, estimate, lo, hi, p, status, runtime`.

## Family

There are six two-sided tests. Holm's adjustment runs over all six together in `p_report.py`.

| test | model | owner | contrast (estimate sign) |
|---|---|---|---|
| P1-tml | tml | PB | native D minus k=1 pre-mention margin |
| P1-dory | dory | PB | same |
| P1-ouro | ouro | PB | same |
| P3-tml | tml | PC | control-edited margin minus relevant-edited margin |
| P3-dory | dory | PC | same |
| P3-ouro | ouro | PC | same |

`status` is one of `available`, `interim`, `diagnostic` or `unavailable`.
- A test counts as p = 1 for the adjustment only when it is not `available`: it is missing, interim, diagnostic or
  unavailable. Its raw p is still reported.
- A model whose (model, D) intervention path fails P0 is `unavailable`. See `results/phase_p/p0/backend_verdict.json`
  and the check `p0_backend.intervention_ok(m, D)`. This applies to TML unless an independent path passes P0.

## Items

- **Population.** The P primaries use only O1 blind synthetic items: `outputs/phase_o/manifest/o1_ledger.jsonl`,
  `kind == "synthetic"`, `split == "blind"`, frozen in a0cc498 with ledger hash f9093b4250e423cf. That is 1,048 base
  items, each with paired worlds A (`anchor`) and B (`cf_anchor`).
- **Excluded.** Dev items, pilot items, natural items and N3 discovery items are excluded from the primaries. Natural
  items form a separate replication, reported by domain and dataset.
- **Canonical prefix.** This is the world's canonical pre-mention prefix: the native chat template of the world's
  `prompt_text`, then the native thinking header, then `anchor.derivation` + `o2.sep` + `anchor.cue`, exactly as the
  O2 pre cut builds it. The query position is the last token of the cue.
- **Candidates.** `" " + value + terminator` (correct) vs `" " + foil + terminator` (foil). The foil is the other
  world's midpoint, so it has the same type. Tokenize each as one string after the prefix, with the common delimiter.
  Record any boundary mismatch against the joint tokenization.

## Measure

m = log p(correct) - log p(foil), the full-string sum of fp32 log-probs, at native depth D with the same prefix ids in
every arm.

- Each arm is scored on an independent cache copy (`p0_backend.Backend.margin`).
- Depths are S/D: TML 1/5, Dory 1/4, Ouro 1/4.
- Also reported: Ouro 3 as secondary, first-diverging-token margin, per-token margin, the length-matched subset and
  win rate with ties counted as half.

## P1

`estimate = mean_base [ m(native D) - m(k = 1) ]`.

- `k = 1` means every core layer's stored K and V for passes 2..D, at every visible earlier position (0..j-1), is
  replaced by the immutable native pass-1 entries of the same layer and position:
  `rollback_ops(m, D, 1, range(n))`.
- The query position and the candidate tokens are computed fresh by the D current passes.
- Coda, prelude and self K/V are left intact.
- A positive estimate means later-pass history raises the correct-vs-foil margin.

## P3

`estimate = mean_base [ m(control-edited) - m(relevant-edited) ]`.

- **Relevant edit.** Roll back to pass 1 (K and V, every core layer, passes 2..D) at the exact token spans of the
  direct parents of the next update in the solver dependency graph.
- **Control edit.** The same rollback at up to 5 matched control spans. They are matched within the prefix for visible
  token count, token type, recency and baseline salience, using calipers frozen on dev (lane PC). Control margins
  are averaged within the problem first.
- **Exclusions.** Units without a matched control are excluded from this contrast only. Their count is reported.
- A positive estimate means the dependency tokens' late-pass history matters more than matched other tokens.
- K-only and V-only arms are secondary.

## Aggregation and inference (both tests)

- Average the two worlds within each base first. P3 uses no seeds. The two worlds always enter as a pair.
- Weight family x length cells equally: 4 families x 4 lengths, each cell mean weighted 1/16.
- Cluster bootstrap over bases (`group`), 10,000 draws, seed 417, resampling bases within cell jointly across arms
  and worlds (`src/i_boot.py`).
- Report a 95% percentile interval and a two-sided centered plus-one p. `NUM_FLOOR` (1e-8) sets p = 1.
- The runtime field states the path, e.g. `dory_hf_fp32_B1`.
- No significance-based stopping. Blind items are run only after this contract and `p0/TESTS_FROZEN.md` are committed.

## Row strings (checked by src/p_report.py)

- P1 rows: `contrast = native_D_minus_k1`; `measure = pre_mention_margin` or `margin_nats`.
- P3 rows: `contrast = control_edited_minus_relevant_edited` or `control_minus_relevant_KV` (the string lane PC
  uses); `measure = pre_mention_margin` or `margin_nats`.
- `estimate`, `lo` and `hi` are in nats; `n` is the number of bases.
- A row with any other string counts as a contract mismatch and enters Holm as p = 1.
