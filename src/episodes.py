"""Sentence-level episode annotation following ThinkARM (Li et al., ACL 2026; Schoenfeld episode theory).

Reproduces the paper's pipeline (method/utils.py upstream): sentences from their splitter, batches of 20
consecutive sentences, all preceding sentences as context, their instruction + guidebook + format text.
Differences: the annotator is a local open model behind a vLLM OpenAI server, and the output is
constrained with a JSON schema (exact sentence count, category from the eight labels).

Documents are JSONL rows {"doc_id", "problem", "sentences": [{"sentence", "type"}]}.

  python src/episodes.py annotate --docs D.jsonl --port 31000 --name qwen --out labels_qwen.jsonl
  python src/episodes.py gold-docs --out outputs/episodes/gold_docs.jsonl     # ThinkARM human gold set
  python src/episodes.py score --docs gold_docs.jsonl --labels labels_*.jsonl # accuracy / kappa vs human
"""
import argparse
import collections
import concurrent.futures as cf
import glob
import json
import os
import threading
import time

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
GUIDE = open(os.path.join(HERE, "thinkarm", "sentence_guide.md")).read()
LABELS = ["Read", "Analyze", "Plan", "Implement", "Explore", "Verify", "Monitor", "Answer"]
BATCH = 20
THINKARM = "/home/wxy320/ondemand/program/external/ThinkARM"

# Upstream prompt text (method/utils.py), unchanged.
INSTR = """In this project, we aim to analyze the reasoning process of current large language models (LLMs) with advanced reasoning capabilities, i.e., Large Reasoning Models, LRMs, based on a modified version of Alan Schoenfeld's (1985) "Episode-Timeline" framework for problem-solving. Given the model response you need to annotate the sentence-level behavior of the model response with the eight categories: Read, Analyze, Explore, Plan, Implement, Verify, Monitor, and Answer.

The [Guidebook] - [End of the Guidebook] section provides the detailed introduction and definition of each category.
The [Math Problem] - [End of the Math Problem] section provides a math problem.
The [Overall Response] - [End of the Overall Response] section provides the overall response of the model to the math problem.
The [Previous Context] - [End of the Previous Context] section provides all the previous context of the response that has been annotated and their corresponding labels.
The [Input] - [End of the Input] section provides the sentences that need to be annotated.
The [Format] - [End of the Format] section provides the format of the output."""
FORMAT = (
    "You should format the output in json format regarding the index, a short reasonale and the fine-grained class of the indexed sentence. "
    "The format is as follows:\n"
    "{\n"
    "  'sentences': [\n"
    "    {'index': 'The index of the sentence', 'reason': 'The short reason of the classification', 'category': 'The fine-grained class of the sentence'},\n"
    "    {'index': 'The index of the sentence', 'reason': 'The short reason of the classification', 'category': 'The fine-grained class of the sentence'},\n"
    "    ...\n"
    "  ]\n"
    "}"
    "You should strictly follow the index number of the sentence in the [Input] - [End of the Input] section."
)

# Thinking settings per annotator (chat_template_kwargs), from the model cards / vLLM recipes.
ANNOTATORS = {
    "qwen": {"kwargs": {"enable_thinking": True}},
    "glm": {"kwargs": {"reasoning_effort": "high"}},
    "deepseek": {"kwargs": {"thinking": True, "reasoning_effort": "high"}},
}


def batches(sents):
    """Upstream batching: consecutive chunks of 20; context = every sentence before the chunk."""
    for s in range(0, len(sents), BATCH):
        yield s, sents[s:s + BATCH]


