"""Phase I §I7 matched-batching latency on this server (model x depth), identical requests at every depth.
prefill: 32 concurrent requests of the same 2,048-token prompt prefix variants (distinct first token, no cache reuse),
         1 new token; decode: 32 concurrent requests, 256-token prompt, exactly 512 new tokens (EOS ignored).
Reports wall seconds, prefill tokens/s, decode tokens/s and realized core passes per token (depth x looped block).
  -> outputs/phase_i/gen/bench_{m}_p{P}.jsonl (one row per repetition, 3 repetitions after one warm-up)
"""
import argparse
import concurrent.futures as cf
import json
import time

import requests

from i_common import GEN

CORE = {"tml": "loop_num_passes x looped block", "dory": "n_recurrent_loops x recurrent block"}


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    a = ap.parse_args()
    from g_gen_util import Client
    c = Client(a.model, a.backend, a.port)
    base = c.enc(" ".join(["The quick brown fox jumps over the lazy dog."] * 400))

    def req(ids, n):
        if a.backend == "sglang":
            body = {"input_ids": ids, "sampling_params": {"temperature": 0.0, "max_new_tokens": n, "ignore_eos": True}}
            r = requests.post(f"{c.url}/generate", json=body, timeout=3600).json()
            return len(r["output_ids"])
        body = {"model": c.served, "prompt": ids, "temperature": 0.0, "max_tokens": n, "ignore_eos": True, "return_token_ids": True}
        r = requests.post(f"{c.url}/v1/completions", json=body, timeout=3600).json()
        return len(r["choices"][0]["token_ids"])

    def wave(kind, rep):
        if kind == "prefill":
            jobs = [([1000 + 37 * i + rep] + base[:2047], 1) for i in range(32)]
        else:
            jobs = [([2000 + 37 * i + rep] + base[:255], 512) for i in range(32)]
        t0 = time.time()
        with cf.ThreadPoolExecutor(32) as ex:
            outs = list(ex.map(lambda j: req(*j), jobs))
        dt = time.time() - t0
        ntok = sum(len(j[0]) for j in jobs) if kind == "prefill" else sum(outs)
        return dict(model=a.model, P=a.depth, kind=kind, rep=rep, batch=32, wall_sec=round(dt, 3), tokens=ntok,
                    tok_per_sec=round(ntok / dt, 1), realized_core_passes=a.depth, core=CORE[a.model])
    rows = []
    for kind in ("prefill", "decode"):
        wave(kind, 99)  # warm-up
        for rep in range(3):
            rows.append(wave(kind, rep))
            print(rows[-1], flush=True)
    with open(f"{GEN}/bench_{a.model}_p{a.depth}.jsonl", "a") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
