"""Phase P lane PC, P4 statistics: depth curves, matched attention / causal contrasts, within-question tie-aware rank
correlations (frozen before any blind P4 outcome).

Unit = O1 base (P4 uses world A only). Strata weighted equally (synthetic cells / natural datasets separately);
i_boot.Joint cluster bootstrap over bases, 10,000 draws, seed 417; BH within lane over every row of secondary.csv.
Within-question correlation: Spearman with average ranks for ties over the followed units of one question (parents,
controls, quartile positions and their controls), for (attention mass from the query summed over passes, motion,
S-vs-D JS, late K drift) against |delta margin| of the all-pass rollback; questions with < 4 units or a constant
vector are dropped from that statistic only. Attention alone never establishes use: the causal contrast is reported
next to it.
  PYTHONPATH=src .venv/bin/python src/p4_stats.py
"""
import collections
import csv
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i_boot import Joint, add_bh, row  # noqa: E402

OUT = "outputs/phase_p/p4"
RES = "results/phase_p/p4"


def ranks(x):
    x = np.asarray(x, float)
    o = np.argsort(x, kind="mergesort")
    r = np.empty(len(x))
    r[o] = np.arange(len(x), dtype=float)
    for v in np.unique(x):   # average ranks for ties
        m = x == v
        if m.sum() > 1:
            r[m] = r[m].mean()
    return r


