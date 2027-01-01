"""Phase R1-R2 (lane RA, CPU): less opportunity, weaker correction or more damage?

For every cohort (src/r_cohorts.py), model, kind (synthetic / natural never pooled) and split, on common IDs over all
native depths of that cohort:
  R1  per-depth levels and every adjacent native pair a->b: accuracy, Daccuracy, margin, correct / foil log-probs,
      query entropy, bucketed top-256 JS and top-1 change (pre-mention Q1 rows), truncation (capped), parse failure,
      reasoning length and realized cost (passes x generated tokens; logged seconds) for free generation.
      First extra pass vs last interval per added pass on the same questions, bootstrapped directly.
  R2  CC / CW / WC / WW, gross churn, e, c = P(WC)/P(W), r = P(CW)/P(C), g = e*c - (1-e)*r (== Daccuracy, checked),
      WW: share whose wrong-candidate confidence increased (margin fell). Tie conventions strict / exclude / q1 / half
      (pre-mention only). Early vs late symmetric midpoint decomposition with exact reconstruction -> decomposition.csv.
      Free generation: correct / wrong / parse-fail / capped shares; same-depth independent-seed churn and all
      cross-seed pairings as sampling baselines (a sampled flip is never a deterministic correction).
Bootstrap: src/i_boot.Joint via r_common.RBoot (10,000 draws, seed 417, clusters within stratum, strata equal weight,
worlds / seeds averaged within problem, every contrast paired over the same draws). BH across model x endpoint of the
lane's primary rows (results/phase_r/primary_parts/ra.csv).
  PYTHONPATH=src .venv/bin/python src/r12_stats.py [--boot 10000] [--cohorts gen_h2,pre_q1]
"""
import argparse
import collections
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r_cohorts as RC  # noqa: E402
from r_common import (B, RES, RBoot, brow, classify, intervals, irregular, is_tie, midpoint, pair_ok, passes,  # noqa: E402
                      rates, unit_transitions, wcsv)

# splits analysed per cohort (main first); pilot rows are diagnostic only
SPLITS = {"gen_h2": ("blind", "dev"), "gen_i7syn": ("all",), "gen_i7mc": ("all",), "gen_ouro_nat": ("all",),
          "gen_ouro_syn": ("all",), "gen_ouro_syn2": ("all",), "gen_ouro_nat2": ("all",), "pre_q1": ("blind", "dev"), "pre_o2": ("blind", "dev", "pilot")}
MAIN_SPLIT = {"gen_h2": "blind", "pre_q1": "blind", "pre_o2": "blind"}
MIN_UNITS = 10


def split_units(C, split):
    return C.common(split=None if split == "all" else split)


def status_of(C, split, n):
    if n < MIN_UNITS:
        return "unavailable"
    if split == "pilot":
        return "diagnostic"
    if C.name == "pre_o2":
        return "interim"  # O2 is lane C's cohort; Q1 (richer, gated) is the Phase R primary source
    return "available"


def y_of(C, rec, rule):
    if C.rep_kind == "world":
        return classify(rec["m"], rule)
    return float(rec["y"])


def reps_pairs(C, u, a, b, cross=False):
    ra, rb = C.data[a][u], C.data[b][u]
    if cross:
        return [(ra[i], rb[j]) for i in sorted(ra, key=str) for j in sorted(rb, key=str)]
    return [(ra[i], rb[i]) for i in sorted(ra, key=str) if i in rb]


def js_top(x, y):
    from q_stats import js_bucketed
    if not x or not y:
        return None
    return js_bucketed(x, y)[0]


