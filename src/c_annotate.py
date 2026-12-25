"""Phase C3: blind labeling of the first new action in re-sampled continuations.

The annotator sees only the problem, the tail of the shared reasoning prefix and the new continuation
(<=128 tokens). It never sees model, depth, source, site type, delta or the recorded continuation; items
are shuffled. Labels: the ThinkARM taxonomy for the FIRST new action, plus flags for entering the final
answer, an actual error correction, and unresolved (too short / incomplete to tell).

  python src/c_annotate.py --samples outputs/prob_v2/raw/*_sample.jsonl --port P --name qwen --out outputs/prob_v2/c3_labels_qwen.jsonl [--subset 0.1]
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import random
import threading

import requests
from transformers import AutoTokenizer

from analyze import split_trace
from episodes import ANNOTATORS, GUIDE
from force_answer import DEEP
from loops import MODELS
from tf_analysis import load_raw

LABELS = ["Read", "Analyze", "Plan", "Implement", "Explore", "Verify", "Monitor", "Answer"]
INSTR = """You are given a math or science problem, the end of a partial chain-of-thought (the CONTEXT), and a NEW CONTINUATION that a model wrote right after the context. Classify the FIRST new action the continuation takes, using the behavior taxonomy in the guidebook (Read, Analyze, Plan, Implement, Explore, Verify, Monitor, Answer). Judge what the text actually does, not single keywords: "wait" can introduce a check (Verify), a new approach (Explore) or a self-correction; "so" can introduce a computation (Implement) or the answer (Answer).
Also report:
- enters_final_answer: the continuation closes the reasoning or states the final answer as final.
- corrects_error: the continuation identifies and fixes a concrete mistake that is actually present in the context (not merely re-checking a correct step).
- unresolved: the continuation is too short or cut off to determine its first action.
If unresolved is true, still give your best label."""


def schema():
    return {"type": "object", "properties": {
        "first_action": {"type": "string", "enum": LABELS},
        "enters_final_answer": {"type": "boolean"}, "corrects_error": {"type": "boolean"},
        "unresolved": {"type": "boolean"}, "reason": {"type": "string"}},
        "required": ["first_action", "enters_final_answer", "corrects_error", "unresolved", "reason"]}


def clean(m, s):
    for t in ("<|end_message|>", "<|message_model|>", "<|content_text|>", "<|content_thinking|>"):
        s = s.replace(t, "\n" if t == "<|end_message|>" else "")
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--samples", nargs="+", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--subset", type=float, default=1.0, help="stratified fraction (by model x dataset x site x depth) for double labeling")
    ap.add_argument("--context-tokens", type=int, default=400)
    ap.add_argument("--concurrency", type=int, default=64)
    ap.add_argument("--max-tokens", type=int, default=4096)
    a = ap.parse_args()
    S = [json.loads(l) for f in a.samples for l in open(f)]
    if a.subset < 1:
        strata = {}
        for r in S:
            strata.setdefault((r["model"], r["dataset"], r["site"], r["depth"]), []).append(r)
        S = []
        for k, v in sorted(strata.items()):
            v = sorted(v, key=lambda r: r["key"])
            random.Random(str(k)).shuffle(v)
            S += v[:max(1, round(a.subset * len(v)))]
    from data import load_questions
    probs = {}
    for ds in {r["dataset"] for r in S}:
        for q in load_questions(ds, 10 ** 6):
            probs[q["qid"]] = q["prompt_text"]
    ctx = {}
    for m in {r["model"] for r in S}:
        tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
        Sm = [r for r in S if r["model"] == m]
        raw = load_raw(m, DEEP[m], {(r["dataset"], r["qid"], 42, 1) for r in Sm},
                       ["/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/merged_32k",
                        "/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/newds"])
        rid = {k[1]: tok(split_trace(m, t)[0], add_special_tokens=False)["input_ids"] for k, t in raw.items()}
        for r in Sm:
            ids = rid[r["qid"]]
            ctx[r["key"]] = tok.decode(ids[max(0, r["k"] - a.context_tokens):r["k"]])
    done = set()
    if os.path.exists(a.out):
        done = {json.loads(l)["key"] for l in open(a.out)}
    jobs = [r for r in S if r["key"] not in done]
    random.Random(0).shuffle(jobs)
    url = f"http://127.0.0.1:{a.port}/v1"
    served = requests.get(f"{url}/models", timeout=60).json()["data"][0]["id"]
    print(f"[c3-ann {a.name}] todo={len(jobs)} model={served}", flush=True)
    lock = threading.Lock()

    def one(r):
        content = (f"{INSTR}\n\n[Guidebook]\n{GUIDE}\n[End of the Guidebook]\n\n[Problem]\n{probs[r['qid']]}\n[End of Problem]\n\n"
                   f"[CONTEXT (end of the partial reasoning)]\n...{clean(r['model'], ctx[r['key']])}\n[End of CONTEXT]\n\n"
                   f"[NEW CONTINUATION]\n{clean(r['model'], r['out'])}\n[End of NEW CONTINUATION]")
        body = {"model": served, "messages": [{"role": "user", "content": content}], "temperature": 0.6, "top_p": 0.95,
                "max_tokens": a.max_tokens, "chat_template_kwargs": ANNOTATORS[a.name]["kwargs"],
                "response_format": {"type": "json_schema", "json_schema": {"name": "c3", "schema": schema()}}}
        for attempt in range(3):
            body["seed"] = attempt
            try:
                resp = requests.post(f"{url}/chat/completions", json=body, timeout=3600).json()
                out = json.loads(resp["choices"][0]["message"]["content"])
                rec = {"key": r["key"], "annotator": a.name, **{k: out[k] for k in schema()["required"]}, "attempt": attempt}
                with lock:
                    with open(a.out, "a") as fh:
                        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                return True
            except Exception:
                continue
        return False

    n = fail = 0
    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        for ok in ex.map(one, jobs):
            n += 1
            fail += not ok
            if n % 200 == 0 or n == len(jobs):
                print(f"[c3-ann {a.name}] {n}/{len(jobs)} failed={fail}", flush=True)


if __name__ == "__main__":
    main()
