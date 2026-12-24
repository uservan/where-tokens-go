"""Select paired traces and build episode-annotation docs (see episodes.py).

Per model: MATH-500 questions answered correctly, with normal termination, at 1 pass AND at the deepest
validated depth (TML 5, Dory 4, SenseNova 2); random sample of --n questions (seed 42), no length filter.
Each trace is split with ThinkARM's sentence splitter (reasoning = 'think', final answer = 'answer').
Annotators see only the problem and the sentences (never the model or depth), and docs are shuffled.

  python src/episode_docs.py --merged EXP/merged_32k --graded outputs/summary_32k/graded.jsonl \
      --n 100 --out outputs/episodes/pairs_docs.jsonl
"""
import argparse
import json
import random
import re

from analyze import split_trace
from data import load_questions
from loops import load_tokenizer
from thinkarm.split import process_response_to_sentences

DEEP = {"tml": 5, "dory": 4, "sensenova": 2}
SPECIAL = re.compile(r"<\|[^|>]*\|>|</s>|<eos>")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--merged", required=True)
    ap.add_argument("--graded", required=True)
    ap.add_argument("--dataset", default="math500")
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    g = {}
    for l in open(a.graded):
        r = json.loads(l)
        if r["dataset"] == a.dataset and r["seed"] == 42:
            g[(r["model"], r["passes"], r["qid"])] = r
    qs = {q["qid"]: q for q in load_questions(a.dataset, 10 ** 6)}
    docs, pairs = [], []
    for m, deep in DEEP.items():
        ok = lambda r: r and r["correct"] and r["stop"] == "eos" and r["split_ok"]
        cand = sorted(q for (mm, p, q) in g if mm == m and p == 1 and ok(g[(m, 1, q)]) and ok(g.get((m, deep, q))))
        rng = random.Random(f"{a.seed}-{m}")
        pick = rng.sample(cand, min(a.n, len(cand)))
        print(f"{m}: {len(cand)} both-correct questions at p1 and p{deep}; sampled {len(pick)}")
        raw = {}
        for p in (1, deep):
            for l in open(f"{a.merged}/{m}_{a.dataset}_p{p}.jsonl"):
                r = json.loads(l)
                raw.setdefault((p, r["qid"]), r["raw"])  # first record, as in analyze.py
        tok = load_tokenizer(m)
        for q in pick:
            pairs.append({"model": m, "qid": q, "shallow": 1, "deep": deep,
                          "level": qs[q]["meta"].get("level")})
            for p in (1, deep):
                reason, final, _ = split_trace(m, raw[(p, q)])
                reason, final = SPECIAL.sub("", reason).strip(), SPECIAL.sub("", final).strip()
                sents = process_response_to_sentences(f"{reason}\n</think>\n{final}")
                for s in sents:
                    s["n_tok"] = len(tok(s["sentence"], add_special_tokens=False)["input_ids"])
                docs.append({"doc_id": f"{m}|p{p}|{q}", "model": m, "passes": p, "qid": q,
                             "problem": qs[q].get("question") or qs[q]["prompt_text"],
                             "n_reason_tok": g[(m, p, q)]["n_reason"],
                             "sentences": [{"sentence": s["sentence"], "type": s["type"], "n_tok": s["n_tok"]} for s in sents]})
    random.Random(a.seed).shuffle(docs)
    with open(a.out, "w") as f:
        for d in docs:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    with open(a.out.replace(".jsonl", "_pairs.jsonl"), "w") as f:
        for p in pairs:
            f.write(json.dumps(p) + "\n")
    ns = [len(d["sentences"]) for d in docs]
    print(f"{len(docs)} docs, {sum(ns)} sentences (max {max(ns)}), {sum(-(-n // 20) for n in ns)} batches -> {a.out}")


if __name__ == "__main__":
    main()
