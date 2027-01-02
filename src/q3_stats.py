"""Phase Q lane QB, Q3 analysis (frozen before blind outcomes): primary H / R rows, secondary decomposition tables, plots.

Primary (plan "Analysis and handoff"): per model, mean H and mean R on the final native interval (q3_core.FINAL),
synthetic blind units, worlds averaged within problem (base), equal weight per family x length stratum (i_boot.Joint
datasets = stratum), paired base-cluster bootstrap 10,000 draws seed 417 (one draw matrix shared by every contrast of a
model), centered two-sided plus-one p. Holm over the six Q3 primaries is done by lane QA's report (unavailable -> p=1
there only). Secondary: every adjacent interval, path-1 (history at pass 1), interaction, |g| shares, signs, absolute
margins, per family / per length, K vs V, controls; BH within the lane.
  PYTHONPATH=src .venv/bin/python src/q3_stats.py            -> results/phase_q/{primary_parts/qb.csv, q3/*.csv, *.png}
"""
import collections
import csv
import glob
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import q3_core as C  # noqa: E402
from i_boot import Joint, add_bh, summarize  # noqa: E402

RUNTIME = {"dory": "dory_hf_fp32_B1", "ouro": "ouro_hf_official_fp32_B1", "tml": "none_validated"}
EXPECTED_BASES = 1048   # O1 blind synthetic bases (Q0 manifest: 1200 synthetic minus 152 dev); fewer -> interim
PRIMARY_COLS = ["test", "model", "contrast", "measure", "n", "estimate", "lo", "hi", "p", "status", "runtime"]


def load(m, which="blind"):
    rows = []
    for p in sorted(glob.glob(f"{C.OUT}/{m}_{which}*.jsonl")):
        rows += C.load_jsonl(p)
    seen, out = set(), []
    for r in rows:
        if r["key"] in seen:
            continue
        seen.add(r["key"])
        out.append(r)
    return out


def cellmap(r, validated_only=True):
    """(r, k) -> margin; cells whose runtime was not validated (ok False: P0 intervention / readout gate) are dropped."""
    return {tuple(map(int, k.split(","))): v["m"] for k, v in r["cells"].items()
            if not validated_only or v.get("ok", True)}


def units(rows, m, a, b, fn=None):
    """-> {base: dict(stratum, family, length, worlds, vals: dict measure -> world-averaged value)}."""
    by = collections.defaultdict(list)
    for r in rows:
        if r.get("model", m) != m:
            continue
        d = C.decompose(cellmap(r), a, b)
        if d is None:
            continue
        if fn:
            d.update(fn(r, d) or {})
        by[r["base"]].append((r, d))
    U = {}
    for base, lst in by.items():
        r0 = lst[0][0]
        keys = set.intersection(*[set(k for k, v in d.items() if isinstance(v, (int, float))) for _, d in lst])
        vals = {k: float(np.mean([d[k] for _, d in lst])) for k in keys}
        U[base] = dict(stratum=r0["stratum"], family=r0["family"], length=r0["length"],
                       worlds=sorted(r["world"] for r, _ in lst), vals=vals)
    return U


def joint(U, nboot=10000):
    return Joint(sorted(U), lambda u: U[u]["stratum"], lambda u: u, b=nboot)


def est(J, U, meas, subset=None):
    vals = {u: x["vals"].get(meas) for u, x in U.items() if subset is None or subset(x)}
    pt, bs, n, nds = J.stat(vals)
    lo, hi, p = summarize(pt, bs)
    return dict(n=n, estimate=pt, lo=lo, hi=hi, p=p)


def primary(rows, m, a, b, nboot=10000):
    out = []
    U = units(rows, m, a, b)
    for meas in ("H", "R"):
        base = dict(test=f"Q3-{meas}-{m}", model=m, contrast=f"{a}->{b}", measure=f"mean {meas}",
                    runtime=RUNTIME.get(m, ""))
        if not U:
            out.append(dict(base, n=0, estimate=None, lo=None, hi=None, p=None, status="unavailable"))
            continue
        J = joint(U, nboot)
        e = est(J, U, meas)
        out.append(dict(base, **e, status="available"))
    # H + R = g_ab identity per case (CONTRACT: required before `available`)
    res = [abs(C.decompose(cellmap(r), a, b)["resid"]) for r in rows if C.decompose(cellmap(r), a, b)]
    out.append(dict(test=f"Q3-HR-identity-{m}", model=m, contrast=f"{a}->{b}", measure="max |H+R-g| per unit",
                    n=len(res), estimate=max(res) if res else None, lo=None, hi=None, p=None,
                    status="diagnostic", runtime=RUNTIME.get(m, "")))
    if res and max(res) > 1e-9:
        for r in out[:-1]:
            if r["status"] == "available":
                r["status"] = "diagnostic"
    return out


