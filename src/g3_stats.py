"""Phase G §G3 statistics (CPU; heuristic step labels are exploratory unless the audit validates them).

Sites are aggregated within question (mean over start/middle/last/following per step kind). Paired per-question
contrasts (questions with both kinds): omitted - retained and omitted - random for JS (nats), |delta entropy|,
|delta observed log-prob|, top-1 flip rate and |delta delimiter mass|; per site name as well. Stratified (set) bootstrap,
10,000 draws, seed 417; BH within lane. Same-depth repeat noise and normalization error are summarized. Prediction of
G4: Spearman correlation between the question's omitted-step JS and its G4 main interaction on held-out questions
(bootstrap CI). Forced answer margins at the step cuts (g34_forced): change across the step (end - start) at each reader.
C1 link (g3_c1.py): per F2 MC site, depth D - S change in gold margin vs change in repeat mass.
  python src/g3_stats.py -> results/phase_g/g3/*.csv
"""
import collections
import glob
import json
import os

import numpy as np

from g2_stats import strat_boot, wcsv

OUT = "results/phase_g/g3"
DEEP = {"tml": 5, "dory": 4}


def bh(ps):
    ps = np.asarray(ps, float)
    n = len(ps)
    o = np.argsort(ps)
    q = np.empty(n)
    prev = 1.0
    for i in range(n - 1, -1, -1):
        prev = min(prev, ps[o[i]] * n / (i + 1))
        q[o[i]] = prev
    return q


def spearman(x, y):
    rk = lambda v: np.argsort(np.argsort(np.asarray(v, float), kind="stable"), kind="stable").astype(float)
    a, b = rk(x), rk(y)
    if a.std() == 0 or b.std() == 0:
        return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def main():
    os.makedirs(OUT, exist_ok=True)
    con, per_site, noise = [], [], []
    qjs = {}
    for m, D in DEEP.items():
        recs = [json.loads(l) for f in sorted(glob.glob(f"outputs/phase_g/g3/sites_{m}.s*.jsonl")) for l in open(f)]
        seen = {}
        for r in recs:
            seen[r["qid"]] = r
        recs = list(seen.values())
        st = collections.Counter(r["status"] if r["status"] != "ok" else ("ok" if "S" in r.get("sources", {}) and isinstance(r["sources"]["S"], dict) else "too_long") for r in recs)
        noise.append(dict(model=m, **{f"status_{k}": v for k, v in st.items()},
                          repeat_noise_max=max([r["sources"]["S"].get("repeat_noise_maxabs", 0) for r in recs if r["status"] == "ok" and isinstance(r["sources"].get("S"), dict)] or [np.nan]),
                          norm_err_max=max([r["sources"]["S"]["norm_err"] for r in recs if r["status"] == "ok" and isinstance(r["sources"].get("S"), dict)] or [np.nan])))
        Q = {}
        for r in recs:
            S_ = r.get("sources", {}).get("S")
            if r["status"] != "ok" or not isinstance(S_, dict):
                continue
            agg = collections.defaultdict(lambda: collections.defaultdict(list))
            for i, s in enumerate(S_["sites"]):
                vals = dict(js=S_["js"][i], dent=abs(S_["ent_D"][i] - S_["ent_S"][i]), dlp=abs(S_["lp_D"][i] - S_["lp_S"][i]),
                            flip=float(S_["flip"][i]), dclose=abs(S_["close_D"][i] - S_["close_S"][i]))
                for k, v in vals.items():
                    agg[s["kind"]][k].append(v)
                    agg[f"{s['kind']}:{s['name']}"][k].append(v)
            Q[r["qid"]] = ({k: {mm: float(np.mean(v)) for mm, v in d.items()} for k, d in agg.items()}, r)
            if "omitted" in agg:
                qjs[(m, r["qid"])] = float(np.mean(agg["omitted"]["js"]))
        for split in ("heldout", "dev", "phase_f_exploratory", "all", "all_unchunked"):
            # all_unchunked: sources read in one pass (<= 6,000 tokens); longer TML sources used chunked prefill whose
            # equivalence check was not exact in bf16 (see quality.csv)
            qs = [q for q, (a, r) in Q.items() if split in ("all", "all_unchunked") or r["split"] == split]
            if split == "all_unchunked":
                qs = [q for q in qs if Q[q][1]["sources"]["S"]["n_tokens"] <= 6000]
            rows_here = []
            for a_, b_ in (("omitted", "retained"), ("omitted", "random")):
                for meas in ("js", "dent", "dlp", "flip", "dclose"):
                    for site in ("", ":start", ":middle", ":last", ":following"):
                        ka, kb = a_ + site, (b_ + site if b_ != "random" else "random")
                        sub = [q for q in qs if ka in Q[q][0] and kb in Q[q][0]]
                        if len(sub) < 5:
                            continue
                        v = [Q[q][0][ka][meas] - Q[q][0][kb][meas] for q in sub]
                        pt, lo, hi, p = strat_boot(v, [(Q[q][1]["dataset"],) for q in sub])
                        rows_here.append(dict(model=m, split=split, contrast=f"{a_}-{b_}", site=site.strip(":") or "all", measure=meas,
                                              estimate=round(pt, 5), lo=round(lo, 5), hi=round(hi, 5), p=round(p, 5), n_q=len(sub),
                                              mean_a=round(float(np.mean([Q[q][0][ka][meas] for q in sub])), 5),
                                              mean_b=round(float(np.mean([Q[q][0][kb][meas] for q in sub])), 5)))
            if rows_here:
                for r_, q_ in zip(rows_here, bh([r_["p"] for r_ in rows_here])):
                    r_["q_bh"] = round(float(q_), 5)
            con += rows_here
            # descriptive per-site means
            for kind in ("omitted", "retained", "random"):
                for meas in ("js", "flip"):
                    v = [Q[q][0][kind][meas] for q in qs if kind in Q[q][0]]
                    if v:
                        per_site.append(dict(model=m, split=split, kind=kind, measure=meas, mean=round(float(np.mean(v)), 5), n_q=len(v)))
    wcsv(f"{OUT}/contrasts.csv", con)
    wcsv(f"{OUT}/kinds.csv", per_site)
    wcsv(f"{OUT}/quality.csv", noise)
    predict(qjs)
    forced_cuts()
    c1()


