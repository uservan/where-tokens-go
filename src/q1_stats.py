"""Phase Q1 statistics (lane QA): probability accumulation across native depths.

Input: outputs/phase_q/q1/q1_{m}_d{P}*.jsonl (q1_run). Pilot rows never enter. Depths outside the Phase N validated
set (TML 2 / 4) enter only if their Q1 scoring gate passed (outputs/phase_q/q1/gate_*.json).

Per unit (item x world) and depth r: m_r = log p_r(value + term) - log p_r(foil + term) (pre-mention cut), absolute
scores lc / lf, normalized share sigmoid(m_r), the length-matched-foil margin, first-diverging-token ranks, mention
recall (copying) and next-unseen margins. Adjacent native pairs a->b: g_ab = m_b - m_a; the telescoping identity
sum g = m_D - m_S is checked per unit. Summaries (blind set = confirmatory, dev reported separately; synthetic and
natural never pooled): mean signed / absolute gain, Dlc and -Dlf (g = Dlc - Dlf exactly: did the correct candidate
rise, the foil fall, or both), crossings, largest-|increment| share of the total path, reversals, first stable correct
depth (incl. never-correct), per-base bootstrap CIs (i_boot, worlds averaged within base, strata equal weight).

Outputs: results/phase_q/q1/{summary.csv, trajectory.csv, first_stable.csv, categories.csv, telescoping.csv,
         depth_curves_{synthetic,natural}.png}, results/phase_q/intervals.csv (lane QA rows),
         outputs/phase_q/q1/margins.jsonl (private per-unit margin table for lane QB; schema results/phase_q/q1/SCHEMA.md)
  .venv/bin/python src/q1_stats.py [--set blind|dev] [--boot 10000]
"""
import argparse
import collections
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from q_common import DEPTHS, N_VALIDATED, OUT, RES, gate_ok, load_rows, unit_id  # noqa: E402
from q_stats import Boot, base_mean, sigmoid  # noqa: E402
from jkl_common import wcsv  # noqa: E402

CUTS = ("pre", "pre_lm", "mention_recall", "mention_next", "down_recall")


def margin(block):
    if not block or "value" not in block or "foil" not in block:
        return None
    return float(sum(block["value"]["lp"]) - sum(block["foil"]["lp"]))


def unit_metrics(r):
    """one q1 record -> flat metrics for that (unit, depth)."""
    pre = r["pre"]
    lc, lf = float(sum(pre["value"]["lp"])), float(sum(pre["foil"]["lp"]))
    m = lc - lf
    if "lmfoil" in pre:
        mlm = lc - float(sum(pre["lmfoil"]["lp"]))
    elif pre.get("lm_source") == "foil_matched":
        mlm = m
    else:
        mlm = None
    d = pre.get("div") or {}
    out = dict(m=m, lc=lc, lf=lf, share=sigmoid(m), m_lm=mlm, lm_source=pre.get("lm_source"),
               div_pos=pre.get("div_pos"), g_div=None if not d else d["v_lp"] - d["f_lp"],
               v_rank=d.get("v_rank"), f_rank=d.get("f_rank"), H=pre["query"].get("H_exact") or pre["query"]["H_topk"],
               tail=pre["query"]["tail"], n_prefix=pre["n_prefix"], prefix_hash=pre["prefix_hash"],
               ntok_v=pre["value"]["ntok"], ntok_f=pre["foil"]["ntok"],
               value_visible=(pre.get("visible") or [None, None])[0])
    for c in ("mention_recall", "mention_next", "mention_nextcf", "down_recall"):
        out[c] = margin(r.get(c))
    if r.get("mention_next"):
        out["next_visible"] = (r["mention_next"].get("visible") or [None])[0]
    if "repeat" in pre:
        mr = sum(pre["repeat"]["value"]) - sum(pre["repeat"]["foil"])
        out["rep_dm"] = abs(mr - m)
    return out


def usable_depths(m):
    return [P for P in DEPTHS[m] if P in N_VALIDATED[m] or gate_ok(m, P)]


def load(m, split):
    """-> {depth: {uid: metrics}}, meta {uid: (qid, world, base, stratum, synthetic, family, length, split)}"""
    D, meta = {}, {}
    for P in usable_depths(m):
        rows = [r for r in load_rows("q1", "q1", m, P) if r["split"] == split]
        if not rows:
            continue
        D[P] = {}
        for r in rows:
            u = unit_id(r["qid"], r["world"])
            D[P][u] = dict(unit_metrics(r), runtime=r["runtime"])
            meta[u] = dict(qid=r["qid"], world=r["world"], base=r["base"], stratum=r["stratum"], synthetic=r["synthetic"],
                           family=r.get("family"), length=r.get("length"), split=r["split"], dataset=r["dataset"])
    return D, meta


def first_stable(ms):
    """ms: margins in depth order -> index of the first depth from which every later margin is > 0, or None."""
    k = None
    for i in range(len(ms) - 1, -1, -1):
        if ms[i] > 0:
            k = i
        else:
            break
    return k


