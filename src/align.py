"""Step alignment between the 1-pass and deep trace of the same question (README Exp 1, step 3.2).

Each trace's reasoning is cut into episodes: maximal runs of consecutive think sentences with the same
(majority-vote) ThinkARM label. An LLM judge sees the problem and both numbered episode lists and marks
  - every shallow step: retained | compressed | merged | omitted | replaced, plus matching deep step ids
  - every deep step: matched | added
  - whether the overall solution strategy is the same
  - omitted intermediate results: values the shallow trace states explicitly that never appear in the
    deep trace although the deep solution needs them (candidates for internal computation, README Q3).
Output is constrained by a JSON schema with exact item counts.

  python src/align.py run --pairs P.jsonl --docs docs.jsonl --labels l_*.jsonl --port 31002 --name deepseek --out A.jsonl
  python src/align.py stats --docs docs.jsonl --labels ... --align A.jsonl [B.jsonl]
"""
import argparse
import collections
import concurrent.futures as cf
import json
import os
import threading
import time

import requests

from episodes import ANNOTATORS, load_labels

A_STATUS = ["retained", "compressed", "merged", "omitted", "replaced"]
B_STATUS = ["matched", "added"]

INSTR = """You compare two chain-of-thought solutions to the same problem written by the same language model under two settings. Both solutions reach the correct final answer. Solution A is the longer-setting baseline; Solution B is the other setting. Each solution is split into numbered steps; each step has a behavior tag (Read, Analyze, Plan, Implement, Explore, Verify, Monitor, Answer) and its text.

Align the steps by mathematical content (the subgoal, operation or intermediate result), not by wording or position.

For EVERY step of Solution A, give one status:
- retained: the same content appears in a step of B at similar length.
- compressed: the same content appears in B, but B states it much more briefly (e.g. skips shown work, states the result directly).
- merged: the content is folded into a B step that also covers other A steps.
- omitted: B has no counterpart (e.g. a check, a detour, a restatement, or an explicit intermediate computation B never writes down).
- replaced: B reaches the same subgoal by a different method.
and list the matching B step ids (empty for omitted).

For EVERY step of Solution B, give: matched (it corresponds to some A step) or added (new content with no counterpart in A).

Then say whether the overall solution strategy is the same, and list omitted intermediate results: specific values or facts that A explicitly derives (give the A step id and the value) which B never states anywhere, although B's solution still depends on them. Only list results B actually needs; do not list values from failed attempts or checks."""


def episodes(doc, lab):
    eps, cur = [], None
    for i, s in enumerate(doc["sentences"]):
        if s["type"] != "think":
            continue
        l = lab.get((doc["doc_id"], i), "?")
        if cur and cur["label"] == l:
            cur["text"] += " " + s["sentence"]
            cur["n_tok"] += s["n_tok"]
        else:
            cur = {"label": l, "text": s["sentence"], "n_tok": s["n_tok"]}
            eps.append(cur)
    return eps


def majority(paths, tiebreak="deepseek"):
    anns = {os.path.basename(p).replace("labels_", "").replace(".jsonl", ""): load_labels(p) for p in paths}
    keys = set.intersection(*(set(v) for v in anns.values()))
    maj = {}
    for k in keys:
        c = collections.Counter(anns[n][k] for n in anns).most_common()
        maj[k] = c[0][0] if (len(c) == 1 or c[0][1] > c[1][1]) else anns[tiebreak][k]
    return maj


def render(eps):
    return "\n".join(f"[{i + 1}] ({e['label']}) {e['text']}" for i, e in enumerate(eps))


def prompt(problem, ea, eb):
    return (f"{INSTR}\n\n[Problem]\n{problem}\n[End of Problem]\n\n[Solution A]\n{render(ea)}\n[End of Solution A]\n\n"
            f"[Solution B]\n{render(eb)}\n[End of Solution B]\n\nSolution A has {len(ea)} steps and Solution B has "
            f"{len(eb)} steps. Output one entry per step, in order, using these ids.")


def schema(na, nb):
    a = {"type": "object", "properties": {"id": {"type": "integer"}, "status": {"type": "string", "enum": A_STATUS},
                                          "match": {"type": "array", "items": {"type": "integer"}}},
         "required": ["id", "status", "match"]}
    b = {"type": "object", "properties": {"id": {"type": "integer"}, "status": {"type": "string", "enum": B_STATUS}},
         "required": ["id", "status"]}
    o = {"type": "object", "properties": {"a_step": {"type": "integer"}, "value": {"type": "string"},
                                          "description": {"type": "string"}}, "required": ["a_step", "value", "description"]}
    return {"type": "object", "properties": {
        "a_steps": {"type": "array", "items": a, "minItems": na, "maxItems": na},
        "b_steps": {"type": "array", "items": b, "minItems": nb, "maxItems": nb},
        "same_strategy": {"type": "boolean"}, "strategy_note": {"type": "string"},
        "omitted_results": {"type": "array", "items": o}},
        "required": ["a_steps", "b_steps", "same_strategy", "strategy_note", "omitted_results"]}


def load(a):
    docs = {d["doc_id"]: d for d in map(json.loads, open(a.docs))}
    lab = majority(a.labels)
    pairs = [json.loads(l) for l in open(a.pairs)]
    if a.datasets:
        pairs = [p for p in pairs if p["dataset"] in a.datasets.split(",")]
    return docs, lab, pairs


