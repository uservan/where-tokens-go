"""Paired reasoning-trace generation with HF transformers.

For one checkpoint, loop over pass counts; for each, generate one full
response per question from the same prompt. Only the loop count changes.
Writes one JSON record per generation; resumable (skips existing keys).

Example:
  python src/generate_hf.py --model dory --dataset gsm8k --n 5 \
      --out /scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/validate
"""
import argparse
import glob
import json
import os
import time

import torch
import transformers

from data import load_questions
from loops import MODELS, get_loops, load, load_tokenizer


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=list(MODELS))
    ap.add_argument("--dataset", nargs="+", default=["gsm8k"])
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--passes", type=int, nargs="*", default=None)
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--max-new-tokens", type=int, default=16384)
    ap.add_argument("--temperature", type=float, default=0.6)
    ap.add_argument("--top-p", type=float, default=0.95)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", required=True)
    ap.add_argument("--attn", default="kernels-community/flash-attn3")
    ap.add_argument("--mem-frac", type=float, default=None,
                    help="cap this process's share of GPU memory (protects co-located runs)")
    ap.add_argument("--shard", default=None, help="i/k: only questions with index %% k == i")
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    if a.mem_frac:
        torch.cuda.set_per_process_memory_fraction(a.mem_frac)
    spec = MODELS[a.model]
    passes = a.passes or spec["passes"]
    tok = load_tokenizer(a.model)
    for ds_name in a.dataset:
        run_dataset(a, ds_name, spec, passes, tok)


def run_dataset(a, ds_name, spec, passes, tok):
    tag = "-".join(map(str, passes))
    suffix = f"_s{a.shard.replace('/', 'of')}" if a.shard else ""
    path = os.path.join(a.out, f"{a.model}_{ds_name}_p{tag}{suffix}.jsonl")
    done = set()  # resume across every file of this model x dataset, however runs were split
    for f in glob.glob(os.path.join(a.out, f"{a.model}_{ds_name}_p*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            done.add((r["qid"], r["passes"], r["seed"]))
    qs = load_questions(ds_name, a.n, seed=42)
    if a.shard:
        i, k = map(int, a.shard.split("/"))
        qs = [q for j, q in enumerate(qs) if j % k == i]
    gen_eos = transformers.GenerationConfig.from_pretrained(spec["repo"]).eos_token_id
    gen_eos = gen_eos if isinstance(gen_eos, list) else [gen_eos]
    eos_ids = {t for t in [tok.eos_token_id, *gen_eos] if t is not None}
    print(f"[eos] {sorted(eos_ids)} pad={tok.pad_token_id}", flush=True)

    for n in passes:
        todo = [q for q in qs if (q["qid"], n, a.seed) not in done]
        if not todo:
            print(f"[skip] {ds_name} passes={n} already done", flush=True)
            continue
        model = load(a.model, n, attn=a.attn)
        print(f"[load] {a.model} {ds_name} passes={n} loops={get_loops(model, a.model)}", flush=True)
        def generate(batch, seed):
            """Generate for a batch; on CUDA OOM split it in half and retry each half."""
            prompts = [tok.apply_chat_template([{"role": "user", "content": q["prompt_text"]}],
                                               tokenize=False, add_generation_prompt=True)
                       for q in batch]
            enc = tok(prompts, return_tensors="pt", padding=True, add_special_tokens=False).to("cuda")
            torch.manual_seed(seed)
            try:
                with torch.no_grad():
                    out = model.generate(**enc, max_new_tokens=a.max_new_tokens, do_sample=True,
                                         temperature=a.temperature, top_p=a.top_p,
                                         pad_token_id=tok.pad_token_id)
                return list(zip(batch, out[:, enc.input_ids.shape[1]:].cpu()))
            except torch.OutOfMemoryError:
                del enc
                torch.cuda.empty_cache()
                if len(batch) == 1:
                    print(f"[oom] {ds_name} passes={n} qid={batch[0]['qid']} skipped", flush=True)
                    return []
                h = len(batch) // 2
                print(f"[oom] {ds_name} passes={n} splitting batch of {len(batch)}", flush=True)
                return generate(batch[:h], seed) + generate(batch[h:], seed + 7919)

        for b in range(0, len(todo), a.batch_size):
            batch = todo[b:b + a.batch_size]
            torch.cuda.reset_peak_memory_stats()
            t0 = time.time()
            pairs = generate(batch, a.seed + b)
            dt = time.time() - t0
            batch = [q for q, _ in pairs]
            gen = [g for _, g in pairs]
            total_new = 0
            with open(path, "a") as f:
                for q, g in zip(batch, gen):
                    ids = g.tolist()
                    # trim trailing padding
                    while ids and ids[-1] == tok.pad_token_id and tok.pad_token_id not in eos_ids:
                        ids.pop()
                    stop = "eos" if any(t in eos_ids for t in ids) else "length"
                    if stop == "eos":
                        cut = next(i for i, t in enumerate(ids) if t in eos_ids)
                        ids = ids[:cut + 1]
                    total_new += len(ids)
                    rec = {
                        "model": a.model, "repo": spec["repo"], "passes": n,
                        "qid": q["qid"], "dataset": q["dataset"], "revision": q["revision"],
                        "prompt_hash": q["prompt_hash"], "meta": q["meta"], "gold": q["answer"],
                        "seed": a.seed, "temperature": a.temperature, "top_p": a.top_p,
                        "max_new_tokens": a.max_new_tokens, "backend": "hf", "attn": a.attn,
                        "sinkhorn_graphed": a.model == "sensenova",
                        "transformers": transformers.__version__, "torch": torch.__version__,
                        "n_gen_tokens": len(ids), "stop_reason": stop,
                        "raw": tok.decode(ids, skip_special_tokens=False),
                        "batch_seconds": round(dt, 1),
                        "peak_gb": round(torch.cuda.max_memory_allocated() / 1e9, 1),
                    }
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(f"[gen] {ds_name} passes={n} batch={b // a.batch_size} n={len(batch)} "
                  f"tokens={total_new} {total_new / max(dt, 1e-6):.1f} tok/s {dt:.0f}s", flush=True)
        del model
        torch.cuda.empty_cache()


if __name__ == "__main__":
    main()
