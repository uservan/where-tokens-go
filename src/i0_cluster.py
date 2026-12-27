"""Phase I §I0: corrected clustering of the Phase H H6 effects (CPU; reads Phase H private rows, writes phase_i/i0 only).

Problem in h_stats.h6: generation contrasts passed (qid, order) rows as independent units (600 per model for 300
questions) and probability contrasts used one unit per source trajectory and cut (seeds x orders x source depths), with
cut-0 prefixes duplicated across seeds and source depths although they are identical (prompt + header only).
Correction: canonical pre-permutation question id (qid is shared by both orders; the stored permutation maps every
balanced-order letter back to the original option index), seeds averaged first, then orders, within question; cut-0
writer prefixes collapsed to one per (question, order) before averaging; one joint bootstrap (10,000 draws, seed 417)
over passage clusters within dataset shared by every cut / measure; equal-weight datasets.
Outputs (results/phase_i/i0/): units.json, generation.csv, prob.csv, compare_old.csv
"""
import collections
import csv
import json
import os

import numpy as np

from i_boot import Joint, add_bh, row
from i_common import RES, load_jsonl, wcsv

OUT = f"{RES}/i0"
SD = {"tml": (1, 5), "dory": (1, 4)}
LET = "ABCDEFGHIJ"


def manifest():
    M = collections.defaultdict(dict)
    for r in map(json.loads, open("outputs/phase_h/manifest/h6_questions.jsonl")):
        M[r["qid"]][r["order"]] = r
    return M


def to_original(letter, q):
    """balanced-order letter -> original option letter via the stored permutation (perm[j] = original index)."""
    if letter is None:
        return None
    return LET[q["perm"][LET.index(letter)]]


def avg_seeds_orders(vals):
    """vals: {order: [values over seeds]} -> mean over orders of the seed means (None if empty)."""
    om = [np.mean(v) for v in vals.values() if v]
    return float(np.mean(om)) if om else None


