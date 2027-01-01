# P0 backend API (lane PA) — contract for lanes PB (P1, P2) and PC (P3, P4, P5)

Module: `src/p0_backend.py` (import-safe without a GPU). Offline fixtures: `tests/test_p0.py`, a tiny random HF Dory
that uses the real per-loop cache classes. GPU gate: `src/p0_validate.py`, whose verdict is written to
`results/phase_p/p0/backend_verdict.json`.

**Eligibility rule.** Check `p0_backend.intervention_ok(m, P)` before any causal use. For batched edit rows, call
`intervention_ok(m, P, batched=True)`. If it returns False, the (model, depth) is readout-only and its causal test is
`unavailable`. Never infer from a failed hook.

## Runtimes

| model | readout (S, D scoring) | intervention path | depths (S/D; secondary) |
|---|---|---|---|
| Dory | HF fp32 `Backend("dory")` (jkl_hf.Runner, sdpa, `per_loop` cache); native reference = vLLM bf16 | HF fp32 cache edits | 1 / 4 (no native depth 3: never fabricated) |
| Ouro | HF fp32 `Backend("ouro")`, official remote code, run under `script/run_hf_ouro.sh` (envs/ouro) | HF fp32 cache edits | 1 / 4; 3 secondary |
| TML | `TMLNative(port, P)`: native SGLang teacher-forced log-probs (`script/run_i.sh ... tml P`) | **none validated** (the N1 HF bf16/fp32 port and the SGLang hooks failed). TML P1/P3 are `unavailable` until an independent path passes this same gate | 1 / 5 |

Depth-4 Dory and Ouro passed N1 for B = 1 only. Run edited branches at B = 1. The helpers below only ever run B = 1.

## Conventions

- Index convention. The final state at position j predicts token j+1. The cached K/V at position j represent token j.
- `pre = be.prefill(ids, P)` prefills `ids[:-1]` natively, so `pre.n = len(ids) - 1` positions are cached. The query
  position is j = n (token `ids[-1]`). Every branch feeds it first. Its query, K and V are therefore computed by
  the D current passes, reading the (possibly edited) history. For a pre-mention probe, put the cue's last token
  at the end of `ids`.
- Candidates never enter the edited history. `be.branch(pre, cont, cache=c)` scores `cont` on an independent deep
  copy of `c`. The default `c` is the native prefix cache. `cont`'s own K/V are fresh.
- Margin: `be.margin(pre, correct_ids, foil_ids, cache=c)` returns `margin` (full-string sum log p difference),
  `lp_a`, `lp_b`, `n_a`, `n_b`, `first_div` (index of the first diverging token), `first_div_margin` and
  `per_token_margin`. Tokenize the candidate with its common delimiter (`" " + value + terminator`) as one string.
  Check token boundaries yourself: the candidate's ids must equal the tail of `enc(prefix_text + candidate)`, or
  record the mismatch.
- Next-token distribution at the query (for actual next-token JS): `be.next_dist(pre, cache=c)`, fp32 log-probs [V].

## Storage map vs read map

- `cache_map(m, P)` lists every stored entry: `idx`, `layer`, `pass_`, `role` (pre / core / post), `attn`
  (full / sliding), `window`, `rope` (`post` for Dory and Ouro: K is stored after RoPE; `none` for TML),
  `kv_heads`, `q_heads`, `head_dim`, `non_kv_state` (TML conv states).
  - Core layers have one entry per pass. Prelude and coda (Dory input and output layers) have one entry only: they run
    once, and the coda reads states computed from the last pass.
- `reads_map(m, P)` gives the execution order of one forward. The attention call of layer l at pass p reads and
  writes `cache_index(l, p)`: the same layer and the same pass, at earlier positions plus self. Sliding layers see
  the last window-1 slots. A pass never reads another pass's history. That is what the interventions change.
- Physical layers:
  - Dory: input 0-7, core 8-27 (20), output 28-35. Full-attention layers are 3, 7, ..., 35; the rest are sliding
    (1024). GQA is 16 q / 4 kv, d = 256.
  - Ouro: all 48 layers are core, with no coda. MHA 16 / 16, d = 128, RoPE θ = 1e6.
  - TML: see docs/k0_cache_map.md. It has no RoPE and four per-pass conv states. It is readout-only here.

