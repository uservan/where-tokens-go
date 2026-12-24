"""Smoke test: load one looped checkpoint, set the loop count via config,
generate a short continuation for each depth, and log speed / memory.

Usage: python smoke_load.py {dory|sensenova|tml}
"""
import json
import sys
import time
import traceback

import torch
from transformers import AutoConfig, AutoModelForCausalLM, AutoModelForImageTextToText, AutoTokenizer

MODELS = {
    "dory": ("nvidia/NVIDIA-Nemotron-Labs-Dory1.0-4B-BF16", [1, 2, 4]),
    "sensenova": ("sensenova/SenseNova-Loop-9B", [1, 2, 3, 4]),
    "tml": ("thinkingmachines/TML-d24-varloop-research", [1, 2, 3, 4, 5]),
}
QUESTION = ("Natalia sold clips to 48 of her friends in April, and then she sold half "
            "as many clips in May. How many clips did Natalia sell altogether in April and May?")


def set_loops(cfg, key, n):
    if key == "dory":
        cfg.n_recurrent_loops = n
    elif key == "sensenova":
        ls = getattr(cfg, "loop_settings", None)
        ls["eval_count"] = n
        ls["counts"] = [n]  # remote code requires counts == [eval_count]
    elif key == "tml":
        # HF reads loop_num_passes; loop_config is only parsed once at init.
        cfg.text_config.loop_num_passes = n


def main(key):
    repo, depths = MODELS[key]
    tok = AutoTokenizer.from_pretrained(repo, trust_remote_code=True)
    msgs = [{"role": "user", "content": QUESTION}]
    prompt = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    ids = tok(prompt, return_tensors="pt").input_ids.cuda()
    results = []
    for n in depths:
        rec = {"model": key, "passes": n}
        try:
            cfg = AutoConfig.from_pretrained(repo, trust_remote_code=True)
            set_loops(cfg, key, n)
            t0 = time.time()
            auto_cls = AutoModelForImageTextToText if key == "tml" else AutoModelForCausalLM
            model = auto_cls.from_pretrained(
                repo, config=cfg, dtype=torch.bfloat16, device_map="cuda",
                trust_remote_code=True)
            rec["load_s"] = round(time.time() - t0, 1)
            rec["class"] = type(model).__name__
            rec["loop_attr"] = (getattr(model.config, "loop_settings", None) if key == "sensenova"
                                else getattr(getattr(model.config, "text_config", model.config),
                                             "loop_num_passes", None) if key == "tml"
                                else getattr(model.config, "n_recurrent_loops", None))
            torch.cuda.reset_peak_memory_stats()
            torch.cuda.synchronize()
            t0 = time.time()
            out = model.generate(ids, max_new_tokens=128, do_sample=False)
            torch.cuda.synchronize()
            dt = time.time() - t0
            new = out.shape[1] - ids.shape[1]
            rec.update(new_tokens=new, tok_per_s=round(new / dt, 1),
                       peak_gb=round(torch.cuda.max_memory_allocated() / 1e9, 1),
                       text=tok.decode(out[0, ids.shape[1]:], skip_special_tokens=False)[:300])
            del model
            torch.cuda.empty_cache()
        except Exception as e:
            rec["error"] = f"{type(e).__name__}: {e}"[:800]
            rec["trace"] = traceback.format_exc()[-1500:]
        print(json.dumps(rec, ensure_ascii=False), flush=True)
        results.append(rec)
        if "error" in rec and n == depths[0]:
            break  # loading itself is broken; no point trying other depths


if __name__ == "__main__":
    main(sys.argv[1])
