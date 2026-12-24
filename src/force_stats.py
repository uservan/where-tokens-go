"""Analyze forced answering at reasoning prefixes (output of force_answer.py).

Regrades in the main thread (math_verify needs signals). For each model x dataset and each condition
(trace depth T, answering depth A): accuracy at each prefix fraction, and per trace the earliest
fraction (and token count) from which the forced answer stays correct ("stable point").
Own-depth: T == A. Cross: same text, other depth.
"""
import argparse
import collections
import glob
import json
import statistics as st

from analyze import grade
from exp1_report import cluster_ci


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/force")
    ap.add_argument("--graded", nargs="+", default=["outputs/summary_32k/graded.jsonl", "outputs/summary_newds/graded.jsonl"])
    ap.add_argument("--out", default="outputs/report/force.jsonl")
    a = ap.parse_args()
    gold = {}
    for f in a.graded:
        for l in open(f):
            r = json.loads(l)
            gold.setdefault((r["model"], r["dataset"], r["qid"]), r["gold"])
    recs = {}
    for f in sorted(glob.glob(f"{a.dir}/*.jsonl")):
        for l in open(f):
            r = json.loads(l)
            k = (r["model"], r["dataset"], r["qid"], r["seed"], r["trace_passes"], r["answer_passes"], r["frac"])
            if k not in recs:
                r["ok"] = grade(r["dataset"], r["pred"], gold[(r["model"], r["dataset"], r["qid"])])
                recs[k] = r
    traces = collections.defaultdict(dict)  # (m, ds, q, s, T, A) -> {frac: rec}
    for k, r in recs.items():
        traces[k[:6]][k[6]] = r
    fr = sorted({k[6] for k in recs})
    out = []
    for m, ds in sorted({(k[0], k[1]) for k in traces}):
        conds = sorted({(k[4], k[5]) for k in traces if k[0] == m and k[1] == ds})
        print(f"\n== {m} {ds}   accuracy of forced answer at reasoning fraction f; stable = earliest f (tokens) from which it stays correct")
        print(f"  {'T->A':7s}{'n':>5s} " + " ".join(f"{f:>5.1f}" for f in fr) + f"  {'stable_f':>8s} {'stable_tok':>10s} {'n_tok':>7s}")
        stable = {}
        for T, A in conds:
            ks = [k for k in traces if k[0] == m and k[1] == ds and k[4] == T and k[5] == A and len(traces[k]) == len(fr)]
            if not ks:
                continue
            acc = [st.mean(traces[k][f]["ok"] for k in ks) for f in fr]
            sf, stok = {}, {}
            for k in ks:
                ok = [traces[k][f]["ok"] for f in fr]
                j = len(fr)
                while j > 0 and ok[j - 1]:
                    j -= 1
                f0 = fr[j] if j < len(fr) else 1.1  # 1.1 = never stable (wrong even at f=1)
                sf[k[2:4]] = f0
                stok[k[2:4]] = traces[k][fr[min(j, len(fr) - 1)]]["k"] if j < len(fr) else traces[k][1.0]["n_reason_tok"]
            stable[(T, A)] = (sf, stok)
            ntok = st.mean(traces[k][1.0]["n_reason_tok"] for k in ks)
            print(f"  {T}->{A:<4d}{len(ks):>5d} " + " ".join(f"{x:5.2f}" for x in acc)
                  + f"  {st.mean(sf.values()):8.2f} {st.mean(stok.values()):10.0f} {ntok:7.0f}")
            out.append({"model": m, "dataset": ds, "trace": T, "answer": A, "n": len(ks), "fracs": fr, "acc": acc,
                        "stable_frac": st.mean(sf.values()), "stable_tok": st.mean(stok.values()), "n_tok": ntok})
        # paired contrasts on the same traces: cross vs own depth (same text, different loops)
        ps = sorted({c[0] for c in conds})
        if len(ps) == 2:
            lo_p, hi_p = ps
            for T in ps:
                own, oth = (T, T), (T, hi_p if T == lo_p else lo_p)
                if own in stable and oth in stable:
                    g = collections.defaultdict(list)
                    for key in set(stable[own][1]) & set(stable[oth][1]):
                        g[key[0]].append(stable[own][1][key] - stable[oth][1][key])
                    if g:
                        lo, hi = cluster_ci(g)
                        d = st.mean(x for v in g.values() for x in v)
                        print(f"  trace@{T}: stable_tok(answer@{own[1]}) - stable_tok(answer@{oth[1]}) = {d:.0f} [{lo:.0f}, {hi:.0f}]")
    with open(a.out, "w") as f:
        for r in out:
            f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
