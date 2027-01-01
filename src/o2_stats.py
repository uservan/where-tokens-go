"""Phase O2 statistics (CPU; frozen before blind outcomes are inspected). Secondary family: BH within this file.

Per (item, world, depth) record from o2_run: for every branch, margin = log p(value + term) - log p(foil + term)
(full-string sums), per-token margin (each candidate's mean log p), win = 1 / .5 / 0 for margin > / = / < 0.
MC readout: the value-label minus foil-label log-prob averaged over the two label orders (order bias cancels).
Rows per model x depth x (cut, probe): win rate, margin, per-token margin, length-matched subset (equal candidate
token counts), calibration (p = sigmoid(margin): Brier, ECE 10 bins), wrong confidence (mean p(foil) where the foil
wins), paired-world tracking (synthetic: value preferred in both worlds of a pair), free short answers on sub20
(first generated value == value / foil), adjacent-depth and S->D gains, monotonicity violations (items whose margin
falls between adjacent depths; rows with negative adjacent point gains). Pre cut rows drop items whose value or foil is
already visible in the prefix (leakage; counted). Recall after mention is reported as recall, never as new computation.
  .venv/bin/python src/o2_stats.py [--split blind|dev|pilot] -> results/phase_o/o2/*.csv, o2_depth_curves.pdf
"""
import argparse
import collections
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from o3_common import DEPTHS, GEN, RES, all_paths, load_items, load_jsonl  # noqa: E402
from jkl_common import wcsv  # noqa: E402

OUT = f"{RES}/o2"
PROBES = (("pre", "direct"), ("pre", "mc"), ("mention", "recall"), ("mention", "next"), ("down", "recall"), ("down", "next"))


def win(x):
    return 1.0 if x > 0 else 0.5 if x == 0 else 0.0


def sig(x):
    return 1 / (1 + np.exp(-np.clip(x, -50, 50)))


def first_value(text):
    t = text.strip().lstrip(":=").strip()
    m = re.match(r"-?\$?\d[\d,]*(?:\.\d+)?(?:/\d+)?", t)
    if m:
        return m.group(0).replace("$", "").replace(",", "")
    m = re.match(r"[A-Za-z][\w\-']*", t)
    return m.group(0).lower() if m else None


def canon(v):
    return str(v).strip().replace(",", "").replace("$", "").lower()


def unit_rows(rec):
    """-> {(cut, probe): dict(margin, ptm, lenmatch, visible)} for one record."""
    out = {}
    mc = [b for b in rec["recs"] if b["probe"] == "mc"]
    for b in rec["recs"]:
        if b["probe"] == "mc":
            continue
        lv, lf = b["lp"]
        nv, nf = b["ntok"]
        out[(b["cut"], b["probe"])] = dict(margin=lv - lf, ptm=lv / nv - lf / nf, lenmatch=nv == nf,
                                           visible=any(b.get("visible") or []))
    if len(mc) == 2:
        mg = float(np.mean([b["lp"][0] - b["lp"][1] for b in mc]))
        out[("pre", "mc")] = dict(margin=mg, ptm=mg, lenmatch=True, visible=False,
                                  order_bias=float(mc[0]["lp"][0] - mc[0]["lp"][1] - (mc[1]["lp"][0] - mc[1]["lp"][1])) / 2)
    return out


