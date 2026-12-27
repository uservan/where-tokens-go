"""Shared helpers: checkpoint registry and loop-count control for HF models."""
import torch
from transformers import (AutoConfig, AutoModelForCausalLM,
                          AutoModelForImageTextToText, AutoTokenizer)

MODELS = {
    "dory": {
        "repo": "nvidia/NVIDIA-Nemotron-Labs-Dory1.0-4B-BF16",
        "passes": [1, 2, 4],
        "auto": AutoModelForCausalLM,
    },
    "sensenova": {  # needs envs/sensenova (transformers==5.18.0)
        "repo": "sensenova/SenseNova-Loop-9B",
        "passes": [1, 2, 3, 4],
        "auto": AutoModelForCausalLM,
    },
    "tml": {
        "repo": "thinkingmachines/TML-d24-varloop-research",
        "passes": [1, 2, 3, 4, 5],
        "auto": AutoModelForImageTextToText,
    },
}


def set_loops(cfg, key, n):
    if key == "dory":
        cfg.n_recurrent_loops = n
    elif key == "sensenova":
        cfg.loop_settings["eval_count"] = n
        cfg.loop_settings["counts"] = [n]  # remote code requires counts == [eval_count]
    elif key == "tml":
        # HF reads loop_num_passes; loop_config is parsed only once at init.
        cfg.text_config.loop_num_passes = n
    else:
        raise KeyError(key)


def get_loops(model, key):
    c = model.config
    if key == "dory":
        return c.n_recurrent_loops
    if key == "sensenova":
        return c.loop_settings["eval_count"]
    return c.text_config.loop_num_passes


def load(key, n, device="cuda", attn="kernels-community/flash-attn3", dtype=torch.bfloat16):
    spec = MODELS[key]
    if key == "tml" and "flash" in attn:
        attn = "eager"  # Inkling2Loop supports neither flash-attn nor SDPA in HF (per-token sinks)
    if dtype == torch.float32 and "flash" in attn:
        attn = "sdpa"  # flash-attention kernels have no fp32 path
    cfg = AutoConfig.from_pretrained(spec["repo"], trust_remote_code=True)
    set_loops(cfg, key, n)
    model = spec["auto"].from_pretrained(
        spec["repo"], config=cfg, dtype=dtype, device_map=device,
        trust_remote_code=True, attn_implementation=attn)
    model.eval()
    assert get_loops(model, key) == n, (key, n, get_loops(model, key))
    if key == "sensenova":
        # mHC sinkhorn = ~80 tiny kernels per call, ~100 calls per token -> launch-bound.
        # CUDA-graph it (verified: greedy outputs token-identical, ~2x faster).
        import sys
        mod = sys.modules[type(model).__module__]
        if not getattr(mod, "_sinkhorn_graphed", False):
            mod.sinkhorn = torch.compile(mod.sinkhorn, backend="cudagraphs", dynamic=False)
            mod._sinkhorn_graphed = True
    return model


def load_tokenizer(key):
    tok = AutoTokenizer.from_pretrained(MODELS[key]["repo"], trust_remote_code=True)
    tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    return tok
