"""Phase F §4 (F2): score frozen repeat-opportunity sites at one loop depth (GPU lane, one server).

For each frozen site (src/f2_sites.py) the input is the identical token-id prefix ids[:pos] at every depth; one next-token
step at temperature 1.0 returns RAW log-probabilities:
  * TML / SGLang: exact gather for candidate ids (token_ids_logprob) - 4/8/16-gram candidates, the observed token and
    the end-of-reasoning token - plus the top-50 list (top-1 and an approximate entropy, labeled approximate)
  * Dory / vLLM 0.35: no candidate gather -> top-4096 list (server --max-logprobs 4096, ids via
    return_tokens_as_token_ids); a candidate outside the list is recorded as missing with upper bound = the smallest
    listed log-prob (never as zero probability)
Sampler check (bins 0/4/8/12, depths 1 and deepest only): 32 fresh one-token samples at the real decoding settings
(T 0.6, top-p 0.95), to compare empirical repeat frequency with the predicted sampler mass.
  bash script/run_v3.sh G PORT tml 3 f2tml3 'f2_score.py'    -> outputs/phase_f/repeat_probability/scores_{m}_p{P}.jsonl
"""
import argparse
import concurrent.futures as cf
import json
import math
import os
import threading
import time

import requests
from transformers import AutoTokenizer

from force_answer import DEEP
from loops import MODELS

OUT = "outputs/phase_f/repeat_probability"
END = {"tml": "<|end_message|>", "dory": "</think>"}
TOPK = {"tml": 50, "dory": 4096}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--backend", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--concurrency", type=int, default=24)
    ap.add_argument("--nsamp", type=int, default=32)
    a = ap.parse_args()
    m, P = a.model, a.depth
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    end_ids = tok(END[m], add_special_tokens=False)["input_ids"]
    assert len(end_ids) == 1, end_ids
    end_id = end_ids[0]
    items = {}
    for l in open(f"{OUT}/items_{m}.jsonl"):
        r = json.loads(l)
        items[r["iid"]] = r["ids"]
    sites = [json.loads(l) for l in open(f"{OUT}/sites_{m}.jsonl")]
    path = f"{OUT}/scores_{m}_p{P}.jsonl"
    done = {(r["iid"], r["t"]) for r in map(json.loads, open(path))} if os.path.exists(path) else set()
    by = {}
    for s in sites:
        if (s["iid"], s["t"]) not in done:
            by.setdefault(s["iid"], []).append(s)
    url = f"http://127.0.0.1:{a.port}"
    served = requests.get(f"{url}/v1/models").json()["data"][0]["id"] if a.backend == "vllm" else None
    lock = threading.Lock()
    print(f"[f2 {m} p{P}] items={len(by)} sites_todo={sum(map(len, by.values()))} done={len(done)}", flush=True)

    def post(js):
        for att in range(5):
            try:
                r = requests.post(js[0], json=js[1], timeout=3600).json()
                if "error" in r or ("detail" in r and "meta_info" not in r):
                    raise RuntimeError(str(r)[:300])
                return r
            except Exception:
                if att == 4:
                    raise
                time.sleep(5)

    def score(s):
        x = items[s["iid"]][:s["pos"]]
        want = sorted(set(s["cand4"]) | set(s["cand8"]) | set(s["cand16"]) | {s["observed"], end_id})
        rec = dict(iid=s["iid"], t=s["t"], P=P, model=m)
        if a.backend == "sglang":
            r = post((f"{url}/generate", {"input_ids": x, "sampling_params": {"temperature": 1.0, "max_new_tokens": 1},
                                          "return_logprob": True, "top_logprobs_num": TOPK[m], "token_ids_logprob": want,
                                          "logprob_start_len": len(x) - 1}))
            mi = r["meta_info"]
            lp = {int(i): v for v, i, _ in mi["output_token_ids_logprobs"][0]}
            top = [(int(i), v) for v, i, _ in mi["output_top_logprobs"][0]]
            rec.update(exact=True, missing=[], bound=None)
        else:
            r = post((f"{url}/v1/completions", {"model": served, "prompt": x, "max_tokens": 1, "temperature": 1.0,
                                                "logprobs": TOPK[m], "return_tokens_as_token_ids": True}))
            tl = r["choices"][0]["logprobs"]["top_logprobs"][0]
            full = sorted(((int(k.split(":")[1]), v) for k, v in tl.items()), key=lambda z: -z[1])
            d = dict(full)
            lp = {i: d[i] for i in want if i in d}
            top = full[:50]
            rec.update(exact=False, missing=[i for i in want if i not in d], bound=full[-1][1])
        rec.update(lp={str(k): round(v, 5) for k, v in lp.items()}, top50=[(i, round(v, 5)) for i, v in top[:50]],
                   observed_lp=lp.get(s["observed"]), end_lp=lp.get(end_id), top1=top[0][0],
                   entropy_top=round(-sum(math.exp(v) * v for _, v in top[:50]), 5))
        if s["bin"] % 4 == 0 and P in (1, DEEP[m]):
            if a.backend == "sglang":
                outs = []
                for j in range(a.nsamp):
                    rr = post((f"{url}/generate", {"input_ids": x, "sampling_params": {
                        "temperature": 0.6, "top_p": 0.95, "max_new_tokens": 1, "sampling_seed": 7919 * j + s["t"]}}))
                    outs.append(rr["output_ids"][0])
            else:
                rr = post((f"{url}/v1/completions", {"model": served, "prompt": x, "max_tokens": 1, "temperature": 0.6,
                                                     "top_p": 0.95, "n": a.nsamp, "seed": s["t"], "return_token_ids": True}))
                outs = [c["token_ids"][0] for c in rr["choices"]]
            rec["samples"] = outs
        with lock, open(path, "a") as fh:
            fh.write(json.dumps(rec) + "\n")

    def run_item(iid):
        for s in sorted(by[iid], key=lambda s: s["t"]):  # increasing prefix -> radix/prefix cache reuse
            score(s)
        return len(by[iid])

    k = n = fail = 0
    t0 = time.time()
    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        for fut in cf.as_completed([ex.submit(run_item, i) for i in by]):
            try:
                n += fut.result()
            except Exception as e:
                fail += 1
                if fail <= 5:
                    print(f"[f2 {m} p{P}] FAILED {e!r}", flush=True)
            k += 1
            if k % 25 == 0 or k == len(by):
                print(f"[f2 {m} p{P}] items {k}/{len(by)} sites={n} failed_items={fail} {(time.time() - t0) / 60:.1f}m", flush=True)
    print(f"[f2 {m} p{P}] done items={k} failed={fail} gpu_hours={(time.time() - t0) / 3600:.2f}", flush=True)


if __name__ == "__main__":
    main()