def free_rows(rec):
    o = {}
    for f in rec.get("free") or []:
        v = first_value(f["text"])
        o[f["mode"]] = dict(value=float(v is not None and v == canon(rec["value"])),
                            foil=float(v is not None and v == canon(rec["foil"])))
    return o


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="blind")
    ap.add_argument("--ledger", default=None)
    a = ap.parse_args(argv)
    global GEN, RES, OUT
    GEN, RES = os.environ.get("O_GEN", GEN), os.environ.get("O_RES", RES)
    OUT = f"{RES}/o2"
    from o3_stats import DJ
    items = load_items(a.ledger, worlds=True)
    Q = {it["qid"]: it for it in items}
    rows, curves = [], []
    leak = collections.Counter()
    for m in ("tml", "dory", "ouro"):
        U = {}   # (qid, world) -> {P: unit rows}
        F = {}
        for P in DEPTHS[m]:
            for r in (x for p in all_paths("o2", m, P, GEN) for x in load_jsonl(p)):
                if r["split"] != a.split or r["qid"] not in Q:
                    continue
                U.setdefault((r["qid"], r.get("world")), {})[P] = unit_rows(r)
                if r.get("free"):
                    F.setdefault((r["qid"], r.get("world")), {})[P] = free_rows(r)
        if not U:
            continue
        for syn in (False, True):
            units = [u for u in U if Q[u[0]]["synthetic"] == syn]
            if not units:
                continue
            dom = "synthetic" if syn else "natural"
            # one bootstrap unit per base item: average worlds within qid
            qids = sorted({u[0] for u in units})
            J = DJ(qids, Q)
            lab = dict(model=m, split=a.split, sample=dom)

            def per_q(fn, P, cp, final=None):
                acc = collections.defaultdict(list)
                for u in units:
                    if final is not None and bool(Q[u[0]].get("next_is_final")) != final:
                        continue
                    x = U[u].get(P, {}).get(cp)
                    if x is None or (cp[0] == "pre" and x["visible"]):
                        continue
                    y = fn(x)
                    if y is not None:
                        acc[u[0]].append(y)
                return {q: float(np.mean(v)) for q, v in acc.items()}

            for cp in PROBES:
                for P in DEPTHS[m]:
                    leak[(m, P, cp)] += sum(1 for u in units if U[u].get(P, {}).get(cp, {}).get("visible") and cp[0] == "pre")
                    t = dict(lab, cut=cp[0], probe=cp[1], depth=P)
                    w = per_q(lambda x: win(x["margin"]), P, cp)
                    if not w:
                        continue
                    r = J.row(dict(t, measure="win_rate"), w)
                    rows.append(r)
                    curves.append(r)
                    rows.append(J.row(dict(t, measure="margin"), per_q(lambda x: x["margin"], P, cp)))
                    rows.append(J.row(dict(t, measure="per_token_margin"), per_q(lambda x: x["ptm"], P, cp)))
                    rows.append(J.row(dict(t, measure="win_rate_lenmatched"),
                                      per_q(lambda x: win(x["margin"]) if x["lenmatch"] else None, P, cp)))
                    rows.append(J.row(dict(t, measure="brier"), per_q(lambda x: (1 - sig(x["margin"])) ** 2, P, cp)))
                    rows.append(J.row(dict(t, measure="wrong_confidence"),
                                      per_q(lambda x: 1 - sig(x["margin"]) if x["margin"] < 0 else None, P, cp)))
                    if cp in (("mention", "next"), ("down", "recall"), ("down", "next")):
                        # lane B caveat: when the downstream step is the final one, NEXT predicts the answer and the
                        # down cut shows it; report both subsets separately
                        for fin in (False, True):
                            w2 = per_q(lambda x: win(x["margin"]), P, cp, fin)
                            if w2:
                                rows.append(J.row(dict(t, measure="win_rate", next_is_final=fin), w2))
                    if cp == ("pre", "mc"):
                        rows.append(J.row(dict(t, measure="mc_order_bias"), per_q(lambda x: x.get("order_bias"), P, cp)))
                    # ECE (point only; descriptive)
                    ps = [sig(U[u][P][cp]["margin"]) for u in units if cp in U[u].get(P, {})]
                    if ps:
                        ps = np.array(ps)
                        bins = np.minimum((ps * 10).astype(int), 9)
                        ece = sum(abs(ps[bins == b].mean() - 1) * (bins == b).mean() for b in range(10) if (bins == b).any())
                        rows.append(dict(t, measure="ece_vs_value_true", n=len(ps), estimate=round(float(ece), 5)))
                    if syn:   # paired-world tracking: value preferred in both worlds of the pair
                        byp = collections.defaultdict(dict)
                        for u in units:
                            x = U[u].get(P, {}).get(cp)
                            if x is not None and not (cp[0] == "pre" and x["visible"]):
                                byp[u[0]][u[1]] = x["margin"] > 0
                        tr = {q: float(all(v.values())) for q, v in byp.items() if len(v) == 2}
                        if tr:
                            rows.append(J.row(dict(t, measure="paired_world_tracking"), tr))
                # adjacent-depth gains, S->D gain, monotonicity
                ds = DEPTHS[m]
                for lo_, hi_ in list(zip(ds, ds[1:])) + [(ds[0], ds[-1])]:
                    w1 = per_q(lambda x: win(x["margin"]), lo_, cp)
                    w2 = per_q(lambda x: win(x["margin"]), hi_, cp)
                    g1 = per_q(lambda x: x["margin"], lo_, cp)
                    g2 = per_q(lambda x: x["margin"], hi_, cp)
                    sh = set(w1) & set(w2)
                    if not sh:
                        continue
                    t = dict(lab, cut=cp[0], probe=cp[1], depth=f"{lo_}->{hi_}")
                    rows.append(J.row(dict(t, measure="win_rate_gain"), {q: w2[q] - w1[q] for q in sh}))
                    rows.append(J.row(dict(t, measure="margin_gain"), {q: g2[q] - g1[q] for q in sh}))
                    rows.append(J.row(dict(t, measure="margin_decrease_share"), {q: float(g2[q] < g1[q]) for q in sh}))
            # free short answers (sub20, pre cut): production transfer
            for P in DEPTHS[m]:
                for mode in ("greedy", "sample"):
                    for what in ("value", "foil"):
                        v = {}
                        for u in units:
                            f = F.get(u, {}).get(P, {}).get(mode)
                            if f is not None:
                                v.setdefault(u[0], []).append(f[what])
                        v = {q: float(np.mean(x)) for q, x in v.items()}
                        if v:
                            rows.append(J.row(dict(lab, cut="pre", probe=f"free_{mode}", depth=P, measure=f"produces_{what}"), v))
    # monotonicity violations among win-rate point estimates
    viol = []
    for m in ("tml", "dory", "ouro"):
        for cp in PROBES:
            for sample in ("natural", "synthetic"):
                pts = {r["depth"]: r["estimate"] for r in curves if r["model"] == m and (r["cut"], r["probe"]) == cp
                       and r["sample"] == sample}
                ds = [d for d in DEPTHS[m] if d in pts]
                if len(ds) >= 2:
                    viol.append(dict(model=m, cut=cp[0], probe=cp[1], sample=sample, depths=len(ds),
                                     adjacent_decreases=sum(pts[b] < pts[a] for a, b in zip(ds, ds[1:]))))
    from i_boot import add_bh
    add_bh([r for r in rows if r.get("p") is not None])
    os.makedirs(OUT, exist_ok=True)
    sfx = "" if a.split == "blind" else f"_{a.split}"
    wcsv(f"{OUT}/o2_rows{sfx}.csv", rows)
    wcsv(f"{OUT}/o2_monotonicity{sfx}.csv", viol)
    wcsv(f"{OUT}/o2_leakage{sfx}.csv", [dict(model=k[0], depth=k[1], cut=k[2][0], probe=k[2][1], visible_dropped=v)
                                          for k, v in sorted(leak.items()) if v])
    depth_curves(curves, f"{OUT}/o2_depth_curves{sfx}.pdf", a.split)
    print(f"[o2 stats] rows={len(rows)}")


