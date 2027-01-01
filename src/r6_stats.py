"""Phase R lane RB, R6: smaller native updates or loss of sensitivity to history? Q3 H / R across intervals.

Reuses lane QB's Q3 triangular grid M(r,k) (outputs/phase_q/q3/{m}_{set}*.jsonl via q3_stats.load / cellmap, read-only)
and its exact decomposition q3_core.decompose: for a -> b, g = M(b,b) - M(a,a), historical release H = M(b,b) - M(b,a),
remaining change R = M(b,a) - M(a,a) (R includes coda, architecture and mixed-cache effects; never called pure local
computation), path-1 sensitivity R1 = M(b,1) - M(a,1), H1 = g - R1, interaction = R - R1.
Per interval: per-added-pass slopes x_pp = x / (b - a) (labelled; Dory 2->4 is one observed interval).
Early vs late: early = the first interval whose three cells are validated for >= 1 unit, late = the final native
interval (q3_core.FINAL). Per unit: D_x = x_pp(late) - x_pp(early) for x in g, H, R (and H1, R1, interaction);
identity D_g = D_H + D_R is verified per unit (max |residual| reported) and for the bootstrap means (same draws).
Smaller native updates show as a shrinking |R_pp| / |g_pp| with H intact; loss of sensitivity to history as a
shrinking H_pp (and H1_pp). Both can coexist. Validated cells only for 'available'; all cells as 'diagnostic'.
  PYTHONPATH=src .venv/bin/python src/r6_stats.py [--boot 10000]
Outputs: results/phase_r/rb/r6_{intervals,early_late,identity,coverage}.csv
"""
import argparse
import collections
import sys
import os

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rb_common as RB  # noqa: E402

COMP = ("g", "H", "R", "H1", "R1", "inter")


def unit_decomps(rows, m, validated_only=True):
    """-> list of dict(base, stratum, world, ivs: {(a, b): decomposition})."""
    import q3_core as C
    from q3_stats import cellmap
    out = []
    for r in rows:
        M = cellmap(r, validated_only)
        ivs = {}
        for a, b in C.intervals(m):
            d = C.decompose(M, a, b)
            if d is not None:
                ivs[(a, b)] = d
        out.append(dict(base=r["base"], stratum=r["stratum"], world=r.get("world"), ivs=ivs))
    return out


def per_pass(d):
    n = d["b"] - d["a"]
    return {f"{k}_pp": d[k] / n for k in COMP if d.get(k) is not None}


def early_late_unit(U, early, late):
    """per-unit late - early per-pass differences and the identity residual (pure)."""
    e, l_ = U["ivs"].get(early), U["ivs"].get(late)
    if e is None or l_ is None:
        return None
    pe, pl = per_pass(e), per_pass(l_)
    o = {f"D_{k}": pl[f"{k}_pp"] - pe[f"{k}_pp"] for k in COMP if f"{k}_pp" in pe and f"{k}_pp" in pl}
    o["resid"] = o["D_g"] - (o["D_H"] + o["D_R"])
    o["base"], o["stratum"] = U["base"], U["stratum"]
    return o


def choose_early(units, m):
    import q3_core as C
    for iv in C.intervals(m):
        if iv != C.FINAL[m] and any(iv in u["ivs"] for u in units):
            return iv
    return None


