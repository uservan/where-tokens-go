# K0 cache map: TML, Dory, Ouro (code reading only, no GPU run)

Status: written from source only (2026-12-28). Every "needs GPU test" item below is a J0/K0 gate. Nothing here is
validated numerically yet. The machine-readable summary is `src/jkl_arch.py` (`ARCH`, locators, cache indexers).

Paths used below:
- `HF_TML` = `.venv/lib/python3.12/site-packages/transformers/models/inkling2_loop/modeling_inkling2_loop.py` (transformers 5.27.1)
- `HF_TML_CFG` = `.../inkling2_loop/configuration_inkling2_loop.py`
- `HF_DORY` = `.venv/.../transformers/models/dory/modeling_dory.py`, `HF_DORY_CFG` = `.../dory/configuration_dory.py`
- `CACHE` = `.venv/.../transformers/cache_utils.py`
- `OURO` = `$HF_HOME/hub/models--ByteDance--Ouro-2.6B-Thinking/snapshots/f1edd81e.../modeling_ouro.py` (run in envs/ouro, transformers 4.56.2); `src/ouro_hf.py` is the repo's static-cache decoder
- `SGL` = SGLang serving code copied to the scratchpad (`inkling2.py`, `inkling_common/*.py`). Its config,
  `/sgl-workspace/sglang/python/sglang/srt/configs/inkling2.py`, was read inside `containers/sglang_inkling2.sif`.

## 0. Summary table

| | TML (Inkling2Loop d24) | Dory 4B | Ouro 2.6B |
|---|---|---|---|
| Layers | 24: prelude 0-5, core 6-17 (12 layers), coda 18-23 | 36 after config halving: input 0-7, recurrent 8-27 (20), output 28-35 | 48, all shared (whole stack loops) |
| Depths | `loop_num_passes` 1..5 | `n_recurrent_loops` 1,2,4 | `total_ut_steps` 1..4 |
| Per-pass input | every pass restarts from the prelude state, plus **messages** read from the previous pass's block snapshots and output (gated into Q/K/V/MLP inputs) | each loop gets `norm(h) + norm(prelude_out)` (input injection) | the previous step's **normalized** output, with no injection |
| Coda / post-core | 6 coda layers, then `final_input` (attention residual over blocks), `norm`, `lm_head`, softcap 30. **Coda runs once, after the last pass** | 8 output layers, `norm` (L2), `lm_head` with a per-vocab scale. **Runs once, after the last loop** | none. `norm` runs after **every** step, and its output is the next step's input |
| Native early exit | no | no | yes: exit gate per step (`exit_at_step`, threshold 1.0 shipped) |
| Early tap of the deep run = native shallow? | yes, if the coda is recomputed over all positions from pass-k states (causality argument, §1). The coda KV of the deep cache is not the shallow coda KV | yes, same argument for the output layers | yes, exactly: `hidden_states_list[k-1]` → `lm_head` |
| KV per pass | yes: pass 1 uses `cache.layers[l]`, pass p≥2 uses appended copies | yes (`recurrent_kv_cache_mode="per_loop"`, also used by vLLM via `--hf-overrides`) | yes: index `ut*48 + l` |
| Query at pass p reads | the **same pass p** KV of the same physical layer, earlier positions plus self | same pass p | same step p |
| Shallow cache ⊂ deep cache | prelude and passes 1..S: yes. Coda: **no** | input and loops 1..S: yes. Output layers: **no** | yes: the first S·48 entries are identical |
| RoPE in cache | **no RoPE**. Positions enter via a query-conditioned relative bias (distance < 1024), log-scaling of q (pos ≥ 8192, full layers) and short convs | post-RoPE (θ 1e4 sliding / 1e7 full), keys L2-normalized | post-RoPE (θ 1e6) |
| GQA / head dim | 24 q / 8 kv, d 128 (both layer types) | 16 q / 4 kv, d 256 | 16 / 16 (MHA), d 128 |
| Sliding | 20 of 24 layers have window 1024 (full: 5, 11, 17, 23); sliding cache keeps 1023 tokens | 27 of 36 layers have window 1024 (full: 3, 7, ..., 35); cache keeps 1023 | none |
| Non-KV recurrent state | **yes**: 4 conv states per cache layer per pass (K-sconv, V-sconv, post-attention conv, post-MLP conv; kernel 4) | none | none |
| Attention backend | eager only (per-token sinks) | eager, sdpa, flash | eager, sdpa |
| LM head | `30·tanh(Wh/30)`, untied, no bias, 200058 rows | `(W h) ⊙ s`, s = learned per-vocab `logit_scale/init_range`, untied | `W h`, untied (`tie_word_embeddings=false`), no bias |
| bf16 KV bytes/token (unbounded layers) | 16 KiB at P=1, 48 KiB at P=5 | 36 / 56 / 96 KiB at n=1/2/4 | 384 KiB × depth (1.5 MiB at 4) |

