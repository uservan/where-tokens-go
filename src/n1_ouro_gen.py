"""Phase N1 Ouro writer traces (no serving engine supports Ouro: vLLM 0.35 has no Ouro model; the official remote-code
forward is the native runtime, as in Phases I-M). ouro_hf.decode_pool (official model, preallocated cache with the
official layout, validated in I1) at each depth, bf16, T .6, top-p .95, cap 8192, writer seed 14191; prompt = official
chat template + '<think>\\n' (as Phase I). Then the deterministic prefix selection.
  bash script/run_hf_ouro.sh GPU TAG 'n1_ouro_gen.py --depth 4 --limit 8' 'n1_ouro_gen.py --depth 4'
"""
import argparse
import json
import os
import sys
import time

import torch

sys.path.insert(0, os.path.dirname(__file__))
import ouro_hf as O  # noqa: E402
from n1_common import GEN_CAP, WRITER_SEED, done_keys, gen_path, gen_seed, key, panel  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--bmax", type=int, default=48)
    a = ap.parse_args()
    P = a.depth
    torch.set_grad_enabled(False)
    model, tok = O.load(P)
    eos = {tok.convert_tokens_to_ids("<|im_end|>")}
    think = tok("<think>\n", add_special_tokens=False)["input_ids"]
    end_id = tok.convert_tokens_to_ids("</think>")
    path = gen_path("ouro", P)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    done = done_keys(path)
    Q = panel()[:a.limit] if a.limit else panel()
    jobs = [(q, key(lane="n1w", model="ouro", depth=P, qid=q["qid"], seed=WRITER_SEED, cap=GEN_CAP)) for q in Q]
    jobs = [(q, k) for q, k in jobs if k not in done]
    print(f"[n1 ouro gen p{P}] todo={len(jobs)}", flush=True)
    pr = [O.prompt_ids(tok, q["prompt_text"]) + think for q, _ in jobs]
    seeds = [gen_seed("n1w", "ouro", P, q["qid"], WRITER_SEED) for q, _ in jobs]
    t0, ntok = time.time(), 0
    kv = max(8.0, torch.cuda.mem_get_info()[0] / 1e9 - 14) * 1e9
    with open(path, "a") as fh:
        for i, o, f in O.decode_pool(model, P, pr, seeds, GEN_CAP, eos, kv, a.bmax,
                                     log=lambda s: print(f"[n1 ouro gen p{P}] {s}", flush=True)):
            q, k = jobs[i]
            ntok += len(o)
            fh.write(json.dumps(dict(key=k, model="ouro", P=P, qid=q["qid"], task=q["task"], seed=WRITER_SEED,
                                     sampler_seed=seeds[i], prompt_ids=pr[i], finish=f, ids=o, n_gen=len(o),
                                     closed=end_id in o, t_sec=round(time.time() - t0, 2))) + "\n")
            fh.flush()
    dt = time.time() - t0
    print(f"[n1 ouro gen p{P}] done {len(jobs)} jobs tokens={ntok} {dt / 60:.1f} min ({ntok / max(dt, 1e-6):.0f} tok/s)", flush=True)
    if not a.limit:
        import n1_serve
        return n1_serve.task_select(argparse.Namespace(model="ouro", depth=P, limit=0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