def trajectory(ms):
    """ms: margins at consecutive native depths -> dict of path summaries (no division by the net gain)."""
    g = [b - a for a, b in zip(ms, ms[1:])]
    tot = sum(abs(x) for x in g)
    rev = sum(1 for a, b in zip(g, g[1:]) if a * b < 0)
    return dict(g=g, net=ms[-1] - ms[0], tele_err=abs(sum(g) - (ms[-1] - ms[0])),
                largest_share=(max(abs(x) for x in g) / tot) if tot > 1e-9 else None,
                largest_idx=int(np.argmax([abs(x) for x in g])) if g else None, reversals=rev,
                cross_up=sum(1 for a, b in zip(ms, ms[1:]) if a <= 0 < b),
                cross_down=sum(1 for a, b in zip(ms, ms[1:]) if a > 0 >= b))


def write_margins(allrows):
    p = f"{OUT}/q1/margins.jsonl"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w") as fh:
        for r in allrows:
            fh.write(json.dumps(r) + "\n")
    os.replace(p + ".tmp", p)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="blind")
    ap.add_argument("--boot", type=int, default=10000)
    a = ap.parse_args(argv)
    summ, traj_rows, fs_rows, cat_rows, tele_rows, iv_rows, mrows = [], [], [], [], [], [], []
    curves = {}
    for split in ("dev", "blind"):
        for m in DEPTHS:
            D, meta = load(m, split)
            for u in {u for P in D for u in D[P]}:
                for P in D:
                    if u in D[P]:
                        x = D[P][u]
                        mrows.append(dict(uid=u, model=m, depth=P, **meta[u], m=x["m"], lc=x["lc"], lf=x["lf"],
                                          m_lm=x["m_lm"], mention_recall=x["mention_recall"], mention_next=x["mention_next"],
                                          mention_nextcf=x["mention_nextcf"],
                                          down_recall=x["down_recall"], g_div=x["g_div"], div_pos=x["div_pos"],
                                          prefix_hash=x["prefix_hash"], n_prefix=x["n_prefix"], runtime=x["runtime"]))
            if split != a.set:
                continue
            ds = sorted(D)
            for kind in ("synthetic", "natural"):
                U = [u for u in meta if meta[u]["synthetic"] == (kind == "synthetic")]
                if not U or len(ds) < 1:
                    continue
                base_of = {u: meta[u]["base"] for u in U}
                strat = {meta[u]["base"]: meta[u]["stratum"] for u in U}
                B = Boot(set(base_of.values()), strat, b=a.boot)
                lab = dict(model=m, kind=kind, set=split)
                # depth curves (per-depth means with CIs) for every cut
                for P in ds:
                    for c in ("m", "lc", "lf", "share", "m_lm", "mention_recall", "mention_next", "mention_nextcf", "down_recall", "H"):
                        vals = base_mean({u: D[P][u].get(c) for u in U if u in D[P]}, base_of)
                        r = B.row(dict(lab, depth=P, measure=c), vals)
                        summ.append(r)
                        if c == "m":
                            curves.setdefault(kind, {}).setdefault(m, []).append((P, r["estimate"], r["lo"], r["hi"]))
                # complete-case trajectories over all usable native depths
                full = [u for u in U if all(u in D[P] for P in ds)]
                if len(ds) >= 2:
                    T = {u: trajectory([D[P][u]["m"] for P in ds]) for u in full}
                    tele_rows.append(dict(lab, depths="/".join(map(str, ds)), units=len(full),
                                          tele_err_max=max([t["tele_err"] for t in T.values()] or [0.0]),
                                          passes=bool(all(t["tele_err"] < 1e-9 for t in T.values()))))
                    for c, f in (("net_gain", lambda t: t["net"]), ("largest_increment_share", lambda t: t["largest_share"]),
                                 ("reversals", lambda t: t["reversals"]), ("cross_up", lambda t: t["cross_up"]),
                                 ("cross_down", lambda t: t["cross_down"])):
                        traj_rows.append(B.row(dict(lab, depths="/".join(map(str, ds)), measure=c),
                                               base_mean({u: f(T[u]) for u in T}, base_of)))
                    li = collections.Counter(T[u]["largest_idx"] for u in T if T[u]["largest_share"] is not None)
                    for i, n in sorted(li.items()):
                        traj_rows.append(dict(lab, depths="/".join(map(str, ds)), measure=f"largest_at_{ds[i]}->{ds[i + 1]}",
                                              n=len(T), estimate=round(n / max(1, len(T)), 5)))
                    fs = collections.Counter()
                    for u in full:
                        k = first_stable([D[P][u]["m"] for P in ds])
                        fs["never" if k is None else str(ds[k])] += 1
                    for k, n in sorted(fs.items()):
                        fs_rows.append(dict(lab, first_stable_correct_depth=k, units=n, share=round(n / max(1, len(full)), 5)))
                # adjacent native intervals
                for pa, pb in zip(ds, ds[1:]):
                    both = [u for u in U if u in D[pa] and u in D[pb]]
                    il = dict(lab, interval=f"{pa}->{pb}")
                    for c in ("m", "m_lm", "mention_recall", "mention_next", "mention_nextcf", "down_recall", "g_div", "lc", "lf"):
                        g = {u: (D[pb][u][c] - D[pa][u][c]) if D[pb][u].get(c) is not None and D[pa][u].get(c) is not None else None
                             for u in both}
                        meas = {"m": "g", "lc": "d_lc", "lf": "d_lf"}.get(c, f"g_{c}")
                        r = B.row(dict(il, measure=meas), base_mean(g, base_of))
                        iv_rows.append(r)
                        if c == "m":
                            iv_rows.append(B.row(dict(il, measure="abs_g"), base_mean({u: abs(v) for u, v in g.items()}, base_of)))
                    # world-specific (paired counterfactual world control; synthetic only)
                    if kind == "synthetic":
                        for w in ("A", "B"):
                            g = {u: D[pb][u]["m"] - D[pa][u]["m"] for u in both if meta[u]["world"] == w}
                            iv_rows.append(B.row(dict(il, measure=f"g_world{w}"), base_mean(g, base_of)))
                    cats = collections.Counter()
                    for u in both:
                        dc, df = D[pb][u]["lc"] - D[pa][u]["lc"], D[pb][u]["lf"] - D[pa][u]["lf"]
                        cats[("correct_rose" if dc > 0 else "correct_fell") + "&" + ("foil_fell" if df < 0 else "foil_rose")] += 1
                    for k, n in sorted(cats.items()):
                        cat_rows.append(dict(il, category=k, units=n, share=round(n / max(1, len(both)), 5)))
                    iv_rows.append(B.row(dict(il, measure="cross_up"),
                                         base_mean({u: float(D[pa][u]["m"] <= 0 < D[pb][u]["m"]) for u in both}, base_of)))
                    iv_rows.append(B.row(dict(il, measure="cross_down"),
                                         base_mean({u: float(D[pa][u]["m"] > 0 >= D[pb][u]["m"]) for u in both}, base_of)))
            # depth-curve figure data (trajectories for all units) kept in memory for the plot below
            if split == a.set:
                curves.setdefault("_units", {})[m] = (sorted(D), {u: [D[P][u]["m"] if u in D[P] else None for P in sorted(D)]
                                                                  for u in meta}, {u: meta[u]["synthetic"] for u in meta})
    write_margins(mrows)
    from i_boot import add_bh
    add_bh(iv_rows)
    os.makedirs(f"{RES}/q1", exist_ok=True)
    wcsv(f"{RES}/q1/summary.csv", summ or [dict(note="no q1 rows yet")])
    wcsv(f"{RES}/q1/trajectory.csv", traj_rows or [dict(note="no complete trajectories yet")])
    wcsv(f"{RES}/q1/first_stable.csv", fs_rows or [dict(note="none")])
    wcsv(f"{RES}/q1/categories.csv", cat_rows or [dict(note="none")])
    wcsv(f"{RES}/q1/telescoping.csv", tele_rows or [dict(note="none")])
    wcsv(f"{RES}/q1/intervals.csv", iv_rows or [dict(note="none")])
    plot(curves, a.set)
    print(f"[q1_stats] set={a.set} summary={len(summ)} intervals={len(iv_rows)} margins={len(mrows)}")