def gen_effects(M, joint):
    args = [r for r in load_jsonl("outputs/phase_h/h1/args.jsonl") if r["src"] == "h6"]
    raw = collections.Counter((r["model"], r["P"]) for r in args)
    out = []
    for m, (S, D) in SD.items():
        by = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(list)))
        for r in args:
            if r["model"] == m:
                by[r["qid"]][r["order"]][r["P"]].append(r)
        for f, sign in (("correct", 1), ("n_gen", -1), ("options_considered", -1), ("returns_to_rejected", -1), ("answer_revisions", -1)):
            for order in ("original", "balanced", "both"):
                vals = {}
                for q, od in by.items():
                    per = {}
                    for o, pd in od.items():
                        if order != "both" and o != order:
                            continue
                        if S in pd and D in pd:
                            d = np.mean([float(x[f]) for x in pd[D]]) - np.mean([float(x[f]) for x in pd[S]])
                            per[o] = [sign * d]
                    vals[q] = avg_seeds_orders(per)
                pt, bs, n, nds = joint.stat(vals)
                out.append(row(dict(model=m, contrast=f"{f}_{'D_minus_S' if sign == 1 else 'S_minus_D'}", order=order,
                                    raw_rows=sum(len(x) for q in by.values() for o in q.values() for x in o.values()) // 2), pt, bs, n, nds))
    return out, raw


def prob_effects(M, joint):
    out, surv = [], []
    for m, (S, D) in SD.items():
        P = []
        for R in (S, D):
            P += load_jsonl(f"outputs/phase_h/gen/h6prob_{m}_r{R}.jsonl")
        idx = collections.defaultdict(dict)
        for r in P:
            if r["rep"] == 0:
                idx[(r["src_key"], r["cut"])][r["reader"]] = r
        for sp in (S, D):
            for c in (0, 256, 512, 1024, 2048):
                cells = [v for (k, cc), v in idx.items() if cc == c and S in v and D in v and v[S]["src_P"] == sp]
                raw_live = sum(1 for v in cells if v[S].get("survived"))
                # per question: {order: [per-seed values]}; cut 0 collapsed to one prefix per (question, order)
                per = collections.defaultdict(lambda: collections.defaultdict(list))
                seen0 = set()
                for v in cells:
                    a, b = v[S], v[D]
                    if not (a.get("survived") and b.get("survived")) or a.get("margin") is None or b.get("margin") is None:
                        continue
                    if c == 0:
                        k0 = (a["qid"], a["order"])
                        if k0 in seen0:
                            continue
                        seen0.add(k0)
                    per[a["qid"]][a["order"]].append(v)
                eff = len(per)
                surv.append(dict(model=m, src_P=sp, cut=c, raw_live_rows=raw_live, questions_with_live_prefix=eff,
                                 collapsed_cut0=c == 0))
                for meas in ("margin", "gold_p", "entropy"):
                    for order in ("original", "balanced", "both"):
                        vals = {q: avg_seeds_orders({o: [x[D][meas] - x[S][meas] for x in v] for o, v in od.items()
                                                     if order == "both" or o == order}) for q, od in per.items()}
                        pt, bs, n, nds = joint.stat(vals)
                        out.append(row(dict(model=m, src_P=sp, cut=c, contrast=f"{meas}_readerD_minus_readerS", order=order,
                                            raw_rows=raw_live), pt, bs, n, nds))
                vals = {q: avg_seeds_orders({o: [float(x[D]["argmax"] != x[S]["argmax"]) for x in v] for o, v in od.items()})
                        for q, od in per.items()}
                pt, bs, n, nds = joint.stat(vals)
                out.append(row(dict(model=m, src_P=sp, cut=c, contrast="reader_disagreement", order="both", raw_rows=raw_live), pt, bs, n, nds))
        # order consistency at cut 0 (requires inverting the balanced label map): same reader, original vs balanced
        for R in (S, D):
            c0 = {}
            for r in P:
                if r["cut"] == 0 and r["rep"] == 0 and r["reader"] == R and r.get("argmax"):
                    q = M[r["qid"]][r["order"]]
                    c0.setdefault((r["qid"], r["order"]), to_original(r["argmax"], q) if r["order"] == "balanced" else r["argmax"])
            vals = {q: float(c0[(q, "original")] == c0[(q, "balanced")]) for q in {k[0] for k in c0}
                    if (q, "original") in c0 and (q, "balanced") in c0}
            pt, bs, n, nds = joint.stat(vals)
            out.append(row(dict(model=m, src_P=None, cut=0, contrast=f"order_consistency_reader{R}", order="both", raw_rows=len(c0)), pt, bs, n, nds))
    return out, surv


def compare(old_path, new, keys):
    if not os.path.exists(old_path):
        return []
    old = list(csv.DictReader(open(old_path)))
    res = []
    for o in old:
        if o.get("order", "both") != "both" and "order" in o:
            pass
        match = [r for r in new if all(str(r.get(k)) == str(o.get(k)) for k in keys) and r.get("order", "both") == o.get("order", "both")]
        if not match:
            continue
        r = match[0]
        res.append(dict({k: o.get(k) for k in keys}, order=o.get("order", "both"), old_n=o["n"], new_n=r["n"], old_estimate=o["estimate"],
                        new_estimate=r["estimate"], old_lo=o["lo"], old_hi=o["hi"], new_lo=r["lo"], new_hi=r["hi"],
                        old_width=round(float(o["hi"]) - float(o["lo"]), 5) if o["lo"] not in ("", None) else None,
                        new_width=round(r["hi"] - r["lo"], 5) if r["lo"] is not None else None,
                        point_diff=round(r["estimate"] - float(o["estimate"]), 5) if r["estimate"] is not None and o["estimate"] else None))
    return res


def main():
    os.makedirs(OUT, exist_ok=True)
    M = manifest()
    units = sorted(M)
    ds_of = lambda q: M[q]["original"]["dataset"]
    cl_of = lambda q: (ds_of(q), M[q]["original"]["group"])
    joint = Joint(units, ds_of, cl_of)
    ninfo = dict(unique_questions=len(units), by_dataset=dict(collections.Counter(ds_of(q) for q in units)),
                 passage_clusters={d: len({cl_of(q) for q in units if ds_of(q) == d}) for d in joint.dsets},
                 shared_passages={d: sum(1 for c, n in collections.Counter(cl_of(q) for q in units if ds_of(q) == d).items() if n > 1)
                                  for d in joint.dsets})
    assert len(units) == 300, len(units)
    g, raw = gen_effects(M, joint)
    p, surv = prob_effects(M, joint)
    ninfo["raw_generation_rows"] = {f"{m}_p{P}": n for (m, P), n in raw.items()}
    json.dump(ninfo, open(f"{OUT}/units.json", "w"), indent=1)
    wcsv(f"{OUT}/generation.csv", add_bh(g))
    wcsv(f"{OUT}/prob.csv", add_bh(p))
    wcsv(f"{OUT}/prob_survival.csv", surv)
    cmp = compare("results/phase_h/h6/contrasts.csv", g, ["model", "contrast"])
    cmp += compare("results/phase_h/h6/prob_contrasts.csv", [dict(r, src_P=str(r["src_P"]), cut=str(r["cut"])) for r in p if r["order"] == "both"],
                   ["model", "src_P", "cut", "contrast"])
    wcsv(f"{OUT}/compare_old.csv", cmp)
    print(json.dumps(ninfo))
    for r in g:
        if r["order"] == "both" and r["contrast"].startswith("correct"):
            print(r)


if __name__ == "__main__":
    main()
