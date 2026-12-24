"""Analyze shared-prefix continuations (output of continue_from.py).

For each model x dataset x source trace depth S x prefix fraction f: the same prefix is continued at
1 pass and at the deep setting. Reports accuracy and the remaining reasoning length (tokens generated
until the reasoning block closes) at both depths, and the paired saving (1 pass minus deep) with a
question-clustered CI. Compare with the fresh-generation saving (f = 0, from step 3).
"""
import argparse
import collections
import glob
import json
import statistics as st

from analyze import grade, last_boxed, split_trace
from exp1_report import cluster_ci


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/cont")
    ap.add_argument("--out", default="outputs/report/cont.jsonl")
    a = ap.parse_args()
    from transformers import AutoTokenizer
    from loops import MODELS
    toks = {}
    recs = {}
    for f in sorted(glob.glob(f"{a.dir}/*.jsonl")):
        for l in open(f):
            r = json.loads(l)
            k = (r["model"], r["dataset"], r["qid"], r["seed"], r["src_passes"], r["frac"], r["cont_passes"])
            if k in recs:
                continue
            m = r["model"]
            reason, final, ok = split_trace(m, r["raw_full"])
            if m not in toks:
                toks[m] = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
            n_reason = len(toks[m](reason, add_special_tokens=False)["input_ids"])
            r["remain"] = n_reason - r["k"]  # reasoning tokens written after the shared prefix
            r["ok"] = ok and r["stop"] == "eos" and grade(r["dataset"], last_boxed(final), r["gold"])
            r["trunc"] = r["stop"] == "length"
            del r["raw_full"]
            recs[k] = r
    out = []
    groups = sorted({(k[0], k[1], k[4], k[5]) for k in recs})
    print(f"{'model':10s}{'dataset':9s}{'src':>4s}{'f':>6s}{'n':>6s} {'acc@1':>6s}{'acc@D':>6s} {'rem@1':>7s}{'rem@D':>7s}"
          f"{'orig_rem':>9s}  saving [95% CI]   (cc pairs only for lengths)")
    for m, ds, S, f in groups:
        ps = sorted({k[6] for k in recs if k[0] == m})
        lo_p, hi_p = ps[0], ps[-1]
        g = collections.defaultdict(list)
        acc1, accD, r1, rD, orig = [], [], [], [], []
        for k, r in recs.items():
            if (k[0], k[1], k[4], k[5]) != (m, ds, S, f) or k[6] != lo_p:
                continue
            d = recs.get(k[:6] + (hi_p,))
            if d is None:
                continue
            acc1.append(r["ok"]), accD.append(d["ok"])
            if r["ok"] and d["ok"]:
                g[k[2]].append(r["remain"] - d["remain"])
                r1.append(r["remain"]), rD.append(d["remain"]), orig.append(r["n_src_reason"] - r["k"])
        if len(r1) < 10:
            continue
        lo, hi = cluster_ci(g)
        rec = {"model": m, "dataset": ds, "src": S, "frac": f, "n": len(acc1), "n_cc": len(r1),
               "acc_1": st.mean(acc1), "acc_D": st.mean(accD), "remain_1": st.mean(r1), "remain_D": st.mean(rD),
               "orig_remain": st.mean(orig), "saving": st.mean(r1) - st.mean(rD), "ci": [lo, hi]}
        out.append(rec)
        print(f"{m:10s}{ds:9s}{S:>4d}{f:>6.2f}{len(acc1):>6d} {rec['acc_1']:6.3f}{rec['acc_D']:6.3f} {rec['remain_1']:7.0f}"
              f"{rec['remain_D']:7.0f}{rec['orig_remain']:9.0f}  {rec['saving']:6.0f} [{lo:.0f}, {hi:.0f}]")
    with open(a.out, "w") as fh:
        for r in out:
            fh.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