def secondary(rows, m, nboot=10000):
    out = []
    for a, b in C.intervals(m):
        def ctl(r, d, b=b, a=a):
            c, o = r.get("ctrl") or {}, {}
            mb = d["m_b"]
            if c.get("_ok") is False or (a, b) != tuple(C.FINAL[m]):   # controls exist at the final interval only
                c = {}
            for nm, v in c.items():
                if not isinstance(v, dict):       # flags such as "_ok" (runtime validity), not control arms
                    continue
                o[f"ctl_{nm}"] = mb - v["m"]       # effect of the control edit on M(b,b)
            if isinstance(c.get(f"k_only_{b},{a}"), dict) and isinstance(c.get(f"v_only_{b},{a}"), dict):
                hk, hv = mb - c[f"k_only_{b},{a}"]["m"], mb - c[f"v_only_{b},{a}"]["m"]
                o.update(H_K=hk, H_V=hv, H_KV_inter=d["H"] - hk - hv)
            o.update(absH=abs(d["H"]), absR=abs(d["R"]), absg=abs(d["g"]), H_pos=float(d["H"] > 0),
                     R_pos=float(d["R"] > 0), g_pos=float(d["g"] > 0), win_a=float(d["m_a"] > 0),
                     win_b=float(d["m_b"] > 0), cross_up=float(d["m_a"] <= 0 < d["m_b"]),
                     cross_down=float(d["m_a"] > 0 >= d["m_b"]))
            for i, x in enumerate(d.get("ladder") or []):
                o[f"ladder_{i + 2}"] = x
            return o
        U = units(rows, m, a, b, ctl)
        if not U:
            continue
        J = joint(U, nboot)
        meas = sorted(set().union(*[set(x["vals"]) for x in U.values()]) - {"a", "b", "resid"})
        for ms in meas:
            for scope, sub in [("all", None)] + [(f"family={f}", (lambda x, f=f: x["family"] == f))
                                                 for f in sorted({x["family"] for x in U.values()})] + \
                    [(f"length={L}", (lambda x, L=L: x["length"] == L)) for L in sorted({x["length"] for x in U.values()})]:
                if scope != "all" and ms not in ("H", "R", "g", "R1", "H1", "inter"):
                    continue
                e = est(J, U, ms, sub)
                if e["n"]:
                    out.append(dict(model=m, interval=f"{a}->{b}", measure=ms, scope=scope, **e))
        # share of |g| from |H| (ratio of means; never per-item division by a near-zero gain)
        sh = [x["vals"]["absH"] / (x["vals"]["absH"] + x["vals"]["absR"]) for x in U.values()
              if x["vals"]["absH"] + x["vals"]["absR"] > 1e-6]
        out.append(dict(model=m, interval=f"{a}->{b}", measure="absH_share_median", scope="all", n=len(sh),
                        estimate=float(np.median(sh)) if sh else None, lo=None, hi=None, p=None))
    return out


def spans(m, which, nboot=10000):
    """dependency vs matched control at (b, a): H_dep = M(b,b) - M_dep(b,a), H_ctl (mean over control sets),
    specificity = M_ctl - M_dep; parents K-only / V-only. Worlds averaged within base, strata equal weight."""
    rows = [r for r in C.load_jsonl(f"{C.OUT}/spans_{m}_{which}.jsonl") if r.get("ok")]
    by = collections.defaultdict(list)
    for r in rows:
        if not r.get("ctl_kv"):
            continue
        mc = float(np.mean([c["m"] for c in r["ctl_kv"]]))
        by[r["base"]].append(dict(H_dep=r["native"] - r["dep_kv"], H_ctl=r["native"] - mc, spec=mc - r["dep_kv"],
                                  H_dep_K=r["native"] - r["dep_k"], H_dep_V=r["native"] - r["dep_v"],
                                  stratum=r["stratum"]))
    if not by:
        return []
    U = {b: dict(stratum=v[0]["stratum"], vals={k: float(np.mean([x[k] for x in v])) for k in v[0] if k != "stratum"})
         for b, v in by.items()}
    J = joint(U, nboot)
    a, b = C.FINAL[m]
    return [dict(model=m, interval=f"{a}->{b}", measure=f"span_{ms}", scope="p3_spans_sub25", **est(J, U, ms))
            for ms in ("H_dep", "H_ctl", "spec", "H_dep_K", "H_dep_V")]


def fmt(x):
    return "" if x is None else (f"{x:.5g}" if isinstance(x, float) else x)


def write_csv(path, rows, cols):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: fmt(r.get(k)) for k in cols})


