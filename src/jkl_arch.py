"""Phase J/K/L architecture map (K0): locate core / post-core / norm / head modules and per-pass cache slots.

Derived from code reading (docs/k0_cache_map.md); every claim marked needs_gpu_test there must pass J0/K0 before
causal use. Import-safe without a GPU: torch is imported lazily inside functions.

Passes are 1-based throughout (pass 1 = first pass through the shared core).
"""

ARCH = {
    "tml": dict(
        n_layers=24, core=(6, 18), pre=(0, 6), post=(18, 24), depths=[1, 2, 3, 4, 5],
        kv_per_pass=True,
        kv_layer_key="cache.layers[l] for pass 1 and every non-core layer; core layer l (6<=l<18) at pass p>=2 -> "
                     "cache.layers[24 + (p-2)*12 + (l-6)] (appended deep copies, modeling_inkling2_loop.py 1464-1467, "
                     "offset 1515). Each cache layer also holds 4 conv states (K-sconv, V-sconv, post-attn conv, "
                     "post-MLP conv), per pass.",
        rope_in_cache="none",  # no RoPE: relative bias from the query stream + log-scale tau (full layers) + sconv
        k_content="post short-conv (kernel 4, dynamic taps on full layers), post L2 clip",
        v_content="post short-conv, RMS-normalized (no gamma)",
        kv_heads=8, q_heads=24, head_dim=128, sliding_window=1024, full_layers=[5, 11, 17, 23],
        non_kv_state="conv_states[0..3] per cache layer (last 4 conv inputs), per pass",
        coda_after_each_pass=False,  # coda + final_input + norm + head run once after the last pass
        early_tap_equals_native_shallow=True,  # only if the coda is recomputed over all positions from pass-k states
        head="logits = 30*tanh(W h / 30); W untied, no bias; exact gap decomposition only pre-softcap (z = W h)",
        attn_impl="eager only (per-token sinks)",
        supported=dict(
            per_pass_cache=True, replace_late_with_pass1_kv=True, single_pass_replace=True,
            kv_swap_one_call=True, k_only=True, v_only=True, site_kv_edit=True, keep_edits_for_decode=True,
            native_early_exit=False, logit_lens_native=True, logit_lens_skip_coda=False,
            exact_gap_decomposition=False, exact_gap_decomposition_pre_softcap=True,
            sublayer_bypass=True, incremental_decode_validated=False,
        ),
        notes=("KV-only edits leave the conv-state channels (tokens j+1..j+3) intact: report KV-only and KV+conv arms. "
               "Sliding layers keep only the last 1023 slots. HF experts are dequantized bf16 while the SGLang server "
               "runs NVFP4/MXFP8 activation-quantized MoE (likely source of the .15-nat G6 gap). HF lm_head output is "
               "bf16-rounded: score in fp32. Cache built at one depth is silently accepted at another (artificial)."),
    ),
    "dory": dict(
        n_layers=36, core=(8, 28), pre=(0, 8), post=(28, 36), depths=[1, 2, 4],
        kv_per_pass=True,
        kv_layer_key="cache.layers[l] for loop 1 and non-recurrent layers; recurrent layer l (8<=l<28) at loop p>=2 "
                     "-> cache.layers[36 + (p-2)*20 + (l-8)] (recurrent_kv_cache_mode='per_loop', modeling_dory.py "
                     "519-526, 540-546)",
        rope_in_cache="post",
        k_content="L2-normalized, then RoPE (theta 1e4 sliding / 1e7 full)",
        v_content="raw v_proj",
        kv_heads=4, q_heads=16, head_dim=256, sliding_window=1024, full_layers=[3, 7, 11, 15, 19, 23, 27, 31, 35],
        non_kv_state=None,
        coda_after_each_pass=False,
        early_tap_equals_native_shallow=True,  # with output layers recomputed over all positions
        head="logits = (W h) * logit_scale * (1/initializer_range); gap = (s_a W_a - s_b W_b) . h exactly",
        attn_impl="eager/sdpa/flash",
        supported=dict(
            per_pass_cache=True, replace_late_with_pass1_kv=True, single_pass_replace=True,
            kv_swap_one_call=True, k_only=True, v_only=True, site_kv_edit=True, keep_edits_for_decode=True,
            native_early_exit=False, logit_lens_native=True, logit_lens_skip_coda=False,
            exact_gap_decomposition=True, exact_gap_decomposition_pre_softcap=True,
            sublayer_bypass=True, incremental_decode_validated=False,
        ),
        notes=("Each loop input = norm(h) + norm(prelude_out) (loop 1 gets 2*norm(prelude)). nGPT interpolation "
               "residuals: 'skip sublayer' = return input, not zero update. last_loop cache mode would break per-pass "
               "semantics; config and vLLM use per_loop."),
    ),
    "ouro": dict(
        n_layers=48, core=(0, 48), pre=(0, 0), post=(48, 48), depths=[1, 2, 3, 4],
        kv_per_pass=True,
        kv_layer_key="(p-1)*48 + l in UniversalTransformerCache.key_cache/value_cache or ouro_hf.StaticUTCache.k/v "
                     "(modeling_ouro.py 339-344)",
        rope_in_cache="post",
        k_content="RoPE (theta 1e6) applied to k_proj",
        v_content="raw v_proj",
        kv_heads=16, q_heads=16, head_dim=128, sliding_window=None, full_layers=list(range(48)),
        non_kv_state=None,
        coda_after_each_pass=True,  # no coda; final norm runs after every step and feeds the next step
        early_tap_equals_native_shallow=True,
        head="logits = W h (untied, no bias); gap = (W_a - W_b) . h exactly",
        attn_impl="eager/sdpa",
        supported=dict(
            per_pass_cache=True, replace_late_with_pass1_kv=True, single_pass_replace=True,
            kv_swap_one_call=True, k_only=True, v_only=True, site_kv_edit=True, keep_edits_for_decode=True,
            native_early_exit=True, logit_lens_native=True, logit_lens_skip_coda=True,
            exact_gap_decomposition=True, exact_gap_decomposition_pre_softcap=True,
            sublayer_bypass=True, incremental_decode_validated=True,  # I1: static cache == official cache
        ),
        notes=("Shipped early_exit_threshold=1.0 selects the last step in practice; use exit_at_step=k-1 for an "
               "explicit readout, never use_weighted_exit. Requires envs/ouro (transformers 4.56.2). The official "
               "cache concatenates on every update; use ouro_hf.StaticUTCache."),
    ),
}

