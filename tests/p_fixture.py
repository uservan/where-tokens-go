"""Tiny deterministic random-weight Dory / Ouro fixtures (CPU, fp32) for lane PB tests.

Same HF classes and cache code as the real checkpoints (Dory: transformers 5 DoryForCausalLM with per-loop caches and
a sliding window of 8 so sliding-layer slot arithmetic is exercised; Ouro: the official remote code with 2 shared
layers x 4 UT steps), real tokenizers, random weights (seed 0). Loaded through jkl_hf.Runner by patching its loaders,
so the code under test is exactly the production path.
"""
import os
import sys

import torch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("HF_HOME", "/scratch/pioneer/jobs/wxy320/huggingface")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("OURO_DEV", "cpu")


def tiny_dory(D=4, window=8):
    from transformers import AutoTokenizer
    from transformers.models.dory.configuration_dory import DoryConfig
    from transformers.models.dory.modeling_dory import DoryForCausalLM
    import loops
    tok = AutoTokenizer.from_pretrained(loops.MODELS["dory"]["repo"], trust_remote_code=True)
    cfg = DoryConfig(vocab_size=len(tok), hidden_size=64, intermediate_size=96, num_attention_heads=4,
                     num_key_value_heads=2, head_dim=16, num_hidden_layers=7, n_input_layers=2, n_output_layers=2,
                     n_recurrent_loops=D, sliding_window=window, max_position_embeddings=4096,
                     layer_types=["sliding_attention", "full_attention", "sliding_attention", "full_attention",
                                  "sliding_attention", "sliding_attention", "full_attention"])
    cfg._attn_implementation = "sdpa"
    torch.manual_seed(0)
    model = DoryForCausalLM(cfg).float().eval()
    with torch.no_grad():
        for n, p_ in model.named_parameters():  # larger random weights -> non-trivial attention patterns
            if p_.dim() >= 2:
                p_.normal_(0, 0.15)
    return model, tok


def tiny_ouro(D=4):
    from transformers import AutoConfig, AutoModelForCausalLM, AutoTokenizer
    import ouro_hf
    cfg = AutoConfig.from_pretrained(ouro_hf.REPO, revision=ouro_hf.REVISION, trust_remote_code=True)
    cfg.num_hidden_layers, cfg.hidden_size, cfg.intermediate_size = 2, 64, 96
    cfg.num_attention_heads, cfg.num_key_value_heads, cfg.head_dim = 4, 4, 16
    cfg.layer_types = ["full_attention"] * 2
    cfg.max_window_layers = 2
    cfg.total_ut_steps = D
    torch.manual_seed(0)
    model = AutoModelForCausalLM.from_config(cfg, trust_remote_code=True, attn_implementation="sdpa",
                                             torch_dtype=torch.float32).float().eval()
    with torch.no_grad():
        for n, p_ in model.named_parameters():
            if p_.dim() >= 2:
                p_.normal_(0, 0.15)
    tok = AutoTokenizer.from_pretrained(ouro_hf.REPO, revision=ouro_hf.REVISION)
    return model, tok


def runner(m, D=4):
    """jkl_hf.Runner on the tiny model (loaders patched)."""
    import jkl_hf
    if m == "dory":
        import loops
        model, tok = tiny_dory(D)
        old = loops.load, loops.load_tokenizer
        loops.load = lambda *a, **k: model
        loops.load_tokenizer = lambda *a, **k: tok
        try:
            R = jkl_hf.Runner("dory", dtype=torch.float32)
        finally:
            loops.load, loops.load_tokenizer = old
    else:
        import ouro_hf
        model, tok = tiny_ouro(D)
        old = ouro_hf.load
        ouro_hf.load = lambda *a, **k: (model, tok)
        try:
            R = jkl_hf.Runner("ouro", dtype=torch.float32)
        finally:
            ouro_hf.load = old
    return R


def is_ouro_env():
    import transformers
    return transformers.__version__.startswith("4.")