def pair_arrays(C, U, a, b, rule="strict", cross=False):
    """per-unit (replicates averaged) arrays for interval a->b. Units whose every pairing is excluded are dropped."""
    A = collections.defaultdict(dict)
    for u in U:
        acc = collections.defaultdict(list)
        for ra, rb in reps_pairs(C, u, a, b, cross):
            if C.rep_kind == "world" and not pair_ok(ra["m"], rb["m"], rule):
                continue
            ya, yb = y_of(C, ra, rule), y_of(C, rb, rule)
            t = unit_transitions(ya, yb)
            for k, v in t.items():
                acc[k].append(v)
            acc["ya"].append(ya)
            acc["yb"].append(yb)
            if C.rep_kind == "world":
                acc["tie_a"].append(float(is_tie(ra["m"])))
                acc["tie_b"].append(float(is_tie(rb["m"])))
                for f in ("m", "lc", "lf"):
                    acc[f"{f}_a"].append(ra[f])
                    acc[f"{f}_b"].append(rb[f])
                    acc[f"d{f}"].append(rb[f] - ra[f])
                acc["ww_conf_up"].append(t["WW"] * float(rb["m"] < ra["m"]))
                acc["wc_margin_gain"].append(t["WC"] * (rb["m"] - ra["m"]))
                acc["cc_margin_gain"].append(t["CC"] * (rb["m"] - ra["m"]))
                if ra.get("H") is not None and rb.get("H") is not None:
                    acc["H_a"].append(ra["H"])
                    acc["H_b"].append(rb["H"])
                    acc["dH"].append(rb["H"] - ra["H"])
                if ra.get("top") and rb.get("top"):
                    acc["js"].append(js_top(ra["top"], rb["top"]))
                    acc["top1_change"].append(float(ra["top1"] != rb["top1"]))
            else:
                for f, fn in (("cap", lambda r: float(r["cat"] == "capped")), ("parse_fail", lambda r: float(r["cat"] == "parse_fail")),
                              ("wrong", lambda r: float(r["cat"] == "wrong")), ("n_gen", lambda r: float(r["n_gen"])),
                              ("log_len", lambda r: math.log(max(1, r["n_gen"]))),
                              ("t_sec", lambda r: float(r["t_sec"]) if r.get("t_sec") is not None else None)):
                    va, vb = fn(ra), fn(rb)
                    if va is not None and vb is not None:
                        acc[f"{f}_a"].append(va)
                        acc[f"{f}_b"].append(vb)
                        acc[f"d{f}"].append(vb - va)
                acc["cost_a"].append(a * float(ra["n_gen"]))
                acc["cost_b"].append(b * float(rb["n_gen"]))
                acc["dcost"].append(b * float(rb["n_gen"]) - a * float(ra["n_gen"]))
                acc["flip_pred"].append(float(ra.get("pred") != rb.get("pred")))
        if not acc:
            continue
        for k, v in acc.items():
            v = [x for x in v if x is not None]
            if v:
                A[k][u] = float(np.mean(v))
    return A


def level_arrays(C, U, P, rule="strict"):
    A = collections.defaultdict(dict)
    for u in U:
        acc = collections.defaultdict(list)
        for rep, r in C.data[P][u].items():
            acc["acc"].append(y_of(C, r, rule))
            if C.rep_kind == "world":
                acc["tie"].append(float(is_tie(r["m"])))
                for f in ("m", "lc", "lf", "H", "mention_recall", "mention_next"):
                    if r.get(f) is not None:
                        acc[f].append(r[f])
                if r.get("mention_recall") is not None:
                    acc["acc_mention_recall"].append(classify(r["mention_recall"], rule))
                if r.get("mention_next") is not None:
                    acc["acc_mention_next"].append(classify(r["mention_next"], rule))
            else:
                for cat in ("correct", "wrong", "parse_fail", "capped"):
                    acc[f"share_{cat}"].append(float(r["cat"] == cat))
                acc["n_gen"].append(float(r["n_gen"]))
                acc["log_len"].append(math.log(max(1, r["n_gen"])))
                acc["pass_tokens"].append(P * float(r["n_gen"]))
                if r.get("t_sec") is not None:
                    acc["t_sec"].append(float(r["t_sec"]))
        for k, v in acc.items():
            A[k][u] = float(np.mean(v))
    return A


