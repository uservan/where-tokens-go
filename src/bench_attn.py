"""Compare attention backends for batched decoding: speed + greedy agreement.

Usage: python src/bench_attn.py MODEL PASSES IMPL [IMPL ...]
"""
import sys
import time

import torch

from data import load_questions
from loops import MODELS, load_tokenizer, set_loops
from transformers import AutoConfig


def run(key, n, impl, prompts, tok, new=256):
    spec = MODELS[key]
    cfg = AutoConfig.from_pretrained(spec["repo"], trust_remote_code=True)
    set_loops(cfg, key, n)
    model = spec["auto"].from_pretrained(spec["repo"], config=cfg, dtype=torch.bfloat16,
                                         device_map="cuda", trust_remote_code=True,
                                         attn_implementation=impl).eval()
    enc = tok(prompts, return_tensors="pt", padding=True, add_special_tokens=False).to("cuda")
    torch.cuda.reset_peak_memory_stats()
    torch.cuda.synchronize()
    t0 = time.time()
    with torch.no_grad():
        out = model.generate(**enc, max_new_tokens=new, min_new_tokens=new, do_sample=False,
                             pad_token_id=tok.pad_token_id)
    torch.cuda.synchronize()
    dt = time.time() - t0
    gen = out[:, enc.input_ids.shape[1]:]
    print(f"{key} p={n} {impl:40s} {gen.numel() / dt:8.1f} tok/s  {dt:6.1f}s  "
          f"peak {torch.cuda.max_memory_allocated() / 1e9:.1f} GB", flush=True)
    del model
    torch.cuda.empty_cache()
    return gen.cpu()


def main():
    key, n, impls = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
    tok = load_tokenizer(key)
    qs = load_questions("math500", 16)
    prompts = [tok.apply_chat_template([{"role": "user", "content": q["prompt_text"]}],
                                       tokenize=False, add_generation_prompt=True) for q in qs]
    ref = None
    for impl in impls:
        try:
            g = run(key, n, impl, prompts, tok)
        except Exception as e:
            print(f"{impl}: FAILED {type(e).__name__}: {str(e)[:300]}", flush=True)
            continue
        if ref is None:
            ref = g
        else:
            same = (g == ref).float().mean().item()
            first_diff = [(r != x).nonzero()[0].item() if (r != x).any() else -1 for r, x in zip(ref, g)]
            print(f"   token agreement vs {impls[0]}: {same:.3f}; first divergence per row: {first_diff}")


if __name__ == "__main__":
    main()
