"""Phase F §4 (F2) analysis: probability mass on completing a repeated n-gram vs loop depth (descriptive).

Per scored site and depth (raw probabilities, temperature 1):
  mass_n   sum of p(c) over the unique earlier followers c of the current (n-1)-token suffix, n = 4 / 8 / 16
           TML exact; Dory from the top-4096 list: lower bound = listed mass, upper bound = + (#missing) * smallest listed p
  p_stop   p(end-of-reasoning token);  obs_lp  log p(observed next token);  top1  argmax id;  H_top  entropy over the top-50
           list (approximate)
Unit = question (sites -> item -> qid mean); 2000 qid bootstrap draws. Primary contrast deepest - shallow; intermediate
depths shown as a curve. Groups kept separate (E2 cases / controls / sensitivity controls, unselected, MATH-ok) and
source depths kept separate. Recent-repetition contrast: within item, high (recent_rep8 >= .25) vs low (< .10) sites,
stratified by candidate-set size (1 vs > 1) and progress half; diff-in-diff per qid. Sampler check: empirical share of 32
fresh samples (T .6, top-p .95) that complete a repeated 8-gram vs the sampler mass predicted from the raw top list.
  python src/f2_stats.py -> results/phase_f/repeat_probability/{depth_curve,contrast,recent,sampler,validity}.csv + fig
"""
import argparse
import collections
import csv
import json
import math
import os
import random

from force_answer import DEEP

OUT = "outputs/phase_f/repeat_probability"
DEPTHS = {"tml": (1, 2, 3, 4, 5), "dory": (1, 2, 4)}
B = 2000


def sampler_mass(top, cands, T=0.6, top_p=0.95):
    """predicted sampler probability of the candidate set from the raw top list (approximate: renormalized on the list)"""
    w = sorted(((i, math.exp(l / T)) for i, l in top), key=lambda z: -z[1])
    Z = sum(x for _, x in w)
    keep, c = [], 0.0
    for i, x in w:
        keep.append((i, x / Z))
        c += x / Z
        if c >= top_p:
            break
    Z2 = sum(x for _, x in keep)
    cs = set(cands)
    return sum(x for i, x in keep if i in cs) / Z2