def seed_baseline_arrays(C, U, P):
    """same-depth independent-seed pairs (all ordered seed pairs s != t): churn and pseudo-transition table."""
    A = collections.defaultdict(dict)
    for u in U:
        reps = C.data[P][u]
        ks = sorted(reps)
        if len(ks) < 2:
            continue
        acc = collections.defaultdict(list)
        for s in ks:
            for t in ks:
                if s == t:
                    continue
                tt = unit_transitions(float(reps[s]["y"]), float(reps[t]["y"]))
                for k, v in tt.items():
                    acc[k].append(v)
                acc["pred_disagree"].append(float(reps[s].get("pred") != reps[t].get("pred")))
        for k, v in acc.items():
            A[k][u] = float(np.mean(v))
    return A


def boot_for(C, U, b):
    meta = C.units
    return RBoot(U, lambda u: meta[u]["stratum"], lambda u: meta[u]["cluster"], b=b)


TRANS_KEYS = ("CC", "CW", "WC", "WW")


def analyse(C, split, b, out):
    U = split_units(C, split)
    st = status_of(C, split, len(U))
    lab0 = dict(C.label(), split=split, depths="/".join(map(str, C.depths)), rep_kind=C.rep_kind)
    out["coverage"].append(dict(lab0, units_total=len([u for u in C.units if split == "all" or C.units[u].get("split") == split]),
                                units_common=len(U), status=st))
    if len(U) < MIN_UNITS or len(C.depths) < 2:
        return
    Bt = boot_for(C, U, b)
    runtime = ";".join(sorted({r.get("runtime") or "" for P in C.depths for u in U[:50] for r in C.data[P][u].values()} - {""}))
    rules = ("strict", "exclude", "q1", "half") if C.rep_kind == "world" else ("strict",)
    # ---- levels
    for P in C.depths:
        P_, D_, N_ = Bt.means(level_arrays(C, U, P))
        for k in P_:
            out["levels"].append(brow(dict(lab0, depth=P, measure=k), P_[k], D_[k], N_[k], status=st))
    # ---- adjacent pairs
    ivs = intervals(C.depths)
    draws = {}
    for rule in rules:
        for (a, bb) in ivs:
            A = pair_arrays(C, U, a, bb, rule)
            P_, D_, N_ = Bt.means(A)
            n = N_.get("CC", 0)
            lab = dict(lab0, interval=f"{a}->{bb}", passes=passes(a, bb), irregular=irregular(a, bb), rule=rule)
            Rp, Rd = rates({k: P_[k] for k in TRANS_KEYS}), rates({k: D_[k] for k in TRANS_KEYS})
            draws[(rule, a, bb)] = (Rp, Rd, P_, D_, n)
            for k in TRANS_KEYS:
                out["transitions"].append(brow(dict(lab, measure=f"P({k})"), P_[k], D_[k], n, status=st))
            for k in ("acc_a", "acc_b", "dacc", "churn", "e", "c", "r", "g"):
                out["transitions"].append(brow(dict(lab, measure=k), Rp[k], Rd[k], n, status=st))
            out["transitions"].append(dict(lab, measure="g_identity_err", n=n, estimate=float(Rp["g_err"]),
                                           passes_check=bool(Rp["g_err"] < 1e-9), status=st))
            out["transitions"].append(brow(dict(lab, measure="dacc_per_pass"), Rp["dacc"] / passes(a, bb),
                                           Rd["dacc"] / passes(a, bb), n, status=st, label_note="per added pass"))
            if C.rep_kind == "world":
                ww = P_["WW"]
                for k, nm in (("ww_conf_up", "WW_wrong_confidence_up"), ("wc_margin_gain", "WC_mean_margin_gain"),
                              ("cc_margin_gain", "CC_mean_margin_gain")):
                    den = {"ww_conf_up": "WW", "wc_margin_gain": "WC", "cc_margin_gain": "CC"}[k]
                    pt = P_[k] / P_[den] if P_[den] > 0 else float("nan")
                    with np.errstate(divide="ignore", invalid="ignore"):
                        ds = np.where(D_[den] > 0, D_[k] / np.where(D_[den] > 0, D_[den], 1), np.nan)
                    out["transitions"].append(brow(dict(lab, measure=nm), pt, ds, n, status=st))
                _ = ww
            if rule == "strict":
                for k in sorted(set(P_) - set(TRANS_KEYS) - {"ya", "yb"} - {"ww_conf_up", "wc_margin_gain", "cc_margin_gain"}):
                    out["adjacent"].append(brow(dict(lab, measure=k), P_[k], D_[k], N_[k], status=st))
                if C.rep_kind == "seed" and len(C.info.get("seeds", ())) > 1:
                    Ac = pair_arrays(C, U, a, bb, rule, cross=True)
                    Pc, Dc, Nc = Bt.means({k: Ac[k] for k in TRANS_KEYS})
                    rc, rd = rates(Pc), rates(Dc)
                    Ba, Bb = Bt.means(seed_baseline_arrays(C, U, a)), Bt.means(seed_baseline_arrays(C, U, bb))
                    base_p = (rates({k: Ba[0][k] for k in TRANS_KEYS})["churn"] + rates({k: Bb[0][k] for k in TRANS_KEYS})["churn"]) / 2
                    base_d = (rates({k: Ba[1][k] for k in TRANS_KEYS})["churn"] + rates({k: Bb[1][k] for k in TRANS_KEYS})["churn"]) / 2
                    out["sampling"].append(brow(dict(lab, measure="churn_same_seed_pairing"), Rp["churn"], Rd["churn"], n, status=st))
                    out["sampling"].append(brow(dict(lab, measure="churn_all_cross_seed_pairings"), rc["churn"], rd["churn"], n, status=st))
                    out["sampling"].append(brow(dict(lab, measure="same_depth_seed_churn_baseline_mean_ab"), base_p, base_d, n, status=st))
                    out["sampling"].append(brow(dict(lab, measure="excess_churn_same_seed_minus_baseline"), Rp["churn"] - base_p,
                                                Rd["churn"] - base_d, n, status=st))
                    out["sampling"].append(brow(dict(lab, measure="c_all_cross_seed_pairings"), rc["c"], rd["c"], n, status=st))
                    out["sampling"].append(brow(dict(lab, measure="r_all_cross_seed_pairings"), rc["r"], rd["r"], n, status=st))
    # same-depth baselines
    if C.rep_kind == "seed" and len(C.info.get("seeds", ())) > 1:
        for P in C.depths:
            Pb, Db, Nb = Bt.means(seed_baseline_arrays(C, U, P))
            rp, rd = rates({k: Pb[k] for k in TRANS_KEYS}), rates({k: Db[k] for k in TRANS_KEYS})
            lab = dict(lab0, depth=P, interval=f"{P}(seed)->{P}(seed')")
            for k in ("churn", "c", "r"):
                out["sampling"].append(brow(dict(lab, measure=f"same_depth_{k}"), rp[k], rd[k], Nb.get("CC", 0), status=st))
            out["sampling"].append(brow(dict(lab, measure="same_depth_answer_disagreement"), Pb["pred_disagree"], Db["pred_disagree"],
                                        Nb["pred_disagree"], status=st))
    # ---- first extra pass vs last interval (per added pass), decomposition
    pairs = [("first_vs_last", ivs[0], ivs[-1])] if len(ivs) >= 2 else []
    if C.model == "ouro" and len(ivs) >= 3:
        pairs.append(("sens_2to3_vs_3to4", ivs[1], ivs[2]))
    for i in range(len(ivs) - 1):
        if (ivs[i], ivs[i + 1]) != (ivs[0], ivs[-1]):
            pairs.append((f"consecutive_{ivs[i][0]}-{ivs[i][1]}_vs_{ivs[i + 1][0]}-{ivs[i + 1][1]}", ivs[i], ivs[i + 1]))
    for rule in rules:
        for name, (a1, b1), (a2, b2) in pairs:
            R1p, R1d, P1, D1, n1 = draws[(rule, a1, b1)]
            R2p, R2d, P2, D2, n2 = draws[(rule, a2, b2)]
            k1, k2 = passes(a1, b1), passes(a2, b2)
            lab = dict(lab0, rule=rule, contrast=name, early=f"{a1}->{b1}", late=f"{a2}->{b2}", passes_early=k1, passes_late=k2,
                       irregular=bool(k1 != 1 or k2 != 1), runtime=runtime)
            dp = midpoint(R1p["e"], R1p["c"], R1p["r"], R2p["e"], R2p["c"], R2p["r"])
            dd = midpoint(R1d["e"], R1d["c"], R1d["r"], R2d["e"], R2d["c"], R2d["r"])
            for k in ("e", "c", "r", "g"):
                out["decomp"].append(brow(dict(lab, measure=f"{k}_early"), R1p[k], R1d[k], n1, status=st))
                out["decomp"].append(brow(dict(lab, measure=f"{k}_late"), R2p[k], R2d[k], n2, status=st))
                out["decomp"].append(brow(dict(lab, measure=f"delta_{k}"), R2p[k] - R1p[k], R2d[k] - R1d[k], n2, status=st))
            for k in ("term_error_mix", "term_correction", "term_regression"):
                out["decomp"].append(brow(dict(lab, measure=k), dp[k], dd[k], n2, status=st))
            out["decomp"].append(dict(lab, measure="recon_err", n=n2, estimate=float(dp["recon_err"]) if np.isfinite(dp["recon_err"]) else None,
                                      passes_check=bool(np.isfinite(dp["recon_err"]) and dp["recon_err"] < 1e-12)
                                      if np.isfinite(dp["dg"]) else None, status=st))
            # raw g only for irregular intervals; per-pass slopes presented separately
            s1p, s2p = R1p["dacc"] / k1, R2p["dacc"] / k2
            s1d, s2d = R1d["dacc"] / k1, R2d["dacc"] / k2
            out["decomp"].append(brow(dict(lab, measure="dacc_per_pass_early"), s1p, s1d, n1, status=st))
            out["decomp"].append(brow(dict(lab, measure="dacc_per_pass_late"), s2p, s2d, n2, status=st))
            out["decomp"].append(brow(dict(lab, measure="late_minus_early_dacc_per_pass"), s2p - s1p, s2d - s1d, n2, status=st))
            if C.rep_kind == "world":
                g1, g2 = P1.get("dm"), P2.get("dm")
                if g1 is not None and g2 is not None:
                    out["decomp"].append(brow(dict(lab, measure="late_minus_early_margin_gain_per_pass"), g2 / k2 - g1 / k1,
                                              D2["dm"] / k2 - D1["dm"] / k1, n2, status=st))
            if rule == "strict" and name in ("first_vs_last",):
                for meas, pt, ds in (("late_minus_early_dacc_per_pass", s2p - s1p, s2d - s1d), ("delta_c", R2p["c"] - R1p["c"], R2d["c"] - R1d["c"]),
                                     ("delta_r", R2p["r"] - R1p["r"], R2d["r"] - R1d["r"]), ("delta_e", R2p["e"] - R1p["e"], R2d["e"] - R1d["e"]),
                                     ("term_error_mix", dp["term_error_mix"], dd["term_error_mix"]),
                                     ("term_correction", dp["term_correction"], dd["term_correction"]),
                                     ("term_regression", dp["term_regression"], dd["term_regression"])):
                    r_ = brow(dict(test="R2", model=C.model, contrast=f"{C.name}/{C.kind}/{split}: late {a2}->{b2} vs first {a1}->{b1}",
                                   measure=meas), pt, ds, n2)
                    out["primary"].append(dict(test=r_["test"], model=r_["model"], contrast=r_["contrast"], measure=meas, n=r_["n"],
                                               estimate=r_["estimate"], lo=r_["lo"], hi=r_["hi"], p=r_["p"],
                                               status=st if split == MAIN_SPLIT.get(C.name, "all") else "diagnostic", runtime=runtime))