def plot(curves, split):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    U = curves.get("_units", {})
    for kind in ("synthetic", "natural"):
        ms = [m for m in DEPTHS if m in U and any(s == (kind == "synthetic") for s in U[m][2].values())]
        if not ms:
            continue
        fig, axes = plt.subplots(1, len(ms), figsize=(4.2 * len(ms), 3.6), squeeze=False)
        for ax, m in zip(axes[0], ms):
            ds, traj, syn = U[m]
            for u, v in traj.items():
                if syn[u] != (kind == "synthetic"):
                    continue
                pts = [(d, x) for d, x in zip(ds, v) if x is not None]
                if len(pts) > 1:
                    ax.plot(*zip(*pts), color="#9aa5b1", lw=.3, alpha=.25)
            c = curves.get(kind, {}).get(m, [])
            if c:
                d, e, lo, hi = zip(*[x for x in c if x[1] is not None])
                ax.errorbar(d, e, yerr=[np.array(e) - np.array(lo), np.array(hi) - np.array(e)], color="#1f4e79",
                            lw=2, capsize=3, label="mean (base bootstrap 95% CI)")
            ax.axhline(0, color="k", lw=.6)
            ax.set_xticks(ds)
            ax.set_xlabel("native depth")
            ax.set_title(m)
            ax.set_ylabel("pre-mention margin log p(correct) - log p(foil)")
        axes[0][0].legend(fontsize=7, loc="best")
        fig.suptitle(f"Q1 margin by native depth, {kind} {split} (every unit in grey)", fontsize=10)
        fig.tight_layout()
        fig.savefig(f"{RES}/q1/depth_curves_{kind}.png", dpi=130)
        plt.close(fig)


if __name__ == "__main__":
    main()
