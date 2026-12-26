"""E2 failure recovery: continuation from identical pre-cap prefixes at depth 1 vs depth D (exploratory).

Per continuation: answered (natural end with an answer), correct, capped, tokens to the first answer (censored at the
budget when no answer), repeated-8-gram rate of the continuation's reasoning (share of word 8-grams already seen in
the last 2k tokens of the prefix or earlier in the continuation). Seeds averaged within item; units = items;
2000 bootstraps. Contrasts: deep − shallow within role, and (deep − shallow | trunc) − (deep − shallow | control).
  -> {out}/e2_summary.csv, e2_paired.csv
"""
import argparse
import collections
import csv
import glob
import json
import os
import random

from transformers import AutoTokenizer

from d2_reanalysis import outcome
from force_answer import DEEP
from loops import MODELS

B = 2000
END = {"tml": "<|end_message|>", "dory": "</think>"}


def rep8(prefix_tail, cont):
    w0, w = prefix_tail.split(), cont.split()
    seen = {tuple(w0[i:i + 8]) for i in range(max(0, len(w0) - 7))}
    n = rep = 0
    for i in range(max(0, len(w) - 7)):
        g = tuple(w[i:i + 8])
        n += 1
        rep += g in seen
        seen.add(g)
    return rep / n if n else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="outputs/phase_d_v2/e2")
    ap.add_argument("--out", default="results/phase_d_v2/e2")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    toks = {}
    R = collections.defaultdict(lambda: collections.defaultdict(list))  # (m, role, pair) -> depth -> [metrics]
    for f in sorted(glob.glob(f"{a.raw}/*_e2_cont*.jsonl")):
        for l in open(f):
            r = json.loads(l)
            m = r["model"]
            toks.setdefault(m, AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True))
            t = toks[m]
            count = lambda s: len(t(s, add_special_tokens=False)["input_ids"])
            o = outcome(m, r["dataset"], r["gold"], r["out"], r["n_cont"], r["finish"], count)
            reasoning = r["out"].split(END[m], 1)[0]
            i = r["out"].find("\\boxed")
            t_ans = count(r["out"][:i]) if (o["ended"] and i >= 0) else r["budget"]
            R[(m, r["role"], r["pair"], r["dataset"])][r["cont_passes"]].append(dict(
                answered=float(o["natural"] and o["cat"] != "no_answer"), correct=float(o["correct"]),
                capped=float(o["capped"]), t_answer=t_ans, rep8=rep8(r["tail_text"], reasoning)))
    M = ("answered", "correct", "capped", "t_answer", "rep8")
    items = collections.defaultdict(dict)
    for (m, role, pair, ds), v in R.items():
        if 1 in v and DEEP[m] in v:
            items[(m, role)][pair] = {d: {k: sum(x[k] for x in v[d]) / len(v[d]) for k in M} for d in (1, DEEP[m])}
    summ, paired = [], []
    rng = random.Random(0)
    for (m, role), it in sorted(items.items()):
        D = DEEP[m]
        P = sorted(it)
        for d in (1, D):
            summ.append(dict(model=m, role=role, depth=d, n=len(P), **{k: round(sum(it[p][d][k] for p in P) / len(P), 4) for k in M}))
        for k in M:
            diff = [it[p][D][k] - it[p][1][k] for p in P]
            bs = sorted(sum(rng.choice(diff) for _ in diff) / len(diff) for _ in range(B))
            paired.append(dict(model=m, contrast=f"deep-shallow|{role}", metric=k, n=len(P), diff=round(sum(diff) / len(diff), 4),
                               lo=round(bs[50], 4), hi=round(bs[B - 51], 4)))
    for m in sorted({m for m, _ in items}):
        D = DEEP[m]
        T, C = items.get((m, "trunc"), {}), items.get((m, "control"), {})
        common = sorted(set(T) & set(C))  # pair ids shared by a truncation and its matched control
        for k in M:
            dd = [(T[p][D][k] - T[p][1][k]) - (C[p][D][k] - C[p][1][k]) for p in common]
            if not dd:
                continue
            bs = sorted(sum(rng.choice(dd) for _ in dd) / len(dd) for _ in range(B))
            paired.append(dict(model=m, contrast="trunc_minus_control", metric=k, n=len(dd), diff=round(sum(dd) / len(dd), 4),
                               lo=round(bs[50], 4), hi=round(bs[B - 51], 4)))
    for name, rows in (("e2_summary", summ), ("e2_paired", paired)):
        with open(f"{a.out}/{name}.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(f"[e2_stats] items={ {k: len(v) for k, v in items.items()} } -> {a.out}")


if __name__ == "__main__":
    main()