def plot(levels):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    os.makedirs(f"{RES}/r1", exist_ok=True)
    for m in ("tml", "dory", "ouro"):
        rows = [r for r in levels if r["model"] == m and r["measure"] in ("acc", "m") and r.get("estimate") is not None]
        keys = sorted({(r["cohort"], r["kind"], r["split"], r["measure"]) for r in rows})
        if not keys:
            continue
        fig, ax = plt.subplots(1, 2, figsize=(12, 4))
        for (co, kind, sp, meas) in keys:
            if sp in ("pilot",):
                continue
            rr = sorted([r for r in rows if (r["cohort"], r["kind"], r["split"], r["measure"]) == (co, kind, sp, meas)], key=lambda r: r["depth"])
            i = 0 if meas == "acc" else 1
            ax[i].errorbar([r["depth"] for r in rr], [r["estimate"] for r in rr],
                           yerr=[[r["estimate"] - (r["lo"] if r["lo"] is not None else r["estimate"]) for r in rr],
                                 [(r["hi"] if r["hi"] is not None else r["estimate"]) - r["estimate"] for r in rr]],
                           marker="o", capsize=3, label=f"{co}/{kind}/{sp}")
        ax[0].set_title(f"{m}: accuracy by native depth (common IDs)")
        ax[1].set_title(f"{m}: pre-mention margin (nats) by depth")
        for a in ax:
            a.set_xlabel("native depth (loops)")
            a.legend(fontsize=6)
        fig.tight_layout()
        fig.savefig(f"{RES}/r1/depth_curves_{m}.png", dpi=110)
        plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=B)
    ap.add_argument("--cohorts", default="")
    a = ap.parse_args(argv)
    which = [x for x in a.cohorts.split(",") if x] or None
    out = collections.defaultdict(list)
    for spec in RC.all_cohorts(which):
        C = RC.load(*spec)
        for split in SPLITS[C.name]:
            analyse(C, split, a.boot, out)
        print(f"[r12] {spec} units={len(C.units)} common={len(C.common())}", flush=True)
    prim = [r for r in out["primary"]]  # BH across model x endpoint is applied when r_report merges R2 + R8 rows
    os.makedirs(f"{RES}/r1", exist_ok=True)
    os.makedirs(f"{RES}/r2", exist_ok=True)
    os.makedirs(f"{RES}/primary_parts", exist_ok=True)
    suffix = "" if which is None else "_" + "_".join(which)
    wcsv(f"{RES}/r1/levels{suffix}.csv", out["levels"])
    wcsv(f"{RES}/r1/adjacent{suffix}.csv", out["adjacent"])
    wcsv(f"{RES}/r2/transitions{suffix}.csv", out["transitions"])
    wcsv(f"{RES}/r2/sampling_baselines{suffix}.csv", out["sampling"])
    wcsv(f"{RES}/r2/cohort_coverage{suffix}.csv", out["coverage"])
    if which is None:
        wcsv(f"{RES}/decomposition.csv", out["decomp"])
        wcsv(f"{RES}/r2/primary_r2.csv", prim)
        plot(out["levels"])
    else:
        wcsv(f"{RES}/r2/decomposition{suffix}.csv", out["decomp"])
    print(f"[r12] levels={len(out['levels'])} transitions={len(out['transitions'])} decomp={len(out['decomp'])} primary={len(prim)}")
    _ = json


if __name__ == "__main__":
    main()
