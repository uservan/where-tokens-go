"""E2 failure recovery (docs/phase-d-expansion.md §4), exploratory and conditional on the original failure.

Selection (--select, CPU, frozen once into {out}/selection_{model}.jsonl): among D2 paired attempts (pilot + v2) where the
SHALLOW continuation hit the cap and the deep one did not ("shallow-only truncations"), a seeded random sample (seed 42,
up to --n per model, stratified by dataset in proportion); each is matched to one complete control from the same model,
dataset, source depth and site whose shallow continuation ended naturally (seeded draw without replacement).
Prefix for both: the original D2 prefix + the first half of the shallow continuation (identical pre-cap prefix),
continued under depth 1 and depth D with NEW seeds (2 replicates), budget 32768 - k - c.
Outcomes are scored in e2_stats.py: time to a valid answer, repeated n-grams, final correctness, cap.

  python src/e2_run.py --select --model tml --out outputs/phase_d_v2/e2
  bash script/run_v3.sh G P tml 5 e2tml5 'e2_run.py --out outputs/phase_d_v2/e2'
"""
import argparse
import collections
import concurrent.futures as cf
import glob
import json
import os
import random
import threading
import time

import requests
from transformers import AutoTokenizer

from c_run import sha
from force_answer import DEEP, prefix_text
from loops import MODELS
from v3_frame import RAW_DIRS, reasoning_of

CAP = 32768
END = {"tml": "<|end_message|>", "dory": "</think>"}
D2_DIRS = ["outputs/phase_d/d2", "outputs/phase_d_v2/d2"]