## 1. Forward structure

### TML (HF_TML)
- Embedding: RMS-normalized embedding (`Inkling2LoopNormedEmbedding`, 1346-1352).
- The residual stream is **not a single vector**. It is `(block_states, partial)` (block attention residuals,
  `Inkling2LoopBlockAttentionResidual` 927-952). Every 6th layer (0, 6, 12, 18) is a block boundary. Its input is
  appended to `block_states` (model loop 1484-1486, 1503-1505, 1530-1533, 1548-1549), and its output is attn+mlp
  **without** the input added (sliding layer 999-1003, loop layer 1083-1087). Each layer's attention input and MLP
  input are softmax mixtures over normalized block snapshots plus the partial state. Full layers get three mixtures,
  one each for Q, K and V (`num_queries=3`, 1104, 1140-1145).
- Each layer: attention (sliding 646-736 / full 739-827) → `post_attention_convolution` (a causal depthwise conv
  over the token axis, kernel 4, fp32, 387-441) → (residual add unless boundary) → `mlp_input` attention residual →
  MoE (128 experts, top-8, softcapped SwiGLU, 874-924) → `post_mlp_convolution` → add.
- Loop (`Inkling2LoopTextModel.forward` 1418-1559): prelude 1473-1486, pass 1 1492-1505. Passes 2..P (1508-1534)
  restart from `pre_loop_hidden_states, pre_loop_block_states` (1512). They receive
  `messages = message_input(previous_block_states, previous_hidden_states, loop_layer_idx)` (1517), an attention
  residual over the previous pass's new block (layer-12 input) and its final output (147-175). Messages are mixed
  by `Inkling2LoopMessageGate` (81-98): `(1-tanh f)·h + tanh g·m`, into Q, K, V (sliding loop layer 1062-1068,
  full loop layer 1214-1219) and into the MLP input (1090-1091 / 1242-1243). Messages are **same-position only**:
  history crosses passes only through each pass's own KV and conv states.
- Coda 1537-1550 runs **once**, on the last pass's partial and on `block_states` = prelude blocks + last-pass blocks.
  Then `final_input` (1552), `norm` (1553), `lm_head` and the softcap (1587-1588, 1644-1645; multimodal wrapper
  1842-1843, 1925-1926).
- Attention: q = clip(scale·Wq x) (×tau on full layers). k = L2clip(sconv(Wk x_k)). v = RMSnorm_nogamma(sconv(Wv x_v))
  (558-628). The relative-position bias is computed from the **query stream** (241-272, 718/809). A per-head sink
  logit with zero value is computed from the query stream (`sink_proj`, 719/810) and concatenated in the softmax
  (eager 113-144). The output is gated by `sigmoid(gate_proj(query stream))` (631-643). There is no RoPE.
- Depth: pass p≥2 differs only through messages. Pass p never reads pass p+1. So passes 1..k of a deep run equal
  a native k-pass run's passes 1..k (same pass-specific KV and conv states, same messages), and the logits of a
  native k run equal "coda + head applied to pass-k states, with the coda recomputed over all positions". An early
  tap that runs only `final_input/norm/lm_head` on the pass-k partial **skips the coda** and is not native. Mark
  that lens diagnostic-only. Exact shallow readout = run `loop_num_passes=k` (cheapest exact). Needs GPU test:
  equality of deep-run pass-k states and native-k states (should be bitwise or near-bitwise).

### Dory (HF_DORY)
- The config halves the released layer list (`HF_DORY_CFG` 85-92): 36 layers, 8 input / 20 recurrent / 8 output.
  Sliding layers have window 1024 and full layers sit at (i+1)%4==0 (the released `layer_types` pattern).
