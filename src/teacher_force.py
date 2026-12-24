"""Teacher-forced token probabilities (same text, different loop depth).

For cc_eos pairs (correct + finished at 1 pass and deepest depth, same qid/seed), feed each trace (from
both depths) through a server running at --score-passes loops and record, for every reasoning token,
its logprob and an approximate entropy (top-20 + residual bucket). Also, at reasoning prefixes
f = 0, .1, ..., 1, append the answer opener and the trace's own boxed answer and record its logprob.

Token ids are built locally and sent as ids, so both depths score exactly the same sequence.
Output: {out}/{m}_score{P}.jsonl, kinds "trace" and "ans".
"""
import argparse
import hashlib
import concurrent.futures as cf
import json
import math
import os
import threading

import requests
from transformers import AutoTokenizer

from analyze import last_boxed, split_trace
from force_answer import DEEP, FRACS, prefix_text
from loops import MODELS

TOPK = 20
MAXTOK = 16000


def score(a, url, served, ids, start):
    """Return per-position (logprob of actual token, approx entropy) for ids[start:]."""
    if a.backend == "sglang":
        r = requests.post(f"{url}/generate", json={
            "input_ids": ids, "sampling_params": {"max_new_tokens": 1, "temperature": 0},
            # SGLang returns None for the first position of the requested range, so start one earlier.
            "return_logprob": True, "logprob_start_len": start - 1, "top_logprobs_num": TOPK}, timeout=7200).json()
        mi = r["meta_info"]
        n = len(ids) - start
        rows, toprows = mi["input_token_logprobs"][-n:], mi["input_top_logprobs"][-n:]
        got = [x[1] for x in rows]
        if got != ids[start:]:
            raise RuntimeError(f"sglang token-id mismatch at {next(i for i, (x, y) in enumerate(zip(got, ids[start:])) if x != y)}")
        lps = [x[0] for x in rows]
        tops = [[t[0] for t in (row or [])] for row in toprows]
    else:
        r = requests.post(f"{url}/v1/completions", json={
            "model": served, "prompt": ids, "max_tokens": 1, "temperature": 0, "prompt_logprobs": TOPK},
            timeout=7200).json()
        pl = r["choices"][0]["prompt_logprobs"][start:]
        lps, tops = [], []
        if len(pl) != len(ids) - start:
            raise RuntimeError("vllm prompt_logprobs length mismatch")
        for tid, d in zip(ids[start:], pl):
            d = d or {}
            lps.append(d[str(tid)]["logprob"] if str(tid) in d else None)
            tops.append(sorted((v["logprob"] for k, v in d.items() if v.get("rank", 1) <= TOPK), reverse=True)[:TOPK])
    ents = []
    for t in tops:
        ps = [math.exp(x) for x in t if x is not None]
        rest = max(0.0, 1 - sum(ps))
        ents.append(round(-sum(p * math.log(p) for p in ps if p > 0) - (rest * math.log(rest) if rest > 1e-9 else 0), 4))
    return [None if x is None else round(x, 4) for x in lps], ents


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--backend", choices=["sglang", "vllm"], required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--score-passes", type=int, required=True)
    ap.add_argument("--graded", nargs="+", required=True)
    ap.add_argument("--raw-dirs", nargs="+", required=True)
    ap.add_argument("--datasets", default="math500,gpqa")
    ap.add_argument("--concurrency", type=int, default=32)
    ap.add_argument("--out", required=True)
    ap.add_argument("--reverse", action="store_true", help="process jobs in reverse order, write to *_rev.jsonl")
    a = ap.parse_args()
    m, deep, dss = a.model, DEEP[a.model], a.datasets.split(",")
    rows = {}
    for f in a.graded:
        for l in open(f):
            r = json.loads(l)
            if r["model"] == m and r["dataset"] in dss and r["passes"] in (1, deep) and r["seed"] == 42:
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
    enc = lambda s: tok(s, add_special_tokens=False)["input_ids"]
    pre, closer = prefix_text(m, "\x00").split("\x00")
    os.makedirs(a.out, exist_ok=True)
    path = f"{a.out}/{m}_score{a.score_passes}{'_rev' if a.reverse else ''}.jsonl"
    done = set()
    for pth in {path, f"{a.out}/{m}_score{a.score_passes}.jsonl", f"{a.out}/{m}_score{a.score_passes}_rev.jsonl"}:
        if not os.path.exists(pth):
            continue
        for l in open(pth):
            r = json.loads(l)
            done.add((r["kind"], r["dataset"], r["trace_passes"], r["qid"], r["seed"], r["frac"]))
    jobs, skipped = [], 0
    for (ds, p, q, s), text in sorted(raw.items()):
        reasoning, _, _ = split_trace(m, text)
        rid = enc(reasoning)
        if len(rid) > MAXTOK:
            skipped += 1
            continue
        pid, preid = enc(prompts[q]), enc(pre)
        ans = last_boxed(text)
        aid = enc(ans + "}")
        joint = enc(prompts[q] + pre + reasoning) == pid + preid + rid  # False: scoring reconstructed segmentation
        if ("trace", ds, p, q, s, -1) not in done:
            jobs.append(("trace", ds, p, q, s, -1, pid + preid + rid, len(pid) + len(preid), rid, joint))
        for f in FRACS:
            if ("ans", ds, p, q, s, f) not in done:
                k = round(f * len(rid))
                ids = pid + preid + rid[:k] + enc(closer) + aid
                jobs.append(("ans", ds, p, q, s, f, ids, len(ids) - len(aid), rid, (k, ans)))
    if a.reverse:
        jobs.reverse()
    print(f"[tf {m} score{a.score_passes}] pairs={len(sel)} traces={len(raw)} skipped_long={skipped} todo={len(jobs)}", flush=True)
    url = f"http://127.0.0.1:{a.port}"
    served = requests.get(f"{url}/v1/models").json()["data"][0]["id"] if a.backend == "vllm" else None
    lock = threading.Lock()

    def one(j):
        kind, ds, p, q, s, f, ids, start, rid, extra = j
        for att in range(3):
            try:
                lps, ents = score(a, url, served, ids, start)
                break
            except Exception as e:
                if att == 2:
                    raise
        rec = {"kind": kind, "model": m, "dataset": ds, "qid": q, "seed": s, "trace_passes": p,
               "score_passes": a.score_passes, "frac": f, "n_reason": len(rid), "start": start,
               "input_sha1": hashlib.sha1(json.dumps(ids).encode()).hexdigest(), "n_null": sum(x is None for x in lps)}
        if kind == "trace":
            rec.update(ids=rid, lp=lps, ent=ents, joint_tok_match=extra)
        else:
            full = rec["n_null"] == 0
            rec.update(k=extra[0], ans=extra[1], ans_ids=ids[start:], ans_lps=lps, ans_ents=ents,
                       ans_lp=round(sum(lps), 4) if full else None)  # incomplete answer scores are rejected
        with lock:
            with open(path, "a") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    n = fail = 0
    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        futs = [ex.submit(one, j) for j in jobs]
        for fut in cf.as_completed(futs):
            try:
                fut.result()
            except Exception as e:
                fail += 1
                if fail <= 5:
                    print(f"[tf {m} score{a.score_passes}] FAILED {e!r}", flush=True)
            n += 1
            if n % 1000 == 0:
                print(f"[tf {m} score{a.score_passes}] {n}/{len(jobs)} failed={fail}", flush=True)
    print(f"[tf {m} score{a.score_passes}] done {n}/{len(jobs)} failed={fail}", flush=True)


if __name__ == "__main__":
    main()