def plot(sec, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ms = [m for m in C.MODELS if any(r["model"] == m for r in sec)]
    if not ms:
        return
    fig, axes = plt.subplots(1, len(ms), figsize=(4.2 * len(ms), 3.4), squeeze=False)
    for ax, m in zip(axes[0], ms):
        ivs = [f"{a}->{b}" for a, b in C.intervals(m)]
        g = lambda iv, ms_: next((r for r in sec if r["model"] == m and r["interval"] == iv and r["measure"] == ms_  # noqa: E731
                                  and r["scope"] == "all"), None)
        x = np.arange(len(ivs))
        for j, (ms_, col) in enumerate((("H", "#4C72B0"), ("R", "#DD8452"), ("g", "#555555"))):
            ys = [g(iv, ms_) for iv in ivs]
            v = [y["estimate"] if y else np.nan for y in ys]
            lo = [y["estimate"] - y["lo"] if y and y["lo"] is not None else 0 for y in ys]
            hi = [y["hi"] - y["estimate"] if y and y["hi"] is not None else 0 for y in ys]
            ax.bar(x + (j - 1) * .27, v, .26, yerr=[lo, hi], color=col, label={"H": "H historical release",
                   "R": "R remaining change", "g": "g = H + R"}[ms_], capsize=2)
        ax.axhline(0, color="k", lw=.6)
        ax.set_xticks(x, ivs)
        ax.set_title(m)
        ax.set_ylabel("margin change (nats)")
    axes[0][0].legend(fontsize=7, frameon=False)
    fig.suptitle("Q3 gain decomposition (synthetic, pre-mention; 95% base-cluster CI)", fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def validation():
    """results/phase_q/validation_parts/qb.csv from the Q3 gate files (model, variant, depth, metric, value, threshold,
    passes, source)."""
    import json
    rows = []
    for m in C.MODELS:
        f = f"{C.OUT}/gate_{m}.json"
        if not os.path.exists(f):
            rows.append(dict(model=m, variant="q3_gate", depth="", metric="gate_run", value="absent", threshold="",
                             passes=False if m != "tml" else "", source="unavailable" if m == "tml" else f))
            continue
        g = json.load(open(f))
        ds = ",".join(map(str, g["depths"]))
        for k, thr, ok in (("oneshot_lp_err_median", .02, lambda v: v is not None and v <= .02),
                           ("oneshot_lp_err_max", .1, lambda v: v is not None and v <= .1),
                           ("identity_err_max", 0, lambda v: v == 0), ("repeat_err_max", 0, lambda v: v == 0),
                           ("donor_immutable", True, bool), ("bypass_applied_all", True, bool),
                           ("bypass_disarmed", True, bool), ("prompt_ids_match_o2_p3", True, bool),
                           ("gate_pass", True, bool)):
            rows.append(dict(model=m, variant="q3_gate_p0backend_fp32_B1", depth=ds, metric=k, value=g.get(k),
                             threshold=thr, passes=ok(g.get(k)), source=f))
        for r, v in g.get("p0_intervention_ok", {}).items():
            rows.append(dict(model=m, variant="p0_intervention_ok", depth=r, metric="intervention_validated", value=v,
                             threshold=True, passes=v, source="results/phase_p/p0/backend_verdict.json"))
    write_csv(f"{C.RES}/validation_parts/qb.csv", rows,
              ["model", "variant", "depth", "metric", "value", "threshold", "passes", "source"])


def main(which="blind"):
    if which == "blind":
        validation()
    prim, sec = [], []
    for m in C.MODELS:
        rows = load(m, which)
        a, b = C.FINAL[m]
        pr = primary(rows, m, a, b)
        n_exp = EXPECTED_BASES
        n_have = len(units(rows, m, a, b))
        for r in pr:
            if r["status"] == "available" and n_have < n_exp:
                r["status"] = "interim"
            if r["status"] == "available" and which != "blind":
                r["status"] = "diagnostic"
            if r["status"] == "available" and any(not x.get("donor_immutable", True) for x in rows):
                r["status"] = "diagnostic"
        prim += pr
        sec += (secondary(rows, m) if rows else []) + spans(m, which)
    add_bh(sec)
    tag = "" if which == "blind" else f"_{which}"
    if which == "blind":
        write_csv(f"{C.RES}/primary_parts/qb.csv", [r for r in prim if "identity" not in r["test"]], PRIMARY_COLS)
        write_csv(f"{C.RES}/q3/hr_identity.csv", [r for r in prim if "identity" in r["test"]], PRIMARY_COLS)
    write_csv(f"{C.RES}/q3/decomposition{tag}.csv", sec,
              ["model", "interval", "measure", "scope", "n", "estimate", "lo", "hi", "p", "q_bh"])
    plot(sec, f"{C.RES}/q3/gain_decomposition{tag}.png")
    print(f"[q3_stats] {which}: primary {len(prim)} rows, secondary {len(sec)} rows")
    return prim, sec


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "blind")
