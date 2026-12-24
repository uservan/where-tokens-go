"""Shared-prefix continuation (README step 4, row 1: give both depths the same partial solution).

For pairs correct and finished at 1 pass and at the deepest depth (same qid and seed), take the first
fraction f of the reasoning tokens of the source trace (1-pass or deep), leave the reasoning block open,
and let the server (loop count = continuation depth) sample the rest (temperature 0.6, top-p 0.95).
If the deep model's saving persists after a shared prefix, it arises while executing; if it vanishes,
it came from earlier choices (plan / exploration). Grading happens later in the main thread.
"""
import argparse
import concurrent.futures as cf
import json
import os
import threading

import requests
from transformers import AutoTokenizer

from analyze import split_trace
from data import load_questions
from loops import MODELS

DEEP = {"tml": 5, "dory": 4, "sensenova": 2}


def open_prefix(model, reasoning):
    if model == "tml":
        return f"<|message_model|><|content_thinking|>{reasoning}"
    return reasoning


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--backend", choices=["sglang", "vllm"], required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--passes", type=int, required=True, help="continuation depth (server loop count)")
    ap.add_argument("--graded", nargs="+", required=True)
    ap.add_argument("--raw-dirs", nargs="+", required=True)
    ap.add_argument("--datasets", default="math500,gpqa,aime")
    ap.add_argument("--fracs", default="0.25,0.5")
    ap.add_argument("--cap", type=int, default=32768, help="total reasoning+answer budget incl. prefix")
    ap.add_argument("--concurrency", type=int, default=256)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    m, deep, dss = a.model, DEEP[a.model], a.datasets.split(",")
    fracs = [float(x) for x in a.fracs.split(",")]
    rows = {}
    for f in a.graded:
        for l in open(f):
            r = json.loads(l)
            if r["model"] == m and r["dataset"] in dss and r["passes"] in (1, deep):
                rows.setdefault((r["dataset"], r["passes"], r["qid"], r["seed"]), r)
    ok = lambda r: r and r["correct"] and r["stop"] == "eos" and r["split_ok"]
    sel = {(ds, q, s) for (ds, p, q, s), r in rows.items() if p == 1 and ok(r) and ok(rows.get((ds, deep, q, s)))}
    raw = {}
    for d in a.raw_dirs:
        for fn in os.listdir(d):
            if fn.startswith(f"{m}_"):
                for l in open(os.path.join(d, fn)):
                    r = json.loads(l)
                    k = (r["dataset"], r["passes"], r["qid"], r["seed"])
                    if (k[0], k[2], k[3]) in sel and k[1] in (1, deep):
                        raw.setdefault(k, (r["raw"], r["sampling_seed"]))
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    prompts = {q["qid"]: tok.apply_chat_template([{"role": "user", "content": q["prompt_text"]}], tokenize=False,
                                                 add_generation_prompt=True) for ds in dss for q in load_questions(ds, 10 ** 6)}
    os.makedirs(a.out, exist_ok=True)
    path = f"{a.out}/{m}_cont{a.passes}.jsonl"
    done = set()
    if os.path.exists(path):
        done = {(r["dataset"], r["src_passes"], r["qid"], r["seed"], r["frac"]) for r in map(json.loads, open(path))}
    jobs = []
    for (ds, p, q, s), (text, sseed) in sorted(raw.items()):
        reasoning, _, _ = split_trace(m, text)
        ids = tok(reasoning, add_special_tokens=False)["input_ids"]
        for f in fracs:
            if (ds, p, q, s, f) not in done:
                jobs.append((ds, p, q, s, f, ids, sseed))
    print(f"[cont {m} p{a.passes}] pairs={len(sel)} traces={len(raw)} todo={len(jobs)}", flush=True)
    url = f"http://127.0.0.1:{a.port}"
    served = requests.get(f"{url}/v1/models").json()["data"][0]["id"] if a.backend == "vllm" else None
    lock = threading.Lock()

    def one(j):
        ds, p, q, s, f, ids, sseed = j
        k = round(f * len(ids))
        pre = open_prefix(m, tok.decode(ids[:k]))
        budget = max(256, a.cap - k)
        seed = 7_000_000 + sseed  # fresh sampling stream, same for both continuation depths
        for attempt in range(5):
            try:
                if a.backend == "sglang":
                    r = requests.post(f"{url}/generate", json={"text": prompts[q] + pre, "sampling_params": {
                        "temperature": 0.6, "top_p": 0.95, "max_new_tokens": budget, "skip_special_tokens": False,
                        "sampling_seed": seed}}, timeout=7200).json()
                    fr = (r["meta_info"].get("finish_reason") or {}).get("type")
                    out, n = r["text"], r["meta_info"]["completion_tokens"]
                else:
                    r = requests.post(f"{url}/v1/completions", json={"model": served, "prompt": prompts[q] + pre,
                                      "temperature": 0.6, "top_p": 0.95, "max_tokens": budget, "seed": seed,
                                      "skip_special_tokens": False, "spaces_between_special_tokens": False}, timeout=7200).json()
                    fr, out, n = r["choices"][0]["finish_reason"], r["choices"][0]["text"], r["usage"]["completion_tokens"]
                if fr == "abort":
                    raise RuntimeError("aborted")
                break
            except Exception:
                if attempt == 4:
                    raise
        rec = {"model": m, "dataset": ds, "qid": q, "seed": s, "src_passes": p, "cont_passes": a.passes, "frac": f,
               "k": k, "n_src_reason": len(ids), "n_cont": n, "stop": "length" if fr == "length" else "eos",
               "raw_full": pre + out, "gold": rows[(ds, p, q, s)]["gold"]}
        with lock:
            with open(path, "a") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    n = 0
    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        for fut in cf.as_completed([ex.submit(one, j) for j in jobs]):
            fut.result()
            n += 1
            if n % 500 == 0:
                print(f"[cont {m} p{a.passes}] {n}/{len(jobs)}", flush=True)
    print(f"[cont {m} p{a.passes}] done {n}/{len(jobs)}", flush=True)


if __name__ == "__main__":
    main()