def depth_curves(curves, path, split):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    if not curves:
        return
    samples = [s for s in ("natural", "synthetic") if any(r["sample"] == s for r in curves)]
    cols = {"tml": "#1f4e79", "dory": "#b35806", "ouro": "#2d7f3e"}
    fig, axes = plt.subplots(len(samples), len(PROBES), figsize=(2.6 * len(PROBES), 2.6 * len(samples)), squeeze=False,
                             sharey=True)
    for i, s in enumerate(samples):
        for j, cp in enumerate(PROBES):
            ax = axes[i][j]
            for m in ("tml", "dory", "ouro"):
                rs = sorted([r for r in curves if r["model"] == m and r["sample"] == s and (r["cut"], r["probe"]) == cp],
                            key=lambda r: r["depth"])
                if not rs:
                    continue
                x = [r["depth"] for r in rs]
                y = [100 * r["estimate"] for r in rs]
                e = [[100 * (r["estimate"] - r["lo"]) for r in rs], [100 * (r["hi"] - r["estimate"]) for r in rs]]
                ax.errorbar(x, y, yerr=e, marker="o", ms=3.5, lw=1.3, capsize=2, color=cols[m], label=m)
            ax.axhline(50, color="#999999", lw=0.7, ls=":")
            ax.set_title(f"{s}: {cp[0]} / {cp[1]}", fontsize=8)
            ax.tick_params(labelsize=7)
            if j == 0:
                ax.set_ylabel("value beats foil (%)", fontsize=8)
            if i == len(samples) - 1:
                ax.set_xlabel("loop depth", fontsize=8)
    axes[0][0].legend(fontsize=7, frameon=False)
    fig.suptitle(f"O2 readout by depth ({split}); 95% cluster-bootstrap CIs", fontsize=9)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


if __name__ == "__main__":
    main()