- nGPT layers (348-393): every state is L2-normalized to the unit sphere (`DoryL2Norm` 52-66). The residual is an
  interpolation `h + |λ|·(norm(update) - h)`.
- Forward (451-570): input layers 529-537. `input_hidden_states = norm(h)` (542). Each loop starts with
  `h = norm(h) + input_hidden_states` (544), so loop 1 gets `2·norm(prelude)`. Recurrent layers 547-556. Output
  layers 558-567 (once). Final `norm` 569. `lm_head` = `DoryLMHead` (396-406), with logits computed `.float()` and
  then multiplied by `logit_scale·(1/init_range)`.
- Attention (237-324): q,k L2-normalized (293-294), then RoPE (297-298), then q scaled by `(sqk·scale)^2` (299-300),
  then cache update (302-304), then output gate `sigmoid(gate·s_gate^2)` (322) and `o_proj(attn_sub_norm)` (323).
  There are no sinks.
- Early tap = native shallow by the same causality argument, provided the output layers are recomputed over all
  positions from loop-k states (output-layer KV of the deep cache ≠ shallow).

### Ouro (OURO)
- 48 standard pre-norm layers with **sandwich norms** (390-446: `input_layernorm` → attn → `input_layernorm_2` →
  add. `post_attention_layernorm` → MLP → `post_attention_layernorm_2` → add).
- Loop (640-657): for each UT step, all 48 layers run, then `hidden = norm(hidden)` (654). The **normalized**
  state is appended to `hidden_states_list` and is also the next step's input. The exit gate is
  `early_exit_gate(hidden)` (656).
- Readout (`OuroForCausalLM.forward` 696-858): with the shipped `early_exit_threshold=1.0` the logits come from the
  first step whose cumulative exit probability ≥ 1.0, normally the last one (and `ouro_hf.Counter.exit_step`
  re-derives this). `exit_at_step=k-1` gives `lm_head(hidden_states_list[k-1])`, which is the native depth-k logits
  (causal per step, no coda). `use_weighted_exit` mixes the logits of all steps and is non-native. Do not use it.
- `src/ouro_hf.py` sets `total_ut_steps` before construction (load 37-45). Its `StaticUTCache` keeps the same
  index layout (`ut*48+layer`). I1 validation: static == official cache (median 0.0). Cached vs uncached option
  log-prob median .032 at depth 4 (`results/phase_i/i1/validation.json`).

## 2. Cache layout

| | TML | Dory | Ouro |
|---|---|---|---|
| Object | `DynamicCache(config)` (1434-1435). Layer classes `LinearAttentionAndSlidingWindowAttentionLayer` / `LinearAttentionAndFullAttentionLayer` (`CACHE` 1533-1607, types `hybrid_sliding`/`hybrid`, `HF_TML_CFG` 145-147). Each holds K, V and **4 conv states** (`number_of_conv_states=4`, `HF_TML_CFG` 133) | `DynamicCache(config)` (487-488). `DynamicSlidingWindowLayer` / `DynamicLayer` (`CACHE` 104-310) | `UniversalTransformerCache` (129-247): flat `key_cache`/`value_cache` lists, or `ouro_hf.StaticUTCache` with `k[n, B, 16, maxlen, 128]` |
| Index of layer l, pass p (1-based) | p=1: `l`. p≥2, l∈[6,18): `24 + (p-2)·12 + (l-6)` (offset 1515, appended 1464-1467) | p=1: `l`. p≥2, l∈[8,28): `36 + (p-2)·20 + (l-8)` (offset 540, 545-546, appended 519-526) | `(p-1)·48 + l` (339-344) |
| K content | post-sconv (kernel 4 over the pre-conv K projections of tokens j-3..j, **dynamic taps** on full layers), post-L2clip, no position encoding | post-L2-norm, post-RoPE | post-RoPE |
| V content | post-sconv, RMS-normalized without gamma | raw `v_proj` | raw `v_proj` |
| Shape / dtype | `[B, 8, T, 128]`, model dtype (bf16) | `[B, 4, T, 256]` bf16 | `[B, 16, T, 128]` bf16 |
| Sliding storage | keeps the last 1023 slots after each update (`CACHE` 244-248). Slot s ↔ absolute position `cumulative_length - len + s` | same | n/a |
| Positions | `position_ids = arange + cache.get_seq_length()` (1437-1440). Relative distances from `cache.get_mask_sizes`/`get_query_offset` of the first full / first sliding layer (1355-1379) | `position_ids = arange + get_seq_length()` (490-493) | `cache_position` from `get_seq_length(0)` (599-610). The custom `get_mask_sizes` fixes HF's fallback (198-218) |

