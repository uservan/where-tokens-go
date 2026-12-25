"""Phase D2 aggregation: paired deep-minus-shallow continuation outcomes at the same prefix.

Per continuation: remaining reasoning tokens (until the end-of-thinking marker; capped runs count their capped
length and are flagged), total generated tokens, accuracy (original task grader), truncation, tokens to the
first boxed final answer, and transition to the final answer within 32 / 128 tokens.
Unit = question: replicates averaged within question, 2000 paired bootstrap draws of question IDs.
Datasets, models and source depths are kept separate. Only common-support questions (both continuation depths
present for the site) enter a contrast.

  python src/d2_stats.py --raw outputs/phase_d/d2 --out results/phase_d/d2
"""
import argparse
import collections
import csv
import glob
import json
import os

import numpy as np
from transformers import AutoTokenizer

from analyze import grade, last_boxed
from c_run import END
from force_answer import DEEP
from loops import MODELS
from tf_analysis import boot

OUT_KEYS = ["rem_reason", "n_cont", "correct", "truncated", "t_boxed", "stop32", "stop128", "ended"]


def parse(m, tok, r):
    out, end = r["out"], END[m]
    ended = end in out
    reasoning, final = (out.split(end, 1) if ended else (out, ""))
    rem = len(tok(reasoning, add_special_tokens=False)["input_ids"]) if ended else r["n_cont"]
    if m == "tml":
        final = final.split("<|content_text|>", 1)[-1].split("<|end_message|>")[0]
    pred = last_boxed(final) if ended else None
    i = final.find("\\boxed")
    tb = rem + len(tok(final[:i], add_special_tokens=False)["input_ids"]) if (ended and i >= 0) else r["n_cont"]
    return dict(rem_reason=rem, n_cont=r["n_cont"], correct=float(grade(r["dataset"], pred, r["gold"])),
                truncated=float(r["finish"] == "length"), t_boxed=tb, ended=float(ended),
                stop32=float(ended and rem <= 32), stop128=float(ended and rem <= 128))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="outputs/phase_d/d2")
    ap.add_argument("--out", default="results/phase_d/d2")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    recs = collections.defaultdict(dict)  # (m, ds, src, site, qid, rep) -> {cont_passes: outcome}
    meta = {}
    toks = {}
    for f in sorted(glob.glob(f"{a.raw}/*_cont*.jsonl")):
        for l in open(f):
            r = json.loads(l)
            m = r["model"]
            if m not in toks:
                toks[m] = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
            k = (m, r["dataset"], r["src_passes"], r["site"], r["qid"], r["replicate"])
            recs[k][r["cont_passes"]] = parse(m, toks[m], r)
            meta[k] = dict(k=r["k"], src_trunc=r["src_trunc"], cc_eos=r["cc_eos"], budget=r["budget"])
    # f=0 is shared across sources: mirror it into the deep-source cells so each source curve starts at 0
    for k in list(recs):
        m, ds, src, site, q, rep = k
        if site == "frac_0":
            k2 = (m, ds, DEEP[m], site, q, rep)
            recs.setdefault(k2, recs[k])
            meta.setdefault(k2, meta[k])
    rows, cov = [], collections.Counter()
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for k, v in recs.items():
        m, ds, src, site, q, rep = k
        D = DEEP[m]
        if 1 not in v or D not in v:
            cov[(m, ds, src, site, "unpaired")] += 1
            continue
        cov[(m, ds, src, site, "paired")] += 1
        for pop in ("all", "cc_eos", "src_complete"):
            if pop == "cc_eos" and not meta[k]["cc_eos"]:
                continue
            if pop == "src_complete" and meta[k]["src_trunc"]:
                continue
            by[(m, ds, src, site, pop)][q].append((v[1], v[D]))
    for (m, ds, src, site, pop), qd in sorted(by.items()):
        for key in OUT_KEYS:
            s = {q: np.mean([x[0][key] for x in xs]) for q, xs in qd.items()}
            d = {q: np.mean([x[1][key] for x in xs]) for q, xs in qd.items()}
            diff = {q: d[q] - s[q] for q in qd}
            for name, vals in (("shallow", s), ("deep", d), ("deep_minus_shallow", diff)):
                mu, lo, hi, n = boot(vals)
                rows.append(dict(model=m, dataset=ds, src_passes=src, site=site, population=pop, metric=key, stat=name,
                                 value=round(mu, 4), lo=round(lo, 4), hi=round(hi, 4), n_q=n))
    # within-question 25% vs 75% contrast of the remaining-length difference
    for (m, ds, src, _, pop) in {(k[0], k[1], k[2], None, k[4]) for k in by}:
        a25, a75 = by.get((m, ds, src, "frac_25", pop)), by.get((m, ds, src, "frac_75", pop))
        if not a25 or not a75:
            continue
        dd = {}
        for q in set(a25) & set(a75):
            f = lambda xs: np.mean([x[1]["rem_reason"] - x[0]["rem_reason"] for x in xs])
            dd[q] = f(a75[q]) - f(a25[q])
        mu, lo, hi, n = boot(dd)
        rows.append(dict(model=m, dataset=ds, src_passes=src, site="f75_minus_f25", population=pop, metric="rem_reason",
                         stat="diff_of_diff", value=round(mu, 4), lo=round(lo, 4), hi=round(hi, 4), n_q=n))
    with open(f"{a.out}/d2_paired.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(f"{a.out}/d2_coverage.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["model", "dataset", "src_passes", "site", "status", "n"])
        for k, v in sorted(cov.items()):
            w.writerow(list(k) + [v])
    print(f"[d2_stats] rows={len(rows)} -> {a.out}")


if __name__ == "__main__":
    main()