def prompt(problem, sents, start, chunk):
    if start == 0:
        ctx = "There is no previous sentences."
    else:
        ctx = "The previous sentences are:\n\n " + "\n".join(x["sentence"] for x in sents[:start])
    inp = "The following sentences which you need to classify:\n" + "\n".join(
        f"[{i + 1}] {x['sentence']}" for i, x in enumerate(chunk))
    return (f"{INSTR}\n\n[Guidebook]\n{GUIDE}\n[End of the Guidebook]"
            f"\n\n[Math Problem]\n{problem}\n[End of the Math Problem]\n\n[Previous Context]\n{ctx}\n"
            f"[End of the Previous Context]\n\n[Input]\n{inp}\n[End of the Input]\n\n[Format]\n{FORMAT}\n"
            f"[End of the Format]\n\nNow, annotate the sentences in the [Input] - [End of the Input] section. "
            f"Refer to the guidebook to make the decision. Strictly follow the index number of the sentence in "
            f"the [Input] - [End of the Input] section for labeling. You should output the label for "
            f"{len(chunk)} sentences.")


def schema(n):
    item = {"type": "object", "properties": {
        "index": {"type": "integer"}, "reason": {"type": "string"},
        "category": {"type": "string", "enum": LABELS}},
        "required": ["index", "reason", "category"]}
    return {"type": "object", "properties": {"sentences": {
        "type": "array", "items": item, "minItems": n, "maxItems": n}}, "required": ["sentences"]}


def annotate(a):
    url = f"http://127.0.0.1:{a.port}/v1"
    served = requests.get(f"{url}/models", timeout=60).json()["data"][0]["id"]
    docs = [json.loads(l) for l in open(a.docs)]
    if a.limit:
        docs = docs[:a.limit]
    done = set()
    if os.path.exists(a.out):
        for l in open(a.out):
            r = json.loads(l)
            done.add((r["doc_id"], r["start"]))
    jobs = [(d, s, c) for d in docs for s, c in batches(d["sentences"]) if (d["doc_id"], s) not in done]
    print(f"[{a.name}] docs={len(docs)} batches todo={len(jobs)} model={served}", flush=True)
    lock, t0, stats = threading.Lock(), time.time(), collections.Counter()

    def one(job):
        d, s, chunk = job
        body = {"model": served, "messages": [{"role": "user", "content": prompt(d["problem"], d["sentences"], s, chunk)}],
                "temperature": a.temperature, "top_p": 0.95, "max_tokens": a.max_tokens,
                "response_format": {"type": "json_schema", "json_schema": {"name": "episodes", "schema": schema(len(chunk))}},
                "chat_template_kwargs": ANNOTATORS[a.name]["kwargs"]}
        err = None
        for attempt in range(4):
            body["seed"] = a.seed + attempt
            try:
                r = requests.post(f"{url}/chat/completions", json=body, timeout=3600).json()
                msg = r["choices"][0]["message"]
                out = json.loads(msg["content"])["sentences"]
                assert len(out) == len(chunk)
                labels = [o["category"] for o in out]
                assert all(x in LABELS for x in labels)
                rec = {"doc_id": d["doc_id"], "start": s, "n": len(chunk), "annotator": a.name, "model": served,
                       "labels": labels, "reasons": [o["reason"] for o in out],
                       "usage": r.get("usage"), "attempt": attempt}
                with lock:
                    with open(a.out, "a") as f:
                        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    stats["ok"] += 1
                return
            except Exception as e:  # malformed / truncated output: retry with another seed
                err = repr(e)[:300]
        with lock:
            stats["failed"] += 1
            print(f"[{a.name}] FAILED {d['doc_id']} start={s}: {err}", flush=True)

    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        for k, _ in enumerate(ex.map(one, jobs), 1):
            if k % 50 == 0 or k == len(jobs):
                print(f"[{a.name}] {k}/{len(jobs)} ok={stats['ok']} failed={stats['failed']} {time.time() - t0:.0f}s", flush=True)


def gold_docs(a):
    """ThinkARM human gold labels -> docs (their sentences, so labels align one-to-one)."""
    rows = []
    for d in sorted(glob.glob(f"{THINKARM}/data/ground_truth/*")):
        model = os.path.basename(d)
        raw = json.load(open(f"{THINKARM}/data/raw/{model}.json"))
        for f in sorted(glob.glob(f"{d}/*.json"), key=lambda p: int(os.path.basename(p)[:-5])):
            k = int(os.path.basename(f)[:-5])
            g = sorted(json.load(open(f)), key=lambda x: x["index"])
            rows.append({"doc_id": f"gold-{model}-{k}", "problem": raw[k - 1]["Instruction"],
                         "sentences": [{"sentence": x["sentence"], "type": x["sentence-type"]} for x in g],
                         "human": [x["human_label"] for x in g]})
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(rows)} docs, {sum(len(r['sentences']) for r in rows)} sentences ->{a.out}")