- Conv states (TML): `causal_conv1d_forward` (333-384) and `dynamic_causal_conv1d_forward` (481-503) read and update
  `cache.get_conv_state(layer_idx + cache_offset, state_idx)`. Index 0 = K-sconv input (pre-conv `Wk x_k`),
  1 = V-sconv input, 2 = post-attention conv input (attention output), 3 = post-MLP conv input (MoE output).
  They are **per pass** (they use the same cache layer index as KV). So token j's information reaches tokens
  j+1..j+3 through three channels besides KV: (a) their K/V via the K/V sconv, (b) their residual via the
  post-attention conv, (c) their residual via the post-MLP conv.
- Which past slots a query reads: all three models attend only to the KV of **the same physical layer and the same
  pass**, at earlier positions (within the window for sliding layers) plus self. The current token's own K/V is
  written before attention (`cache.update` returns past+current), so the self entry is always fresh.
- Prefix property: the prelude/input entries and pass 1..S entries of a deep cache equal a native S run's cache.
  This holds analytically and needs a GPU test. The coda/output-layer entries differ (computed from pass-D
  states). Ouro has no coda, so the first S·48 entries **are** the native S cache.
- Silent hazard: TML/Dory append pass copies only when `len(cache.layers) == num_hidden_layers` (1464, 519). A
  cache built at depth D and then fed to a model set to S≠D is accepted silently: the coda reads its deep entries
  and the extra pass layers go stale. This is the "artificial shallow reader of the deep cache". Never reuse a
  cache across depths except as an explicitly labeled intervention.

## 3. Incremental decoding with the HF cache

- **TML**: the code path exists. Single-token conv updates use `causal_conv1d_update` (288-305, 371-373) and the
  dynamic variant (444-459, 501-502). Multi-token chunks prepend the conv state (375-383). **Never validated**:
  Phase G G6 used `use_cache=False` only (`src/g6_patch.py` `Patcher.run`). Pitfalls: eager only
  (`_supports_* = False`, 1286-1290); hub kernels may replace the conv/relative-distance functions
  (`use_kernel_forward_from_hub`, 332, 480, 1355); the sliding window shapes depend on the chunk size. Needs GPU
  tests: one-shot vs token-by-token vs chunked (2048) prefill logits; positions > 1024 (sliding), > 8192 (log-scale
  tau).
- **Dory**: standard. Per-loop cache copies are deep-copied at the first call (526). Sliding layers in
  `DynamicSlidingWindowLayer` are correct for decode. Phase G used no cache. Needs a GPU test (one-shot vs
  incremental). vLLM reference fp32 agreement .994 / median .035 (G6 validation, fails .02).
- **Ouro**: validated in I1 (static cache == official cache. Greedy agreement ≥ .99 at all depths). Pitfall: the
  official cache concatenates on every update (O(T²) copies). Use `StaticUTCache`. bf16 logits: `lm_head` outputs
  bf16. Cast `h` and `W` to fp32 for scoring.

## 4. Hook points

Module paths assume the loaded objects used in this repo (`loops.load`, `ouro_hf.load`). `src/jkl_arch.locate()`
returns them.

