"""Forced answering at reasoning prefixes (README step 4, row 2).

For pairs correct and finished at 1 pass and at the deepest depth (same qid and seed), cut each trace's
reasoning after a fraction f of its tokens, close the reasoning block, open \\boxed{ and decode greedily.
The server's loop count is the *answering* depth; traces from both depths are answered, so we get
own-depth curves and the cross condition (same text, other depth).

Usage: python src/force_answer.py --model tml --backend sglang --port P --answer-passes 5 \\
         --graded ... --raw-dirs ... --out DIR
"""
import argparse
import concurrent.futures as cf
import json
import os
import threading

import requests
from transformers import AutoTokenizer

from analyze import last_boxed, split_trace
from loops import MODELS

DEEP = {"tml": 5, "dory": 4, "sensenova": 2}
FRACS = [i / 10 for i in range(11)]


def prefix_text(model, reasoning):
    """Assistant-side text: reasoning prefix, closed, then the answer opener."""
    if model == "tml":
        return f"<|message_model|><|content_thinking|>{reasoning}<|end_message|><|message_model|><|content_text|>\\boxed{{"
    if model == "dory":
        return f"{reasoning}</think>\\boxed{{"
    return f"{reasoning}\n</think>\n\n\\boxed{{"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--backend", choices=["sglang", "vllm"], required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--answer-passes", type=int, required=True)
    ap.add_argument("--graded", nargs="+", required=True)
    ap.add_argument("--raw-dirs", nargs="+", required=True)
    ap.add_argument("--datasets", default="math500,gpqa,aime,olympiad")
    ap.add_argument("--concurrency", type=int, default=128)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    m, deep, dss = a.model, DEEP[a.model], a.datasets.split(",")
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
            if not fn.startswith(f"{m}_"):
                continue
            for l in open(os.path.join(d, fn)):
                r = json.loads(l)
                k = (r["dataset"], r["passes"], r["qid"], r["seed"])
                if (k[0], k[2], k[3]) in sel and k[1] in (1, deep):
                    raw.setdefault(k, r["raw"])
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    from data import load_questions
    prompts = {}
    for ds in dss:
        for q in load_questions(ds, 10 ** 6):
            prompts[q["qid"]] = tok.apply_chat_template([{"role": "user", "content": q["prompt_text"]}],
                                                        tokenize=False, add_generation_prompt=True)
    os.makedirs(a.out, exist_ok=True)
    path = f"{a.out}/{m}_ans{a.answer_passes}.jsonl"
    done = set()
    if os.path.exists(path):
        for l in open(path):
            r = json.loads(l)
            done.add((r["dataset"], r["trace_passes"], r["qid"], r["seed"], r["frac"]))
    jobs = []
    for (ds, p, q, s), text in sorted(raw.items()):
        reasoning, _, _ = split_trace(m, text)
        ids = tok(reasoning, add_special_tokens=False)["input_ids"]
        for f in FRACS:
            if (ds, p, q, s, f) not in done:
                jobs.append((ds, p, q, s, f, ids))
    print(f"[force {m} ans{a.answer_passes}] pairs={len(sel)} traces={len(raw)} todo={len(jobs)}", flush=True)
    url = f"http://127.0.0.1:{a.port}"
    served = requests.get(f"{url}/v1/models").json()["data"][0]["id"] if a.backend == "vllm" else None
    lock = threading.Lock()

    def one(j):
        ds, p, q, s, f, ids = j
        k = round(f * len(ids))
        body_text = prompts[q] + prefix_text(m, tok.decode(ids[:k]))
        if a.backend == "sglang":
            r = requests.post(f"{url}/generate", json={"text": body_text, "sampling_params": {
                "temperature": 0, "max_new_tokens": 48, "skip_special_tokens": False}}, timeout=3600).json()
            out = r["text"]
        else:
            r = requests.post(f"{url}/v1/completions", json={"model": served, "prompt": body_text, "temperature": 0,
                                                              "max_tokens": 48, "skip_special_tokens": False}, timeout=3600).json()
            out = r["choices"][0]["text"]
        pred = last_boxed("\\boxed{" + out)
        g = rows[(ds, p, q, s)]["gold"]
        rec = {"model": m, "dataset": ds, "qid": q, "seed": s, "trace_passes": p, "answer_passes": a.answer_passes,
               "frac": f, "k": k, "n_reason_tok": len(ids), "out": out, "pred": pred, "gold": g}  # graded later in the main thread (math_verify uses signals)
        with lock:
            with open(path, "a") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    n = 0
    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        for fut in cf.as_completed([ex.submit(one, j) for j in jobs]):
            fut.result()
            n += 1
            if n % 2000 == 0:
                print(f"[force {m} ans{a.answer_passes}] {n}/{len(jobs)}", flush=True)
    print(f"[force {m} ans{a.answer_passes}] done {n}/{len(jobs)}", flush=True)


if __name__ == "__main__":
    main()