def qboot(vals_by_q, seed=0):
    qs = sorted(vals_by_q)
    if len(qs) < 3:
        return float("nan"), float("nan"), float("nan")
    mu = sum(vals_by_q[q] for q in qs) / len(qs)
    rng = random.Random(seed)
    bs = sorted(sum(vals_by_q[rng.choice(qs)] for _ in qs) / len(qs) for _ in range(B))
    return mu, bs[int(.025 * B)], bs[int(.975 * B) - 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/phase_f/repeat_probability")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    curve, contrast, recent, samp, valid = [], [], [], [], []
    for m in ("tml", "dory"):
        if not os.path.exists(f"{OUT}/sites_{m}.jsonl"):
            continue
        D = DEEP[m]
        sites = {(s["iid"], s["t"]): s for s in map(json.loads, open(f"{OUT}/sites_{m}.jsonl"))}
        sc = collections.defaultdict(dict)  # (iid, t) -> P -> metrics
        for P in DEPTHS[m]:
            f = f"{OUT}/scores_{m}_p{P}.jsonl"
            if not os.path.exists(f):
                continue
            for l in open(f):
                r = json.loads(l)
                s = sites[(r["iid"], r["t"])]
                lp = {int(k): v for k, v in r["lp"].items()}
                bound = math.exp(r["bound"]) if r.get("bound") is not None else 0.0
                miss = set(r.get("missing") or [])
                met = {}
                for n in (4, 8, 16):
                    c = s[f"cand{n}"]
                    lo = sum(math.exp(lp[i]) for i in c if i in lp)
                    met[f"mass{n}"] = lo if c else None
                    met[f"mass{n}_hi"] = (lo + bound * sum(i in miss for i in c)) if c else None
                met.update(p_stop=math.exp(r["end_lp"]) if r.get("end_lp") is not None else None,
                           obs_lp=r.get("observed_lp"), top1=r["top1"], H_top=r["entropy_top"],
                           exact=r.get("exact", True), n_missing8=sum(i in miss for i in s["cand8"]))
                if "samples" in r:
                    c8 = set(s["cand8"])
                    met["emp8"] = sum(x in c8 for x in r["samples"]) / len(r["samples"])
                    met["pred8"] = sampler_mass(r["top50"] if m == "tml" else r["top50"], s["cand8"])
                sc[(r["iid"], r["t"])][P] = met
        groups = collections.defaultdict(list)
        for k, v in sc.items():
            s = sites[k]
            g = s["group"] if s["group"] not in ("e2_legacy", "e2_new") else f"e2_{s['role']}"
            groups[(g, s["src_passes"])].append(k)
            groups[(g, "any")].append(k)
        for P in DEPTHS[m]:  # validity: observed-token log-prob and coverage per depth
            v = [sc[k][P] for k in sc if P in sc[k]]
            if v:
                valid.append(dict(model=m, depth=P, sites=len(v), mean_obs_lp=round(sum(x["obs_lp"] for x in v if x["obs_lp"] is not None) / len(v), 4),
                                  share_exact=round(sum(x["exact"] for x in v) / len(v), 4),
                                  share_sites_missing_cand8=round(sum(x["n_missing8"] > 0 for x in v) / len(v), 4)))
        for (g, src), ks in sorted(groups.items(), key=lambda z: str(z[0])):
            for metric in ("mass8", "mass4", "mass16", "p_stop", "obs_lp", "H_top"):
                for P in DEPTHS[m]:
                    byq = collections.defaultdict(list)
                    for k in ks:
                        if P in sc[k] and sc[k][P][metric] is not None:
                            byq[sites[k]["qid"]].append(sc[k][P][metric])
                    if byq:
                        mu, lo, hi = qboot({q: sum(v) / len(v) for q, v in byq.items()})
                        curve.append(dict(model=m, group=g, src=src, metric=metric, depth=P, n_q=len(byq),
                                          mean=round(mu, 5), lo=round(lo, 5), hi=round(hi, 5)))
                byq = collections.defaultdict(list)
                for k in ks:
                    if 1 in sc[k] and D in sc[k] and sc[k][1][metric] is not None and sc[k][D][metric] is not None:
                        byq[sites[k]["qid"]].append(sc[k][D][metric] - sc[k][1][metric])
                if byq:
                    mu, lo, hi = qboot({q: sum(v) / len(v) for q, v in byq.items()}, seed=1)
                    contrast.append(dict(model=m, group=g, src=src, metric=metric, contrast=f"{D}-1", n_q=len(byq),
                                         diff=round(mu, 5), lo=round(lo, 5), hi=round(hi, 5)))
            # top-1 change between depths
            byq = collections.defaultdict(list)
            for k in ks:
                if 1 in sc[k] and D in sc[k]:
                    byq[sites[k]["qid"]].append(float(sc[k][1]["top1"] != sc[k][D]["top1"]))
            if byq:
                mu, lo, hi = qboot({q: sum(v) / len(v) for q, v in byq.items()}, seed=2)
                contrast.append(dict(model=m, group=g, src=src, metric="top1_changed", contrast=f"{D}-1", n_q=len(byq),
                                     diff=round(mu, 5), lo=round(lo, 5), hi=round(hi, 5)))
            if src != "any":
                continue
            # recent repetition: high vs low sites, stratified by candidate-set size and progress half
            for csz in ("1", ">1"):
                for half in ("early", "late"):
                    byq = collections.defaultdict(lambda: {"hi": [], "lo": []})
                    for k in ks:
                        s = sites[k]
                        if (len(s["cand8"]) == 1) != (csz == "1") or (s["progress"] < .5) != (half == "early"):
                            continue
                        if 1 in sc[k] and D in sc[k]:
                            d = sc[k][D]["mass8"] - sc[k][1]["mass8"]
                            if s["recent_rep8"] >= .25:
                                byq[s["qid"]]["hi"].append(d)
                            elif s["recent_rep8"] < .10:
                                byq[s["qid"]]["lo"].append(d)
                    dd = {q: sum(v["hi"]) / len(v["hi"]) - sum(v["lo"]) / len(v["lo"]) for q, v in byq.items() if v["hi"] and v["lo"]}
                    hi_ = {q: sum(v["hi"]) / len(v["hi"]) for q, v in byq.items() if v["hi"]}
                    lo_ = {q: sum(v["lo"]) / len(v["lo"]) for q, v in byq.items() if v["lo"]}
                    row = dict(model=m, group=g, cand_size=csz, progress=half)
                    for name, vv, sd in (("high_rep_deep_minus_shallow", hi_, 3), ("low_rep_deep_minus_shallow", lo_, 4),
                                         ("high_minus_low", dd, 5)):
                        mu, lo, hi = qboot(vv, seed=sd) if vv else (float("nan"),) * 3
                        row.update({f"{name}": round(mu, 5), f"{name}_lo": round(lo, 5), f"{name}_hi": round(hi, 5),
                                    f"{name}_nq": len(vv)})
                    recent.append(row)
            for P in (1, D):
                v = [sc[k][P] for k in ks if P in sc[k] and "emp8" in sc[k][P]]
                if v:
                    samp.append(dict(model=m, group=g, depth=P, sites=len(v),
                                     pred_sampler_mass8=round(sum(x["pred8"] for x in v) / len(v), 4),
                                     empirical_share8=round(sum(x["emp8"] for x in v) / len(v), 4),
                                     raw_mass8=round(sum(x["mass8"] for x in v) / len(v), 4)))
    for name, data in (("depth_curve", curve), ("contrast", contrast), ("recent", recent), ("sampler", samp), ("validity", valid)):
        if data:
            with open(f"{a.out}/{name}.csv", "w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(data[0]))
                w.writeheader()
                w.writerows(data)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, axs = plt.subplots(1, 2, figsize=(8, 3), sharey=True)
        cols = {"e2_trunc": "#c0504d", "e2_control": "#2f5f98", "unselected": "#6a6a6a", "math_ok": "#9bbb59"}
        for ax, m in zip(axs, ("tml", "dory")):
            for g, col in cols.items():
                pts = [r for r in curve if r["model"] == m and r["group"] == g and r["src"] == "any" and r["metric"] == "mass8"]
                if pts:
                    ax.errorbar([p["depth"] for p in pts], [p["mean"] for p in pts],
                                yerr=[[p["mean"] - p["lo"] for p in pts], [p["hi"] - p["mean"] for p in pts]],
                                color=col, lw=2, marker="o", ms=4, capsize=2, label=g)
            ax.set_title(m, fontsize=10)
            ax.set_xlabel("loop depth (passes)")
            ax.grid(alpha=.3)
        axs[0].set_ylabel("p(complete a repeated 8-gram)")
        axs[1].legend(fontsize=8, frameon=False)
        fig.tight_layout()
        fig.savefig(f"{a.out}/repeat_mass_by_depth.png", dpi=150)
    except Exception as e:
        print(f"[f2] figure skipped {e!r}")
    print(f"[f2_stats] -> {a.out}")


if __name__ == "__main__":
    main()