| Need | TML | Dory | Ouro |
|---|---|---|---|
| text model | `model.model.language_model` (`Inkling2LoopTextModel`, 1687) | `model.model` | `model.model` |
| core layers | `tm.layers[6:18]`. Each is called P times per forward, so pass = call count per layer (as in `g6_patch.Patcher`) | `model.model.layers[8:28]`, called n times | `model.model.layers[0:48]`, called depth times |
| pre/post attention | forward-pre-hook on `layer.self_attn` (inputs are the normed query, key and value streams, kwargs `hidden_states`/`key_hidden_states`/`value_hidden_states`). Forward hook on `layer.post_attention_convolution` = attention contribution. The residual after attention is **not** materialized at block-boundary layers 6/12 (it is the attention output alone) | hooks on `layer.self_attn` (output[0]) and `layer.mlp`. The residual after attention needs `layer.post_attention_layernorm`/λ math. Easiest is a wrapper re-implementing `DoryDecoderLayer.forward` 377-393 that stores both points | hooks on `self_attn`, `input_layernorm_2`, `post_attention_layernorm_2` (sandwich outputs) |
| post-MLP / layer out | forward hook on the layer (output = new partial) | forward hook on the layer | forward hook on the layer |
| loop end (pass p) | layer 17 output at call p, plus pass-p blocks (layer-12 input at call p) | layer 27 output at call p (before the next `norm + inject`) | `model.model.norm` output at call p (= `hidden_states_list[p-1]`) |
| pre-coda | layer 18 input (final pass), plus the full `block_states`: capture the layer inputs of layers 0, 6 and 12 (last pass) | layer 28 input | n/a |
| final normalized | output of `tm.norm` (1553) | output of `model.model.norm` (last call) | output of `model.model.norm` (last call) |
| KV for (l, p) | `cache.layers[idx].keys/.values` (idx from §2), conv states `cache.layers[idx].conv_states[i]` (dict i=0..3, `[B, C, 4]`, last 4 conv inputs, updated in place by `copy_`; `CACHE` 1272-1279, 1454-1497) | `cache.layers[idx].keys/.values` | `cache.key_cache[idx]` / `StaticUTCache.k[idx]` |
| one attention call, K and V separately | wrap `cache.layers[idx].update` (returns the K,V that attention reads) or patch module global `eager_attention_forward` (looked up at call time via `ALL_ATTENTION_FUNCTIONS.get_interface(..., eager_attention_forward)`, 714-716/805-807). It must forward `position_bias`, `sinks` | wrap `cache.layers[idx].update`, or register a custom attention fn in `ALL_ATTENTION_FUNCTIONS` and set `config._attn_implementation` | wrap `past_key_value.update` for index `idx` (`StaticUTCache.update`) or a custom attention fn |
| logit lens at pass k | exact: run native `loop_num_passes=k` (or recompute the coda over all positions from pass-k states with pre-loop + pass-k blocks). The coda-skipping lens is diagnostic only | exact: native `n_recurrent_loops=k` (or rerun output layers over all positions) | exact: `lm_head(hidden_states_list[k-1])` |
| head transform for gap decomposition | `logit = 30·tanh(z/30)`, `z = W h`. The gap in **z** is exactly `(W_a-W_b)·h`. The post-softcap gap is not linear: report the z-gap plus the softcap correction, or disable | `logit_v = s_v·(W_v·h)`, so the gap = `(s_a W_a - s_b W_b)·h`, exact with effective rows | gap = `(W_a-W_b)·h`, exact |
| precision note | HF computes `lm_head` in bf16 and then `.float()` (1644), so logits are rounded to bf16 (step ≈.06 at \|z\|≈10). For exact decomposition and J1 scoring, compute `F.linear(h.float(), W.float())` | same: `super().forward(h).float()` (405) | `lm_head` output bf16 → use fp32 |

## 5. Supported vs unsupported interventions