KV_BYTES_PER_TOKEN_LAYER = {"tml": 2 * 8 * 128 * 2, "dory": 2 * 4 * 256 * 2, "ouro": 2 * 16 * 128 * 2}


def cache_index(key, layer, pass_):
    """Cache-layer index holding (physical layer, 1-based pass). Non-core layers only have pass 1."""
    a = ARCH[key]
    s, e = a["core"]
    if key == "ouro":
        return (pass_ - 1) * a["n_layers"] + layer
    if pass_ == 1:
        return layer
    if not s <= layer < e:
        raise ValueError(f"{key}: layer {layer} is not shared, it has no pass {pass_}")
    return a["n_layers"] + (pass_ - 2) * (e - s) + (layer - s)


def n_cache_layers(key, depth):
    a = ARCH[key]
    s, e = a["core"]
    if key == "ouro":
        return a["n_layers"] * depth
    return a["n_layers"] + (depth - 1) * (e - s)


def kv_bytes_per_token(key, depth):
    """bf16 K+V bytes per token in layers whose cache grows with context (full attention)."""
    a = ARCH[key]
    s, e = a["core"]
    full = a["full_layers"]
    n = len(full) + (depth - 1) * sum(s <= l < e for l in full)
    return n * KV_BYTES_PER_TOKEN_LAYER[key]


def _text_model(model, key):
    want = {"tml": "Inkling2LoopTextModel", "dory": "DoryModel", "ouro": "OuroModel"}[key]
    for m in model.modules():
        if type(m).__name__ == want:
            return m
    raise RuntimeError(f"{want} not found")


def locate(model, key):
    """-> dict(text, layers, pre, core, post, final_norm, lm_head, extra) on a loaded HF model."""
    tm = _text_model(model, key)
    s, e = ARCH[key]["core"]
    if key == "tml":
        c = tm.config
        s, e = c.loop_layer_index_start, c.loop_layer_index_end
    elif key == "dory":
        c = tm.config
        s, e = c.n_input_layers, c.n_input_layers + c.n_recurrent_layers
    L = list(tm.layers)
    extra = {}
    if key == "tml":
        extra = dict(final_input=tm.final_input, message_input=tm.message_input, softcap=model.logit_softcap)
    elif key == "ouro":
        extra = dict(early_exit_gate=tm.early_exit_gate)
    return dict(text=tm, layers=L, pre=L[:s], core=L[s:e], post=L[e:], core_range=(s, e),
                final_norm=tm.norm, lm_head=model.lm_head, extra=extra)