def build_selection(m, n, out):
    D = DEEP[m]
    rows = {}
    for d in D2_DIRS:
        for f in sorted(glob.glob(f"{d}/{m}_cont*.jsonl")):
            for l in open(f):
                r = json.loads(l)
                if not r.get("d2_w1", True):  # freeze on pilot + wave-1 items only (full-target rows still growing)
                    continue
                pk = (r["dataset"], r["qid"], r["src_passes"], r["site"], r["replicate"], r["prefix_hash"])
                rows.setdefault(pk, {}).setdefault(r["cont_passes"], r)
    trunc, ctrl = [], collections.defaultdict(list)
    for pk, v in rows.items():
        if 1 not in v or D not in v:
            continue
        s, dp = v[1], v[D]
        s_cap, d_cap = s["finish"] == "length", dp["finish"] == "length"
        if s_cap and not d_cap:
            trunc.append(s)
        elif not s_cap and END[m] in s["out"]:
            ctrl[(s["dataset"], s["src_passes"], s["site"])].append(s)
    rng = random.Random(42)
    trunc.sort(key=lambda r: (r["dataset"], r["qid"], r["src_passes"], r["site"], r["replicate"]))
    by = collections.defaultdict(list)
    for r in trunc:
        by[r["dataset"]].append(r)
    quota = {ds: max(1, round(n * len(v) / len(trunc))) for ds, v in by.items()} if trunc else {}
    pick = []
    for ds in sorted(by):
        v = by[ds][:]
        rng.shuffle(v)
        pick += v[:quota[ds]]
    sel = []
    for r in pick:
        pool = sorted(ctrl[(r["dataset"], r["src_passes"], r["site"])], key=lambda x: (x["qid"], x["replicate"]))
        pool = [x for x in pool if x["qid"] != r["qid"]]
        c = pool.pop(rng.randrange(len(pool))) if pool else None
        if c is not None:
            ctrl[(r["dataset"], r["src_passes"], r["site"])].remove(c)
        for role, x in (("trunc", r), ("control", c)):
            if x is None:
                continue
            sel.append(dict(role=role, pair=sha([r["qid"], r["site"], r["src_passes"], r["replicate"]]), model=m,
                            dataset=x["dataset"], qid=x["qid"], src_passes=x["src_passes"], site=x["site"], k=x["k"],
                            replicate=x["replicate"], gold=x["gold"], orig_n_cont=x["n_cont"], orig_out=x["out"],
                            orig_prefix_hash=x["prefix_hash"]))
    os.makedirs(out, exist_ok=True)
    with open(f"{out}/selection_{m}.jsonl", "w") as fh:
        for s in sel:
            fh.write(json.dumps(s, ensure_ascii=False) + "\n")
    print(f"[e2 select {m}] shallow-only truncations={len(trunc)} sampled={len(pick)} "
          f"controls={sum(s['role'] == 'control' for s in sel)} -> {out}/selection_{m}.jsonl")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--select", action="store_true")
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--model", required=True)
    ap.add_argument("--backend", default="sglang")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--depth", type=int, default=1)
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--concurrency", type=int, default=96)
    ap.add_argument("--out", required=True)
    ap.add_argument("--save_ids", action="store_true", help="store raw generated token ids (Phase F runs)")
    a = ap.parse_args()
    m = a.model
    if a.select:
        return build_selection(m, a.n, a.out)
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    enc = lambda s: tok(s, add_special_tokens=False)["input_ids"]
    from data import load_questions
    pre = enc(prefix_text(m, "\x00").split("\x00")[0])
    sel = [json.loads(l) for l in open(f"{a.out}/selection_{m}.jsonl")]
    need = {(s["dataset"], s["qid"]) for s in sel}
    prompts, src = {}, {}
    for ds in {d for d, _ in need}:
        for q in load_questions(ds, 1000 if ds == "mmlupro" else 10 ** 6):
            if (ds, q["qid"]) in need:
                prompts[(ds, q["qid"])] = enc(tok.apply_chat_template([{"role": "user", "content": q["prompt_text"]}],
                                                                      tokenize=False, add_generation_prompt=True))
    for d in RAW_DIRS:
        for fn in sorted(os.listdir(d)):
            if fn.startswith(f"{m}_"):
                for l in open(os.path.join(d, fn)):
                    r = json.loads(l)
                    k = (r["dataset"], r["qid"], r["passes"])
                    if r["seed"] == 42 and (r["dataset"], r["qid"]) in need and k not in src:
                        src[k] = enc(reasoning_of(m, r["raw"])[0])
    path = f"{a.out}/{m}_e2_cont{a.depth}.jsonl"
    done = {json.loads(l)["key"] for l in open(path)} if os.path.exists(path) else set()
    jobs = []
    for s in sel:
        base = prompts[(s["dataset"], s["qid"])] + pre + src[(s["dataset"], s["qid"], s["src_passes"])][:s["k"]]
        assert sha(base) == s["orig_prefix_hash"], s["qid"]
        cont = enc(s["orig_out"])
        c = len(cont) // 2
        prefix = base + cont[:c]
        for rep in range(a.seeds):
            seed = int(sha(["e2", s["pair"], s["role"], rep])[:7], 16)
            key = sha([m, s["role"], s["pair"], sha(prefix), a.depth, seed])
            if key not in done:
                jobs.append((dict({k: v for k, v in s.items() if k != "orig_out"}, cut=c, prefix_hash=sha(prefix),
                                  budget=CAP - s["k"] - c, cont_passes=a.depth, rep=rep, seed=seed, key=key,
                                  tail_text=tok.decode(cont[max(0, c - 2048):c])), prefix))
    print(f"[e2 {m} p{a.depth}] selection={len(sel)} todo={len(jobs)}", flush=True)
    url = f"http://127.0.0.1:{a.port}"
    served = requests.get(f"{url}/v1/models").json()["data"][0]["id"] if a.backend == "vllm" else None
    lock = threading.Lock()

    def one(j):
        meta, prefix = j
        t = time.time()
        for attempt in range(5):
            try:
                if a.backend == "sglang":
                    r = requests.post(f"{url}/generate", json={"input_ids": prefix, "sampling_params": {
                        "temperature": 0.6, "top_p": 0.95, "max_new_tokens": meta["budget"], "skip_special_tokens": False,
                        "sampling_seed": meta["seed"]}}, timeout=14400).json()
                    fr, out, n = (r["meta_info"].get("finish_reason") or {}).get("type"), r["text"], r["meta_info"]["completion_tokens"]
                    oids = r.get("output_ids")
                else:
                    r = requests.post(f"{url}/v1/completions", json={
                        "model": served, "prompt": prefix, "temperature": 0.6, "top_p": 0.95, "max_tokens": meta["budget"],
                        "seed": meta["seed"], "skip_special_tokens": False, "spaces_between_special_tokens": False, "return_token_ids": True},
                        timeout=14400).json()
                    fr, out, n = r["choices"][0]["finish_reason"], r["choices"][0]["text"], r["usage"]["completion_tokens"]
                    oids = r["choices"][0].get("token_ids")
                if fr == "abort":
                    raise RuntimeError("abort")
                break
            except Exception:
                if attempt == 4:
                    raise
                time.sleep(5)
        with lock, open(path, "a") as fh:
            fh.write(json.dumps(dict(meta, n_cont=n, finish=fr, out=out, out_ids=oids if a.save_ids else None, wall_sec=round(time.time() - t, 1)),
                                ensure_ascii=False) + "\n")

    k = fail = 0
    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        for fut in cf.as_completed([ex.submit(one, j) for j in jobs]):
            try:
                fut.result()
            except Exception as e:
                fail += 1
                if fail <= 5:
                    print(f"[e2 {m} p{a.depth}] FAILED {e!r}", flush=True)
            k += 1
            if k % 20 == 0 or k == len(jobs):
                print(f"[e2 {m} p{a.depth}] {k}/{len(jobs)} failed={fail}", flush=True)
    print(f"[e2 {m} p{a.depth}] done {k}/{len(jobs)} failed={fail}", flush=True)


if __name__ == "__main__":
    main()
