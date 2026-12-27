"""Phase I §I1: Ouro-2.6B-Thinking replication (CPU; exploratory pilot scale, see REPORT deviations).

Inputs: outputs/phase_i/gen/ouro_{syn,nat,logic}_p{1..4}.jsonl (natural generations), ouro_read_r{1,4}.jsonl (I3/I5 on
the 300 logic items), results/phase_i/i1/validation.json (port gate).
Outputs (results/phase_i/i1/): depth_curves.csv (accuracy, generated / reasoning tokens, cap, unclosed, explicit
intermediate coverage on synthetic items via the frozen H1 accounting) per set x depth; adjacent.csv (depth deltas,
joint bootstrap over common items); success_pairs.csv (both-correct item lengths at adjacent depths); readout.csv
(writer 1/4 x reader 1/4 full-policy curves and the four contrasts at 512 on the logic subset, same definitions as
the primary tests, descriptive here); depth_curves.png.
  python src/i1_stats.py
"""
import collections
import json
import math
import os

import numpy as np

from i_boot import Joint, add_bh, row
from i_common import GEN, RES, load_jsonl, wcsv

DEPTHS = (1, 2, 3, 4)


def coverage_rows(rows):
    """H1 accounting for Ouro synthetic traces; cached in outputs/phase_i/i1/acct.jsonl."""
    import h1_account as HA
    import h1_parse as H
    from transformers import AutoTokenizer
    path = "outputs/phase_i/i1/acct.jsonl"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    have = {r["key"]: r for r in load_jsonl(path)}
    todo = [r for r in rows if r["key"] not in have]
    if todo:
        HA._init()
        t = AutoTokenizer.from_pretrained("ByteDance/Ouro-2.6B-Thinking", revision="f1edd81e7ac41355db670500ceaf204e0f73af68",
                                          trust_remote_code=True)
        HA._W["ouro"] = (t, t.convert_tokens_to_ids("</think>"))
        with open(path, "a") as fh:
            for r in todo:
                try:
                    x = HA.one(dict(r, base=r["qid"], task="h2", arm="natural"))
                    rec = dict(key=r["key"], cov_lo=x["cov_lo"], cov_hi=x["cov_hi"], eligible=x["eligible"], present=x["present"])
                except Exception as e:  # accounting failure is recorded, never imputed
                    rec = dict(key=r["key"], error=repr(e)[:200])
                have[r["key"]] = rec
                fh.write(json.dumps(rec) + "\n")
    return have


