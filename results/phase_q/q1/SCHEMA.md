# Q1 margin table (lane QA -> lane QB)

Producer: `src/q1_stats.py` (re-run by `bash script/phase_q.sh analyze`). Private file, never committed:
`outputs/phase_q/q1/margins.jsonl`, one JSON object per (unit, model, depth), rewritten atomically on every analyze.
Raw per-sequence records (per-token log-probs, top-256 query distributions, ranks): `outputs/phase_q/q1/q1_{model}_d{depth}[.s{i}].jsonl`
(schema in the `src/q1_run.py` docstring). Only native, gated depths appear: Phase N validated depths (TML 1/3/5,
Dory 1/2/4, Ouro 1/2/3/4) plus TML 2/4 only after their Q1 scoring gate (`outputs/phase_q/q1/gate_{m}_d{P}.json`) passed.
Pilot rows never appear. `split` is `dev` or `blind`.

| field | type | meaning |
|---|---|---|
| `uid` | str | unit id: `qid` (natural, synthetic world A) or `qid#B` (synthetic world B) |
| `qid`, `world` | str, str/null | O1 ledger `id`; `A`/`B` for synthetic, null for natural |
| `base` | str | bootstrap cluster = O1 `group` (synthetic counterfactual pair base / natural problem group) |
| `stratum`, `dataset`, `family`, `length`, `split`, `synthetic` | | from the ledger (strata weighted equally) |
| `model`, `depth`, `runtime` | str, int, str | native runtime: `tml_sglang_bf16_native`, `dory_vllm_bf16_native`, `ouro_hf_fp32_official_uncached` |
| `m` | float | pre-mention margin `log p(" "+value+term) - log p(" "+foil+term)` (full strings, fixed terminator, T = 1) |
| `lc`, `lf` | float | the two absolute sequence log-probs (`m = lc - lf`) |
| `m_lm` | float/null | margin against the length-matched foil (equal to `m` when the foil already matches; null if none exists) |
| `mention_recall` | float/null | margin when the cue is restated right after the first full mention (copying) |
| `mention_next` | float/null | margin of the next unseen update (downstream value vs value recomputed with the foil) right after the mention |
| `down_recall` | float/null | recall margin after one downstream step |
| `g_div` | float/null | log-prob difference of the value vs foil token at the first diverging candidate token |
| `div_pos` | int/null | index of that token within the candidate (shared candidate prefix length) |
| `prefix_hash` | str | sha1 of the exact pre-cut token ids (prompt + header + derivation + sep + cue); join key with P0-P5 |
| `n_prefix` | int | length of that prefix in tokens (query position = `n_prefix`, predicting the first candidate token) |

Candidate strings, prefixes and terminators are Phase O lane C's O2 pre-cut strings (`o3_common.o2_branches`), so
`m` at a given (qid, world, model, depth) is comparable with O2's `recs[cut=pre, probe=direct]` (`lp[0] - lp[1]`).
Adjacent native gain for QB: `g_ab = m(depth b) - m(depth a)`; final native interval = last two gated depths
(`q_common.final_interval`; TML 4->5 if TML 4 passes its gate, else 3->5; Dory 2->4; Ouro 3->4).