def predict(qjs):
    """Does the omitted-step JS predict the per-question G4 main interaction on held-out questions?"""
    from g4_stats import load, per_q
    rows = []
    for m, D in DEEP.items():
        r4 = load(m)
        if not r4:
            continue
        Q, meta = per_q(r4, "correct")
        ks = (("D_restored", 1), ("D_neutral", 1), ("D_restored", D), ("D_neutral", D))
        for split in ("heldout", "dev", "phase_f_exploratory"):
            xs, ys = [], []
            for q, d in Q.items():
                if meta[q][1] == split and all(k in d for k in ks) and (m, q) in qjs:
                    xs.append(qjs[(m, q)])
                    ys.append((d[ks[0]] - d[ks[1]]) - (d[ks[2]] - d[ks[3]]))
            if len(xs) >= 8:
                rho = spearman(xs, ys)
                rng = np.random.default_rng(417)
                bs = []
                for _ in range(2000):
                    i = rng.integers(0, len(xs), len(xs))
                    x_, y_ = np.array(xs)[i], np.array(ys)[i]
                    if np.std(x_) > 0 and np.std(y_) > 0:
                        bs.append(spearman(x_, y_))
                rows.append(dict(model=m, split=split, n_q=len(xs), spearman=round(rho, 4), lo=round(float(np.percentile(bs, 2.5)), 4),
                                 hi=round(float(np.percentile(bs, 97.5)), 4)))
            else:
                rows.append(dict(model=m, split=split, n_q=len(xs)))
    wcsv(f"{OUT}/predict_g4.csv", rows)


def forced_cuts():
    rows = []
    for m, D in DEEP.items():
        for P in (1, D):
            fn = f"outputs/phase_g/g4/forced_{m}_r{P}.jsonl"
            if not os.path.exists(fn):
                continue
            g = collections.defaultdict(dict)
            for r in map(json.loads, open(fn)):
                if r["lane"] == "g3":
                    meas = "margin" if r.get("margin") is not None else "gold_seq_lp" if r.get("gold_seq_lp") is not None else None
                    if meas:
                        g[(r["qid"], meas, r["split"] if r["which"] == "g1" else "phase_f_exploratory")][r["arm"]] = r[meas]
            for kind in ("omitted", "retained"):
                for meas in ("margin", "gold_seq_lp"):
                    for split in ("heldout", "dev", "phase_f_exploratory"):
                        v = [d[f"{kind}_end"] - d[f"{kind}_start"] for (q, mm, sp), d in g.items()
                             if mm == meas and sp == split and f"{kind}_end" in d and f"{kind}_start" in d]
                        if v:
                            rows.append(dict(model=m, reader=P, kind=kind, measure=meas, split=split, change_across_step=round(float(np.mean(v)), 4), n_q=len(v)))
    wcsv(f"{OUT}/forced_cuts.csv", rows)


def c1():
    rows = []
    for m, D in DEEP.items():
        f1, fD = f"outputs/phase_g/g3/c1_{m}_p1.jsonl", f"outputs/phase_g/g3/c1_{m}_p{D}.jsonl"
        if not (os.path.exists(f1) and os.path.exists(fD)):
            continue
        a = {(r["iid"], r["bin"]): r for r in map(json.loads, open(f1))}
        b = {(r["iid"], r["bin"]): r for r in map(json.loads, open(fD))}
        site = {(r["iid"], r["bin"]): r for r in map(json.loads, open(f"outputs/phase_f/repeat_probability/sites_{m}.jsonl"))}
        tmap = {(k[0], v["t"]): k for k, v in site.items() if k in a}
        rep = {}
        for P in (1, D):
            fn = f"outputs/phase_f/repeat_probability/scores_{m}_p{P}.jsonl"
            if os.path.exists(fn):
                for r in map(json.loads, open(fn)):
                    k = tmap.get((r["iid"], r["t"]))
                    if k is None or not site[k]["cand8"]:
                        continue
                    lp = [r["lp"].get(str(c_)) for c_ in site[k]["cand8"]]
                    if all(x is not None for x in lp):
                        rep[(k, P)] = float(sum(np.exp(lp)))
        dm, dr = [], []
        for k in a:
            if k in b and a[k]["margin"] is not None and b[k]["margin"] is not None:
                dm.append(b[k]["margin"] - a[k]["margin"])
                if (k, 1) in rep and (k, D) in rep:
                    dr.append((b[k]["margin"] - a[k]["margin"], rep[(k, D)] - rep[(k, 1)]))
        if dm:
            row = dict(model=m, n_sites=len(dm), margin_change_D_minus_S=round(float(np.mean(dm)), 4),
                       share_margin_up=round(float(np.mean([x > 0 for x in dm])), 4), n_with_repeat_mass=len(dr))
            if len(dr) >= 10:
                row["spearman_dmargin_drepeat"] = round(spearman([x for x, _ in dr], [y for _, y in dr]), 4)
                row["share_margin_up_and_repeat_down"] = round(float(np.mean([x > 0 and y < 0 for x, y in dr])), 4)
            rows.append(row)
    wcsv(f"{OUT}/c1_link.csv", rows)


if __name__ == "__main__":
    main()