def run(a):
    docs, lab, pairs = load(a)
    url = f"http://127.0.0.1:{a.port}/v1"
    served = requests.get(f"{url}/models", timeout=60).json()["data"][0]["id"]
    done = set()
    if os.path.exists(a.out):
        done = {(r["model"], r["qid"]) for r in map(json.loads, open(a.out))}
    jobs = [p for p in pairs if (p["model"], p["qid"]) not in done]
    print(f"[align {a.name}] pairs todo={len(jobs)} model={served}", flush=True)
    lock, t0, stats = threading.Lock(), time.time(), collections.Counter()

    def one(p):
        da, db = docs[f"{p['model']}|p{p['shallow']}|{p['qid']}"], docs[f"{p['model']}|p{p['deep']}|{p['qid']}"]
        ea, eb = episodes(da, lab), episodes(db, lab)
        body = {"model": served, "messages": [{"role": "user", "content": prompt(da["problem"], ea, eb)}],
                "temperature": 0.6, "top_p": 0.95, "max_tokens": a.max_tokens,
                "response_format": {"type": "json_schema", "json_schema": {"name": "align", "schema": schema(len(ea), len(eb))}},
                "chat_template_kwargs": ANNOTATORS[a.name]["kwargs"]}
        err = None
        for attempt in range(3):
            body["seed"] = attempt
            try:
                r = requests.post(f"{url}/chat/completions", json=body, timeout=7200).json()
                out = json.loads(r["choices"][0]["message"]["content"])
                assert len(out["a_steps"]) == len(ea) and len(out["b_steps"]) == len(eb)
                rec = {"model": p["model"], "qid": p["qid"], "dataset": p["dataset"], "shallow": p["shallow"], "deep": p["deep"],
                       "annotator": a.name, "n_a": len(ea), "n_b": len(eb),
                       "a_label": [e["label"] for e in ea], "a_tok": [e["n_tok"] for e in ea],
                       "b_label": [e["label"] for e in eb], "b_tok": [e["n_tok"] for e in eb],
                       **out, "usage": r.get("usage"), "attempt": attempt}
                with lock:
                    with open(a.out, "a") as f:
                        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    stats["ok"] += 1
                return
            except Exception as e:
                err = repr(e)[:300]
        with lock:
            stats["failed"] += 1
            print(f"[align {a.name}] FAILED {p['model']} {p['qid']}: {err}", flush=True)

    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        for k, _ in enumerate(ex.map(one, jobs), 1):
            if k % 25 == 0 or k == len(jobs):
                print(f"[align {a.name}] {k}/{len(jobs)} ok={stats['ok']} failed={stats['failed']} {time.time() - t0:.0f}s", flush=True)


def stats(a):
    for path in a.align:
        recs = [json.loads(l) for l in open(path)]
        print(f"\n== {path}")
        for key in sorted({(r["dataset"], r["model"]) for r in recs}):
            R = [r for r in recs if (r["dataset"], r["model"]) == key]
            # tokens of shallow steps by status; tokens of deep steps by status
            ta, tb = collections.Counter(), collections.Counter()
            byl = collections.defaultdict(collections.Counter)
            for r in R:
                for s, t, l in zip(r["a_steps"], r["a_tok"], r["a_label"]):
                    ta[s["status"]] += t
                    byl[l][s["status"]] += t
                for s, t in zip(r["b_steps"], r["b_tok"]):
                    tb[s["status"]] += t
            n = len(R)
            tot_a, tot_b = sum(ta.values()) / n, sum(tb.values()) / n
            same = sum(r["same_strategy"] for r in R) / n
            om = [len(r["omitted_results"]) for r in R]
            print(f"{key[0]:9s}{key[1]:10s} n={n} tok A={tot_a:.0f} B={tot_b:.0f} same_strategy={same:.2f} "
                  f"omitted_results/pair={sum(om) / n:.2f} (pairs with >=1: {sum(x > 0 for x in om) / n:.2f})")
            print("   A tokens by status: " + ", ".join(f"{s}={ta[s] / n:.0f}" for s in A_STATUS)
                  + " | B: " + ", ".join(f"{s}={tb[s] / n:.0f}" for s in B_STATUS))
            for l in ["Read", "Analyze", "Plan", "Implement", "Explore", "Verify", "Monitor", "Answer"]:
                c = byl[l]
                tot = sum(c.values())
                if tot:
                    print(f"   {l:10s} A tok/pair={tot / n:6.0f}  " + " ".join(f"{s}={c[s] / tot:.2f}" for s in A_STATUS))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("run", "stats"):
        p = sub.add_parser(name)
        p.add_argument("--docs", required=True)
        p.add_argument("--labels", nargs="+", required=True)
        p.add_argument("--pairs", default="")
        p.add_argument("--datasets", default="")
    r = sub.choices["run"]
    r.add_argument("--port", type=int, required=True)
    r.add_argument("--name", choices=list(ANNOTATORS), required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--concurrency", type=int, default=32)
    r.add_argument("--max-tokens", type=int, default=32768)
    sub.choices["stats"].add_argument("--align", nargs="+", required=True)
    a = ap.parse_args()
    run(a) if a.cmd == "run" else stats(a)


if __name__ == "__main__":
    main()
