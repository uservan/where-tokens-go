"""Phase N5 throughput pilot (no outcomes): decode-step time vs batch rows for the fp32 HF engines.

Uses one Phase M7 dev writer prefix (Dory) or a dev prompt (Ouro) truncated to prompt + 64 generated tokens, repeats the
cache over B rows and times plain decode steps (sampling excluded). Writes results/phase_n/n5/bench_<model>.json.
  python src/n5_bench.py --model dory|ouro
"""
import argparse
import json
import os
import time

import torch

import jkl_arch as A

OUT = "results/phase_n/n5"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--rows", default="8,16,32,64")
    ap.add_argument("--steps", type=int, default=48)
    ap.add_argument("--ctx", default="300,1300,2300")
    a = ap.parse_args()
    torch.set_grad_enabled(False)
    from jkl_hf import Runner
    from n5_engine import Engine, repeat_cache
    R = Runner(a.model, dtype=torch.float32)
    E = Engine(R)
    V = R.tok.vocab_size
    res = dict(model=a.model, gpu=torch.cuda.get_device_name(0), D=E.D, mid=E.mid, rows={})
    g = torch.Generator().manual_seed(1)
    for ctx in map(int, a.ctx.split(",")):
        ids = torch.randint(100, min(V, 30000), (ctx,), generator=g).tolist()
        c1 = E.prefill(ids[:-1], E.D)
        for B in map(int, a.rows.split(",")):
            cache = repeat_cache(c1, B, a.model)
            x = torch.full((B, 1), ids[-1], device=R.model.device, dtype=torch.long)
            torch.cuda.synchronize()
            ts = []
            for s in range(a.steps):
                t0 = time.time()
                lg, cache = E.step(x, cache)
                torch.cuda.synchronize()
                ts.append(time.time() - t0)
                x = lg.argmax(-1, keepdim=True)
            ts = sorted(ts[4:])
            med = ts[len(ts) // 2]
            res["rows"][f"ctx{ctx}_B{B}"] = dict(ms_step=round(1000 * med, 2), row_steps_per_s=round(B / med, 1),
                                                mem_gb=round(torch.cuda.max_memory_allocated() / 1e9, 1))
            print(a.model, ctx, B, res["rows"][f"ctx{ctx}_B{B}"], flush=True)
            del cache
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
    os.makedirs(OUT, exist_ok=True)
    json.dump(res, open(f"{OUT}/bench_{a.model}.json", "w"), indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