| Intervention | TML | Dory | Ouro |
|---|---|---|---|
| per-pass cache exists natively | yes | yes (`per_loop`, the config default) | yes |
| K1: replace pass p≥2 historical K/V at selected positions with pass-1 K/V of the same physical layer, current entry untouched | **supported**: prefill prefix with cache → clone → edit `cache.layers[idx_p].keys/values[..., slots, :]` ← `cache.layers[l]` → forward the current token. **Caveat**: conv states are not KV. A KV-only swap leaves the pass-p conv channels (positions t-3..t-1) intact. Report KV-only as primary and "KV + conv states 0-3" as a sensitivity arm. Sliding layers hold only the last 1023 slots; older positions are invisible anyway | **supported** (full layers: all positions; sliding: last 1023) | **supported** (all 48 layers are shared, so every layer has pass-1 entries) |
| single-pass replacement (only pass p) | supported | supported | supported |
| prelude/coda/output layers | not shared: no pass-1 counterpart. Leave them untouched | same for input/output layers | n/a |
| replace with "deep" KV in a shallow run | artificial only (§2 hazard). No native S/D factorial | artificial | artificial (a shallow run never reads steps > S) |
| K2: swap K and V separately at one attention call with the query unchanged | supported via the update wrapper. Donor K must come from the same layer type and pass role. No RoPE, so position matching is only the relative-bias/tau position (identical when positions match) | supported. Donor K is post-RoPE at the same absolute position (required: same token length/position) | supported, same as Dory |
| K3: edit stored K/V at site j after its forward | supported for KV. **The conv state path is not patched**. y_(j+1) is unchanged by construction (j's own KV is already consumed) | supported | supported |
| L2: keep edits for subsequent decode | supported in a local incremental decode loop (edits persist in `DynamicLayer` tensors. Sliding slots persist until they leave the window). Needs GPU validation of TML incremental decode first (§3) | supported | supported (`StaticUTCache`) |
| bypass one shared sublayer at the last position | supported via a forward hook on `layer.self_attn`/`layer.mlp` returning zeros at the last position. Not natively defined at block boundaries (output = attn+mlp only) | supported, but nGPT interpolation means "zero update" ≠ "skip": skip = return the input h (needs a layer wrapper) | supported (zero sublayer output; the sandwich norm of zeros is zero) |
| native pass-k early exit | no | no | yes (`exit_at_step`) |

Unit tests (for K0, all need a GPU): no-op edit (copy pass-p onto itself), same-pass identity, empty index set,
future-token invariance (change text after t, logits at ≤t unchanged), cross-request isolation (batch 2, edit row 0
only), exact restoration from the clone, positive control (replace the K/V of a token that changes the answer,
expect a large effect). For TML also: conv-state restoration and a sliding-window slot-mapping test (prefix > 1024).

## 6. Memory and practical context (one H200, 141 GB)

KV bytes/token/attention-layer (bf16, K+V): TML 2·8·128·2 = 4 KiB. Dory 2·4·256·2 = 4 KiB. Ouro 2·16·128·2 = 8 KiB.

| Model / depth | unbounded (full) layers | KV/token | 20k tokens | sliding layers (≤1023 slots each) | weights |
|---|---|---|---|---|---|
| TML P=1..5 | 2+2P (4..12) | 16 → 48 KiB | 0.3 → 0.9 GiB | 20+10(P-1) layers ≈ 4 MiB each | **~50 GB bf16** (experts dequantized from NVFP4/MXFP8 to bf16: 24×128×3×2304×1152 ≈ 24.5B params). fp32 ≈ 100 GB, so fp32 at long context is not feasible on one card |
| Dory n=1/2/4 | 9+5(n-1) (9/14/24) | 36/56/96 KiB | 0.7/1.1/1.9 GiB | 27+15(n-1) | ~8 GB |
| Ouro d=1..4 | 48·d | 384 KiB·d | 7.3·d GiB (29 GiB at 4) | none | ~5 GB |

Teacher-forced scoring of ~20k tokens:
- **TML**: activations are the binding limit. Eager attention materializes scores `[B,24,T,T]`, the
  relative-position bias (gather into `[B,24,T,T]`), a fp32 copy with the sink column and the fp32 softmax. At
  T=20k this is ~19 GB (bf16) + ~19 GB (bias) + 2×38 GB (fp32), so one-shot 20k will likely OOM. Estimate: one-shot
  feasible up to ~8-10k. Beyond that, use query-chunked prefill with the cache (chunk 1-2k; peak ≈ 24·chunk·T·~14 B
  ≈ 10-15 GB at T=20k), which depends on §3 being validated. Logits: score with `logits_to_keep`/chunked
  `lm_head`. 20k×200k fp32 = 16 GB.
- **Dory**: sdpa/flash, so one-shot 20k fits easily (KV <2 GB, weights 8 GB). Full logits fp32 = 20k×131k×4 = 10.5 GB.
  Chunk them.
- **Ouro**: sdpa one-shot fits. With a cache at depth 4, 29 GiB KV plus 5 GB weights. Max positions 65,536.

## 7. Unknown / needs GPU test
1. TML incremental decode (single token, chunked) vs one-shot, P=1..5, including positions > 1024 and > 8192.
2. Deep-run pass-k states == native-k states (TML, Dory, Ouro) at J0 tolerance, and early-tap-with-coda-recompute == native.
3. Whether hub kernels (`kernels-community/...`) replace the TML conv / relative-distance functions at runtime
   (`use_kernel_forward_from_hub`). They would bypass Python-level patches. Conv states are `conv_states[i]` dicts
   updated in place (`CACHE` 1454-1497): snapshots must `clone()`, restores must `copy_()`.
4. Dory cached vs uncached and HF vs vLLM at long context (G6 only short prompts, fp32 median .035 > .02).
5. TML HF vs SGLang gap (§8). Until it is resolved, HF TML causal results are diagnostic (G6 rule).
6. Whether `deepcopy` of uninitialized cache layers (1467, 526) ever aliases tensors (should not: all lazy).

## 8. TML: SGLang (serving, generated all traces) vs HF port

The SGLang launch is `script/sglang_tml_server.sh`: `--inkling2-loop-num-passes P`, no `--inkling2-loop-share-cache`,
no speculative/MTP flags and no `--kv-cache-dtype`.

| Aspect | SGLang | HF | Same? |
|---|---|---|---|
| Loop schedule | prelude, core × num_passes, coda once (`SGL inkling2.py` 376-410) | 1473-1550 | yes |
| Message bank | `(*blocks[len(prelude)+1:], partial)` (391) | `block_states[..., n_pre+1:]`, previous output (1510-1511) | yes |
| Message queries order | q, k, v, mlp from `middle_cycle_cross_pass_{,kv_}queries` (`inkling2_loop.py` 37-42) | merged the same way (`conversion_mapping.py` 2928-2934, `core_model_loading.py` 823-849) | yes |
| Message gate numerics | **bf16** weights. The RMS-normed (dest, msg) pair is rounded to bf16, the down-projection output is bf16, the output fp32 (`kernels/ops/elementwise/inkling2_loop.py:message_controllers`, docstring) | fp32 norm. `down_proj` and gate projections are kept fp32 (`_keep_in_fp32_modules*`, 1294-1321) | numerically different (small) |
| Which pass's KV is cached | per pass. `cache_layer_id` = `conv_layer_id` unless `loop_share_cache` (default False) (`srt/configs/inkling2.py`). Conv states are always per visit | per pass (1515) | yes (with this launch) |
| Conv (sconv) state | per layer visit (`conv_layer_id`). Fused decode prologue updates K/V conv windows (`inkling2_attn.py` 338-417) | per cache layer copy | same semantics. Kernels differ |
| Attention sinks | `gate_sink(output, gate, lse, sinks)` after FA4 with fp32 output (`inkling2_attn.py` 553-561) | the sink column is concatenated before the softmax, and weights are cast to the query dtype before PV (113-144) | mathematically equal. HF bf16 rounds the probabilities |
| Rel-pos bias, tau | `rel_l2_clip(output_scale=tau)` and `q_l2_clip(output_scale=tau)`, tau only on full layers (319-335) | LogScaledL2Clip on full, ScaledL2Clip on sliding (558-575, 241-272) | yes |
| r / gate / sink source | projected from the **q** stream (`_project_sources` 423-441) | from `hidden_states` = q stream (718-719, 809-810, 640-643) | yes |
| K/V norm | k: L2 clip without scale, eps 1e-6. v: RMSNorm without affine, eps `rms_norm_eps` | 178-189, 67-78 | yes |
| Norm pre-affine | `pre_norm_pre_affine=False`, `final_norm_pre_affine=False` (defaults. The checkpoint has no `pre_weight`) | plain weighted RMSNorm | yes |
| Sliding window | FA window 1023 left (+ self) (`inkling2_attn.py` 241) | mask window 1024 incl. self. Cache keeps 1023 | yes (needs a >1024 test) |
| Attention residual normalize | `attn_res(..., normalize_values=True)` kernel (`attn_res_normalize_values: true`) | normalizes stacked states used as both keys and values (147-175, 927-952) | likely the same. The kernel source was not traced line by line: **verify** |
| **MoE experts** | **quantized compute**. `hf_quant_config.json`: layers 0-19 experts are NVFP4 with **required activation quantization** (per-token amax, 16-element blocks, e4m3 scales, `fouroversix_mae`). Layers 20-23 are MXFP8 with MXFP8 activations. The H200 path is `experts_sm90.fake_quantize` / `swiglu_fake_quantize` (`inkling2_moe.py` 715-770): the inputs **and** the SwiGLU hidden are quantized | experts **dequantized to bf16 at load** (`Inkling2LoopDequantizeExperts`, `core_model_loading.py` 772-816). Activations are never quantized (W4A16-equivalent) | **NO: systematic** |
| Router | bf16 weight, fp32 output (`Inkling2Gate`), fused top-k with bias, renormalize × route_scale | fp32 weight (strict keep-fp32) and fp32 input (1251-1272) | small differences that top-8 discontinuities can amplify |
| Unembed / softcap | bf16 weight, **fp32 output** (`fwd_output_dtype=float32` → `unembed_output_dtype=fp32`, `srt/layers/quantization/inkling2.py` ~43-50), softcap per shard in fp32. Padded vocab masked to −inf | bf16 matmul output **rounded to bf16** and then `.float()` (1644). Unpadded vocab | HF bf16 adds logit rounding (not in fp32 runs) |
| Residual / partials dtype | bf16 partials, fused `residual_add` | fp32 add, then cast to bf16 at the layer end (1009, 1096) | small |
| MTP | `mtp.*` weights skipped (`load_weights` 591). No speculative flags | not loaded | n/a |
| KV dtype | default (bf16 unless `--kv-cache-dtype`. The mxfp8 path only if set, `inkling2_attn.py` 466) | bf16/fp32 | yes, presumably |

Most likely causes of the .15-nat median gap (fp32 HF: greedy .959, median .168, p90 .63):
1. **NVFP4/MXFP8 activation quantization in the serving MoE** (W4A4 / W8A8 fake-quant) that HF does not
   emulate. It is model-precision independent (bf16→fp32 HF did not help: .148 → .168), it touches all 24
   layers × every pass, and top-8 routing amplifies it. This is the dominant suspect.
2. Serving's own bf16 numerics (message controllers in bf16, bf16 partials). Dory's HF-vs-vLLM bf16 reference
   gap was ~.035, so this is a plausible floor contribution of ~.03, not .15.
3. Unverified semantic details: `attn_res` normalization of values vs keys, the `message_controllers` formula
   ordering, `route_topk` tie handling. All look equivalent on paper.
4. Not a cause for G2 prompts (short): sliding-window offsets, tau (>8192 only).

Discriminating GPU tests:
- T1 (cheapest, decisive): add NVFP4 fake-quant to HF experts. Use per-token amax, 16-blocks, e4m3 block scales,
  E2M1 nearest, and choose between scales amax/6 and amax/4 by MAE per block ("four over six"). Quantize both
  the expert input and the SwiGLU hidden. Use MXFP8 (32-blocks, e8m0 scales) on layers 20-23. Rerun G6
  validation fp32. If the median falls to ≈.03 and greedy agreement to ≥.99, cause 1 is confirmed, and this
  emulation becomes the HF reference for TML J0.
- T2: depth sweep of the HF-vs-server error at P=1..5 using existing `outputs/phase_g/g2/scores_tml_p{P}.jsonl`.
  A flat error across P points to non-loop causes (quantization). Growth with P points to messages/per-pass state.
- T3: SGLang self-consistency: prompt log-probs (prefill kernels) for the greedy continuation vs the decode-time
  log-probs. This measures the serving prefill/decode gap (different kernels: compact decode prologue, routed
  MoE epilogue) that bounds any port's achievable agreement.
- T4: SGLang BF16-experts path (`_capped_swiglu`, "Only BF16 experts take this path"): serve a checkpoint
  whose experts are dequantized to bf16 with an edited `hf_quant_config`. If HF then matches, cause 1 is confirmed
  from the server side.
- T5: compare final normalized hidden states at P=1 (no messages) and P=5. Use SGLang aux hidden capture
  (`layers_to_capture`, `set_dspark_layers_to_capture`) if exposed, else skip.
- T6: long-context check (>1024, >8192 tokens) of sliding and tau once T1 passes.

Implication for K-interventions on TML: every K/V edit must also decide what happens to the 4 per-pass conv
states (§2). Interventions run in HF, so until T1 passes they are an intervention on a slightly different
numeric model than the trace writer. Report them as diagnostic (G6 rule) or run them with the T1 emulation.