## Interventions (storage)

`ops` is a list of `EditOp(layer, pass_, donor_pass, positions, k, v)`. Positions are absolute prefix positions
< `pre.n`, on core layers only (anything else raises). `c = be.rolled(pre, ops)` deep-copies the native prefix cache
and applies the ops. The donor is the immutable native prefix cache. An op never reads a value that an earlier op
wrote, so there are no cascading overwrites; `edit_kv(cache, donor, ...)` raises if `donor is cache`.

| helper | meaning |
|---|---|
| `rollback_ops(m, P, k, positions, layers=None, kv="kv")` | P1: pass p = 2..P history <- native pass min(p, k) at the same layer and position. k >= P is identity through the same path (exact 0 required). `kv` is one of `kv`, `k`, `v` (P2 K-only / V-only storage swaps) |
| `prev_pass_ops(m, P, positions)` | pass p <- native pass p-1 (previous-pass-only swap) |
| `single_pass_ops(m, P, p, donor_pass, positions)` | one pass only |
| `edit_kv(cache, donor, m, ops, n_cached)` | general form. The donor may be another prefix's cache with identical positions, e.g. a paired world with aligned tokens. Shapes must match |

Slot mapping for sliding layers: absolute position a -> slot `a - (n_cached - K.shape[-2])`. Positions that fall
out of the window are skipped, because they are invisible anyway. `slots_of(K, n, positions)` does this mapping.

Question-only and prior-reasoning-only swaps are position subsets. Build them from your own token spans (prompt
ids vs reasoning ids), keeping exact subword spans.

## Interventions (read-time, storage untouched): P2 single-call swaps

- `be.branch(pre, cont, reads={idx: dict(K=donorK or None, V=donorV or None, positions=[...], donor_n=n)})`
  substitutes historical K and/or V in what the attention call at cache index `idx` READS during the query forward.
  It does not write storage. `donorK` and `donorV` are stored tensors laid out by slots, e.g. from
  `kv_at(pre.cache, m, cache_index(m, l, 1))`.
  - The override applies only to the FIRST forward after arming. Use it with single-token continuations, or read the
    query-position score (`lp[0]`) only.
  - Fixture: a one-token read override at every pass >= 2 equals the storage edit. Identity is exact.
- `q = QSwap(be, layer)` is a forward hook on `layers[layer].self_attn.q_proj`. It sits before q_norm and RoPE, so
  the positional encoding of the current position is re-applied natively.
  - `q.arm(replace={p: 1}, positions=[0])` replaces pass p's query projection at feed index 0 (the query position)
    with pass 1's projection from the same forward.
  - `q.arm(replace={p: p})` is identity (exact 0).
  - Always call `q.disarm()` and then `q.remove()`.
  - Dory and Ouro only. There is no TML Q path.

## TML readout

Build `TMLNative(port, P)` inside a `script/run_i.sh GPU PORT tml P TAG 'script.py ...'` lane. It exposes
`prompt_ids(text)` (template plus the thinking header), `enc`, `branch_ids(prefix_ids, cont)` and
`margin_ids(prefix_ids, a, b)`: teacher-forced log-probs at T = 1 on the native server, one request per candidate.
It has no cache and no intervention.

## Validation (results/phase_p/validation_parts/pa.csv, verdict_parts/p0.md)

`src/p0_validate.py` runs 100 excluded N1 BBH prefixes per model x depth (20 per generated-length bin up to 8k
tokens, with the N1 native references). It checks:

- greedy >= .99 and median |label log p error| <= .02 vs native, plus tails;
- identity exactly 0 (storage and read paths);
- restore and no aliasing (native fingerprint unchanged, bit-identical rescoring);
- mask (empty or out-of-window sets: exact 0; slots changed == requested);
- future invariance;
- batch repeat noise;
- one-step (single forward) vs cached branch agreement;
- edited incremental vs one-forward agreement;
- Q-swap identity;
- the prefix property: deep-run pass-k history equals native depth-k history, which is what makes "native pass
  min(p, k)" well defined.

`backend_verdict.json` flags per `{m}_p{P}`: `readout_validated`, `intervention_validated`, `batch_validated`.