def main():
    from g_grade import extract, grade
    os.makedirs(f"{RES}/i1", exist_ok=True)
    U = {}
    meta = {}
    syn_rows = []
    for st in ("syn", "nat", "logic"):
        for P in DEPTHS:
            for r in load_jsonl(f"{GEN}/ouro_{st}_p{P}.jsonl"):
                pred = extract("ouro", r["out"])
                ok = bool(grade(r.get("kind") or "mc", pred, r["gold"], r.get("n_options") or 10)) if pred is not None else False
                U.setdefault((st, r["qid"], P), []).append(dict(correct=float(ok), n_gen=r["n_gen"], n_reason=r["n_reason"],
                                                                 cap=float(r["finish"] == "length"), unclosed=float(not r["closed"]),
                                                                 key=r["key"]))
                meta[(st, r["qid"])] = r["dataset"]
                if st == "syn":
                    syn_rows.append(r)
    cov = coverage_rows(syn_rows) if syn_rows else {}
    agg = {}
    for (st, q, P), v in U.items():
        d = {k: float(np.mean([x[k] for x in v])) for k in ("correct", "n_gen", "n_reason", "cap", "unclosed")}
        d["log_gen"] = float(np.mean([math.log(max(1, x["n_gen"])) for x in v]))
        if st == "syn":
            cs = [cov.get(x["key"], {}).get("cov_lo") for x in v]
            cs = [c for c in cs if c is not None]
            d["coverage"] = float(np.mean(cs)) if cs else None
        agg[(st, q, P)] = d
    levels, adj, pairs = [], [], []
    for st in ("syn", "nat", "logic"):
        qs = sorted({q for (s, q, P) in agg if s == st})
        if not qs:
            continue
        J = Joint(qs, lambda q: meta[(st, q)], lambda q: q)
        for P in DEPTHS:
            for k in ("correct", "n_gen", "n_reason", "cap", "unclosed", "coverage"):
                vals = {q: agg.get((st, q, P), {}).get(k) for q in qs}
                pt, bs, n, nds = J.stat(vals)
                if n:
                    levels.append(row(dict(set=st, depth=P, measure=k), pt, bs, n, nds))
        for a, b in zip(DEPTHS, DEPTHS[1:]):
            for k in ("correct", "log_gen", "cap", "coverage"):
                vals = {}
                for q in qs:
                    x, y = agg.get((st, q, b), {}).get(k), agg.get((st, q, a), {}).get(k)
                    vals[q] = x - y if x is not None and y is not None else None
                pt, bs, n, nds = J.stat(vals)
                if n:
                    adj.append(row(dict(set=st, step=f"{a}->{b}", measure=k), pt, bs, n, nds))
            both = [q for q in qs if agg.get((st, q, a), {}).get("correct") == 1 and agg.get((st, q, b), {}).get("correct") == 1]
            if both:
                pairs.append(dict(set=st, step=f"{a}->{b}", n_both_correct=len(both),
                                  mean_gen_shallow=round(float(np.mean([agg[(st, q, a)]["n_gen"] for q in both])), 1),
                                  mean_gen_deep=round(float(np.mean([agg[(st, q, b)]["n_gen"] for q in both])), 1)))
    # readouts on the logic subset
    rd = []
    R = {}
    for Rr in (1, 4):
        for r in load_jsonl(f"{GEN}/ouro_read_r{Rr}.jsonl"):
            R[(r["task"], r["qid"], r["writer"], r["cut"], Rr)] = r
    if R:
        man = {q["qid"]: q for q in map(json.loads, open("outputs/phase_i/manifest/i8_questions.jsonl")) if q["order"] == "canonical"}
        qs = sorted({k[1] for k in R})
        J = Joint(qs, lambda q: man[q]["dataset"], lambda q: (man[q]["dataset"], man[q]["group"]))
        for task, cuts in (("i5", (0, 128, 512, 1024, 2048)), ("i3", (0, 32, 64, 128, 256, 512, 1024, 2048, 4096))):
            def A(q, w, Rr, t):
                r = R.get((task, q, None if t == 0 else w, t, Rr))
                if r is None:
                    return None
                if not r["survived"]:
                    return float(r["natural_correct"])
                return float(r["correct"]) if task == "i5" else float(r["top1"] == r["gold"])
            for t in cuts:
                for w in (1, 4):
                    for Rr in (1, 4):
                        pt, bs, n, nds = J.stat({q: A(q, w, Rr, t) for q in qs})
                        rd.append(row(dict(task=task, cut=t, contrast=f"A_w{w}_r{Rr}"), pt, bs, n, nds))
                g = lambda q: [A(q, w, Rr, t) for w in (1, 4) for Rr in (1, 4)]  # w1r1, w1r4, w4r1, w4r4
                for nm, f in (("reader_effect_meanW", lambda x: ((x[1] - x[0]) + (x[3] - x[2])) / 2),
                              ("writer_effect_meanR", lambda x: ((x[2] - x[0]) + (x[3] - x[1])) / 2),
                              ("interaction", lambda x: (x[3] - x[2]) - (x[1] - x[0]))):
                    vals = {q: (f(g(q)) if None not in g(q) else None) for q in qs}
                    pt, bs, n, nds = J.stat(vals)
                    rd.append(row(dict(task=task, cut=t, contrast=nm), pt, bs, n, nds))
    wcsv(f"{RES}/i1/depth_curves.csv", levels)
    wcsv(f"{RES}/i1/adjacent.csv", add_bh(adj))
    wcsv(f"{RES}/i1/success_pairs.csv", pairs)
    wcsv(f"{RES}/i1/readout.csv", add_bh(rd))
    if levels:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 3, figsize=(13, 3.6))
        for st, col in (("syn", "#4C78A8"), ("nat", "#E45756"), ("logic", "#54A24B")):
            for i, k in enumerate(("correct", "n_gen", "coverage")):
                rr = [r for r in levels if r["set"] == st and r["measure"] == k and r["estimate"] is not None]
                if rr:
                    ax[i].errorbar([r["depth"] for r in rr], [r["estimate"] for r in rr],
                                   yerr=[[r["estimate"] - r["lo"] for r in rr], [r["hi"] - r["estimate"] for r in rr]],
                                   marker="o", capsize=3, color=col, label=st)
                ax[i].set_title({"correct": "accuracy", "n_gen": "generated tokens", "coverage": "explicit coverage (syn)"}[k], fontsize=10)
                ax[i].set_xlabel("Ouro recurrent steps")
                ax[i].set_xticks(DEPTHS)
                ax[i].grid(alpha=.3)
        ax[0].legend(fontsize=8)
        fig.suptitle("Ouro-2.6B-Thinking (pilot scale)", fontsize=10)
        fig.tight_layout()
        fig.savefig(f"{RES}/i1/depth_curves.png", dpi=150)


if __name__ == "__main__":
    main()