def analyze(m, which, rows, nb, validated_only):
    import q3_core as C
    status = "available" if validated_only else "diagnostic (unvalidated cells included)"
    U = unit_decomps(rows, m, validated_only)
    B = RB.Boot({u["base"]: u["stratum"] for u in U}, b=nb)
    lab0 = dict(model=m, split=which, kind="synthetic", cells="validated" if validated_only else "all", status=status)
    IV, EL, ID = [], [], []
    for (a, b) in C.intervals(m):
        L = []
        for u in U:
            d = u["ivs"].get((a, b))
            if d is None:
                continue
            x = dict(base=u["base"], **{k: d.get(k) for k in COMP}, **per_pass(d), absH=abs(d["H"]), absR=abs(d["R"]),
                     resid=d["resid"])
            L.append(x)
        if not L:
            IV.append(dict(lab0, interval=RB.interval_label(a, b), n=0, measure="all", note="no decomposable units"))
            continue
        ID.append(dict(lab0, interval=RB.interval_label(a, b), units=len(L), HR_identity_max_abs_resid=RB.r5(
            max(abs(x["resid"]) for x in L))))
        for k in COMP + tuple(f"{c}_pp" for c in COMP) + ("absH", "absR"):
            r = B.mean(RB.base_mean(L, k))
            if r["n"]:
                IV.append(dict(lab0, interval=RB.interval_label(a, b), a=a, b=b, measure=k,
                               per_pass=k.endswith("_pp"), **r))
        r = B.ratio(RB.base_mean(L, "absH"), {k_: v + RB.base_mean(L, "absR").get(k_, 0.0)
                                              for k_, v in RB.base_mean(L, "absH").items()})
        IV.append(dict(lab0, interval=RB.interval_label(a, b), a=a, b=b, measure="share |H| / (|H|+|R|) ratio of sums", **r))
    early, late = choose_early(U, m), C.FINAL[m]
    if early is None:
        EL.append(dict(lab0, early=None, late=f"{late[0]}->{late[1]}", measure="all", n=0,
                       note="no earlier interval with decomposable (validated) cells"))
        return IV, EL, ID, U
    X = [x for x in (early_late_unit(u, early, late) for u in U) if x is not None]
    lab = dict(lab0, early=f"{early[0]}->{early[1]}", late=f"{late[0]}->{late[1]}",
               note="per-added-pass slopes: late_pp - early_pp")
    if not X:
        EL.append(dict(lab, measure="all", n=0, note="no unit with both intervals"))
        return IV, EL, ID, U
    ID.append(dict(lab0, interval=f"late-early {lab['late']} vs {lab['early']}", units=len(X),
                   dg_eq_dH_plus_dR_max_abs_resid=RB.r5(max(abs(x["resid"]) for x in X))))
    res = {}
    for k in COMP:
        r = B.mean(RB.base_mean(X, f"D_{k}"))
        res[k] = r
        if r["n"]:
            EL.append(dict(lab, measure=f"D_{k}_pp", **r))
    if all(res[k]["estimate"] is not None for k in ("g", "H", "R")):
        EL.append(dict(lab, measure="bootstrap-mean identity D_g - (D_H + D_R)",
                       n=res["g"]["n"], estimate=RB.r5(res["g"]["estimate"] - res["H"]["estimate"] - res["R"]["estimate"])))
    return IV, EL, ID, U


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=RB.NB)
    a = ap.parse_args(argv)
    IV, EL, ID, cov = [], [], [], []
    for m in ("dory", "ouro"):
        try:
            from q3_stats import load
        except Exception as e:  # noqa: BLE001
            print(f"[r6] q3_stats unavailable: {e!r}", flush=True)
            break
        for which in ("blind", "dev"):
            rows = load(m, which)
            cov.append(dict(analysis="R6", model=m, split=which, q3_units=len(rows)))
            if not rows:
                continue
            for vo in (True, False):
                iv, el, i_, _ = analyze(m, which, rows, a.boot, vo)
                IV += iv
                EL += el
                ID += i_
    cov.append(dict(analysis="R6", model="tml", q3_units=0, note="unavailable: no validated TML intervention path"))
    note = "unavailable: no Q3 grid rows yet (outputs/phase_q/q3/{m}_{set}.jsonl)"
    RB.wcsv(f"{RB.RRB}/r6_intervals.csv", IV, note)
    RB.wcsv(f"{RB.RRB}/r6_early_late.csv", EL, note)
    RB.wcsv(f"{RB.RRB}/r6_identity.csv", ID, note)
    RB.wcsv(f"{RB.RRB}/r6_coverage.csv", cov)
    print(f"[r6] units {[c.get('q3_units') for c in cov]}", flush=True)
    return dict(IV=IV, EL=EL, ID=ID, cov=cov)


if __name__ == "__main__":
    main()