def load_labels(path):
    lab = {}
    for l in open(path):
        r = json.loads(l)
        for i, x in enumerate(r["labels"]):
            lab[(r["doc_id"], r["start"] + i)] = x
    return lab


def kappa(pairs):
    n = len(pairs)
    po = sum(x == y for x, y in pairs) / n
    ca, cb = collections.Counter(x for x, _ in pairs), collections.Counter(y for _, y in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / n / n
    return po, (po - pe) / (1 - pe)


def fleiss(rows, cats=LABELS):
    """rows: list of label lists (one per item, same number of raters)."""
    m = len(rows[0])
    p_i, tot = [], collections.Counter()
    for r in rows:
        c = collections.Counter(r)
        tot.update(c)
        p_i.append((sum(v * v for v in c.values()) - m) / (m * (m - 1)))
    pbar = sum(p_i) / len(rows)
    pe = sum((tot[k] / (len(rows) * m)) ** 2 for k in cats)
    return (pbar - pe) / (1 - pe)


def score(a):
    docs = [json.loads(l) for l in open(a.docs)]
    human = {(d["doc_id"], i): h for d in docs for i, h in enumerate(d["human"])}
    anns = {os.path.basename(p).replace("labels_", "").replace(".jsonl", ""): load_labels(p) for p in a.labels}
    keys = [k for k in human if all(k in v for v in anns.values())]
    print(f"sentences scored: {len(keys)} / {len(human)}")
    for name, lab in anns.items():
        acc, k = kappa([(lab[x], human[x]) for x in keys])
        print(f"{name:10s} acc={acc:.3f} kappa={k:.3f}")
    if len(anns) >= 2:
        names = list(anns)
        maj = {}
        for x in keys:
            c = collections.Counter(anns[n][x] for n in names).most_common()
            maj[x] = c[0][0] if (len(c) == 1 or c[0][1] > c[1][1]) else None
        tie = sum(v is None for v in maj.values())
        ok = [x for x in keys if maj[x] is not None]
        acc, k = kappa([(maj[x], human[x]) for x in ok])
        print(f"majority   acc={acc:.3f} kappa={k:.3f} (no-majority sentences: {tie}, excluded)")
        print(f"fleiss kappa among annotators: {fleiss([[anns[n][x] for n in names] for x in keys]):.3f}")
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                print(f"  {names[i]} vs {names[j]}: kappa={kappa([(anns[names[i]][x], anns[names[j]][x]) for x in keys])[1]:.3f}")
    # per-label recall/precision for each annotator
    print("\nper-label F1 (vs human):  " + " ".join(f"{l[:4]:>6s}" for l in LABELS))
    for name, lab in anns.items():
        f1s = []
        for l in LABELS:
            tp = sum(lab[x] == l and human[x] == l for x in keys)
            p = tp / max(1, sum(lab[x] == l for x in keys))
            r = tp / max(1, sum(human[x] == l for x in keys))
            f1s.append(2 * p * r / (p + r) if p + r else 0)
        print(f"  {name:22s}" + " ".join(f"{v:6.2f}" for v in f1s))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("annotate")
    p.add_argument("--docs", required=True)
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--name", choices=list(ANNOTATORS), required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--concurrency", type=int, default=64)
    p.add_argument("--temperature", type=float, default=0.6)
    p.add_argument("--max-tokens", type=int, default=16384)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--limit", type=int, default=0)
    p = sub.add_parser("gold-docs")
    p.add_argument("--out", required=True)
    p = sub.add_parser("score")
    p.add_argument("--docs", required=True)
    p.add_argument("--labels", nargs="+", required=True)
    a = ap.parse_args()
    {"annotate": annotate, "gold-docs": gold_docs, "score": score}[a.cmd](a)


if __name__ == "__main__":
    main()