def get_depth(model, key):
    tm = _text_model(model, key)
    return {"tml": lambda: tm.config.loop_num_passes, "dory": lambda: tm.config.n_recurrent_loops,
            "ouro": lambda: tm.total_ut_steps}[key]()


def pass_kv(cache, key, layer, pass_):
    """(K, V) tensors stored for (layer, pass). TML/Dory: DynamicCache layers; Ouro: official or StaticUTCache.
    Sliding layers hold only the last window-1 slots: absolute position = cumulative_length - K.shape[-2] + slot."""
    i = cache_index(key, layer, pass_)
    if key == "ouro":
        if hasattr(cache, "k") and hasattr(cache, "len"):  # ouro_hf.StaticUTCache
            return cache.k[i, :, :, :cache.len], cache.v[i, :, :, :cache.len]
        return cache.key_cache[i], cache.value_cache[i]
    lay = cache.layers[i]
    return lay.keys, lay.values


def conv_states(cache, key, layer, pass_):
    """TML only: dict {0: K-sconv, 1: V-sconv, 2: post-attn conv, 3: post-MLP conv} of [B, C, 4] tensors."""
    if key != "tml":
        return {}
    return cache.layers[cache_index(key, layer, pass_)].conv_states


def snapshot(cache, key, depth):
    """Deep clone of every K/V (and TML conv state) for exact restoration after an edit."""
    snap = []
    for i in range(n_cache_layers(key, depth)):
        if key == "ouro" and not hasattr(cache, "layers"):
            snap.append((cache.key_cache[i].clone(), cache.value_cache[i].clone(), None))
            continue
        if key == "ouro":
            snap.append((cache.k[i].clone(), cache.v[i].clone(), None))
            continue
        lay = cache.layers[i]
        cs = {j: (t.clone() if t is not None else None) for j, t in getattr(lay, "conv_states", {}).items()} or None
        snap.append((lay.keys.clone(), lay.values.clone(), cs))
    return snap


def restore(cache, key, snap):
    for i, (k, v, cs) in enumerate(snap):
        if key == "ouro" and not hasattr(cache, "layers"):
            cache.key_cache[i], cache.value_cache[i] = k.clone(), v.clone()
            continue
        if key == "ouro":
            cache.k[i].copy_(k)
            cache.v[i].copy_(v)
            continue
        lay = cache.layers[i]
        lay.keys, lay.values = k.clone(), v.clone()
        if cs:
            for j, t in cs.items():
                if t is not None:
                    lay.conv_states[j].copy_(t)  # in place: static address


def replace_with_pass1(cache, key, layer, pass_, slots, k=True, v=True):
    """Overwrite stored K and/or V of (layer, pass_) at cache slots with the pass-1 entries of the same layer.
    Caller guarantees `slots` excludes the current position (edit between forwards)."""
    import torch
    K1, V1 = pass_kv(cache, key, layer, 1)
    Kp, Vp = pass_kv(cache, key, layer, pass_)
    idx = torch.as_tensor(slots, device=Kp.device, dtype=torch.long)
    if k:
        Kp[..., idx, :] = K1[..., idx, :]
    if v:
        Vp[..., idx, :] = V1[..., idx, :]


def readout(model, key, h, fp32=True):
    """Native head applied to a final-normalized state h (TML: post final_input+norm; Dory/Ouro: post norm).
    fp32=True avoids the bf16 rounding of HF lm_head outputs."""
    import torch.nn.functional as F
    W = model.lm_head.weight
    z = F.linear(h.float(), W.float()) if fp32 else model.lm_head.__class__.forward(model.lm_head, h).float()
    if key == "tml":
        c = model.logit_softcap.softcap
        return (z / c).tanh() * c
    if key == "dory":
        if fp32:
            lh = model.lm_head
            z = z * (lh.logit_scale.float() * lh.logit_scale_factor)
        return z
    return z


def gap_direction(model, key, a, b):
    """fp32 direction d with logit_a - logit_b == d . h exactly (TML: of the pre-softcap z gap)."""
    lh = model.lm_head
    W = lh.weight.float()
    if key == "dory":
        s = lh.logit_scale.float() * lh.logit_scale_factor
        return s[a] * W[a] - s[b] * W[b]
    return W[a] - W[b]


__all__ = ["ARCH", "cache_index", "n_cache_layers", "kv_bytes_per_token", "locate", "get_depth", "pass_kv",
           "conv_states", "snapshot", "restore", "replace_with_pass1", "readout", "gap_direction"]