def spearman(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ok = np.isfinite(a) & np.isfinite(b)
    a, b = a[ok], b[ok]
    if len(a) < 4 or np.ptp(a) == 0 or np.ptp(b) == 0:
        return None
    ra, rb = ranks(a), ranks(b)
    return float(np.corrcoef(ra, rb)[0, 1])


def late_kd(u):
    v = [x[-1] for x in (u.get("kd1") or {}).values() if x and x[-1] is not None]
    return float(np.mean(v)) if v else np.nan


def attn_sum(u):
    return float(np.sum(u["attn_mean"])) if u.get("attn_mean") else np.nan


def item_values(r):
    U = r["units"]
    dm = [abs(u["causal"]["roll_all"]["dm"]) for u in U]
    v = {}
    for nm, f in (("attn", attn_sum), ("motion", lambda u: u["motion"]), ("js_sd", lambda u: u["js_sd"]),
                  ("late_kdrift", late_kd)):
        rho = spearman([f(u) for u in U], dm)
        if rho is not None:
            v[f"rho_{nm}_vs_absdm"] = rho
    by = {u["name"]: u for u in U}
    D = r["D"]
    par = [u for u in U if u["kind"] == "parent"]
    for p in par:
        c = next((u for u in U if u["kind"] == "control" and u.get("ctl_of") == p["name"]), None)
        if c is None:
            continue
        key = p["name"].split(":")[0]
        v[f"{key}_parent_minus_control_absdm"] = abs(p["causal"]["roll_all"]["dm"]) - abs(c["causal"]["roll_all"]["dm"])
        v[f"{key}_parent_minus_control_dm"] = p["causal"]["roll_all"]["dm"] - c["causal"]["roll_all"]["dm"]
        if p.get("attn_mean") and c.get("attn_mean"):
            v[f"{key}_parent_minus_control_attn_lastpass"] = p["attn_mean"][-1] - c["attn_mean"][-1]
        for k in range(2, D + 1):
            a, b = p["causal"].get(f"swap_{k}"), c["causal"].get(f"swap_{k}")
            if a and b:
                v[f"{key}_parent_minus_control_dm_swap{k}"] = a["dm"] - b["dm"]
    for q in ("hm_lj", "lm_hj"):
        d1, d2 = [], []
        for u in U:
            if u["kind"] == q:
                c = by.get(u["name"] + "_ctl")
                if c:
                    d1.append(abs(u["causal"]["roll_all"]["dm"]) - abs(c["causal"]["roll_all"]["dm"]))
                    if u.get("attn_mean") and c.get("attn_mean"):
                        d2.append(attn_sum(u) - attn_sum(c))
        if d1:
            v[f"{q}_minus_ctl_absdm"] = float(np.mean(d1))
        if d2:
            v[f"{q}_minus_ctl_attn"] = float(np.mean(d2))
    rd = r.get("readout", {})
    if str(D) in rd and "1" in rd:
        v["readout_margin_D_minus_1"] = rd[str(D)] - rd["1"]
    return v


def depth_curves(recs):
    """mean per pass of displacement / K drift / attention mass for each unit kind."""
    acc = collections.defaultdict(list)
    for r in recs:
        for u in r["units"]:
            for p in range(r["D"]):
                if u.get("disp_loop") and u["disp_loop"][p] is not None:
                    acc[(r["model"], r["kind"], u["kind"], "disp_loop", p + 1)].append(u["disp_loop"][p])
                kd = [x[p] for x in (u.get("kd1") or {}).values() if x[p] is not None]
                if kd:
                    acc[(r["model"], r["kind"], u["kind"], "kdrift_vs_pass1", p + 1)].append(float(np.mean(kd)))
                vd = [x[p] for x in (u.get("vd1") or {}).values() if x[p] is not None]
                if vd:
                    acc[(r["model"], r["kind"], u["kind"], "vdrift_vs_pass1", p + 1)].append(float(np.mean(vd)))
                if u.get("attn_mean"):
                    acc[(r["model"], r["kind"], u["kind"], "attn_mass", p + 1)].append(u["attn_mean"][p])
            for k, c in u["causal"].items():
                acc[(r["model"], r["kind"], u["kind"], f"absdm_{k}", 0)].append(abs(c["dm"]))
    return [dict(model=k[0], kind=k[1], unit=k[2], metric=k[3], pass_=k[4], n=len(v), mean=float(np.mean(v)),
                 se=float(np.std(v) / np.sqrt(len(v)))) for k, v in sorted(acc.items())]


def figure(curves):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    mets = ["disp_loop", "kdrift_vs_pass1", "attn_mass"]
    models = sorted({c["model"] for c in curves})
    if not models:
        return
    fig, ax = plt.subplots(len(models), 3, figsize=(12, 3.2 * len(models)), squeeze=False)
    col = {"parent": "#1f5fa8", "control": "#9aa5b1", "hm_lj": "#c2571a", "lm_hj": "#2a8a5a"}
    for i, m in enumerate(models):
        for j, met in enumerate(mets):
            a = ax[i][j]
            for unit, cc in col.items():
                pts = sorted([(c["pass_"], c["mean"], c["se"]) for c in curves if c["model"] == m and c["metric"] == met
                              and c["unit"] == unit and c["kind"] == "synthetic"])
                if pts:
                    x, y, e = zip(*pts)
                    a.errorbar(x, y, yerr=e, color=cc, label=unit, marker="o", ms=3, lw=1.5)
            a.set_title(f"{m}: {met}", fontsize=10)
            a.set_xlabel("pass")
            a.spines[["top", "right"]].set_visible(False)
        ax[i][0].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(f"{RES}/fig_p4_depth.png", dpi=150)


def main():
    import glob
    os.makedirs(RES, exist_ok=True)
    recs = []
    for p in sorted(glob.glob(f"{OUT}/run_*.jsonl")):
        for l in open(p):
            r = json.loads(l)
            if r.get("eligible") and r.get("split") == "blind":
                recs.append(r)
    rows = []
    for m in sorted({r["model"] for r in recs}):
        for kind in ("synthetic", "natural"):
            R = [r for r in recs if r["model"] == m and r["kind"] == kind]
            if not R:
                continue
            V = {r["base"]: item_values(r) for r in R}
            st = {r["base"]: r["stratum"] for r in R}
            J = Joint(sorted(V), lambda u: st[u], lambda u: u)
            for k in sorted({k for v in V.values() for k in v}):
                pt, bs, n, nds = J.stat({u: V[u].get(k) for u in V})
                if pt is not None:
                    rows.append(row(dict(model=m, kind=kind, contrast=k), pt, bs, n, nds))
            ev = [r["eager_vs_sdpa_js"] for r in R]
            rows.append(dict(model=m, kind=kind, contrast="diag_eager_vs_sdpa_query_js_max", n=len(ev),
                             estimate=float(np.max(ev))))
    add_bh([r for r in rows if r.get("p") is not None])
    if rows:
        keys = ["model", "kind", "contrast", "n", "estimate", "lo", "hi", "p", "q_bh", "n_by_dataset"]
        with open(f"{RES}/secondary.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
    curves = depth_curves(recs)
    if curves:
        with open(f"{RES}/depth_curves.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(curves[0]))
            w.writeheader()
            w.writerows(curves)
        figure(curves)
    print(f"[p4 stats] {len(recs)} items, {len(rows)} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
