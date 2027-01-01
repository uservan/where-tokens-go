"""Phase R7-R8 (lane RA, CPU): who still benefits?

R7  Stratify every cohort (src/r_cohorts.py) by family, solver-required steps (synthetic length; O1 anchor n_steps),
    absolute step index (O1 anchor step_index), natural domain / dataset, independent development difficulty
    (gen_i7mc: depth-1 seed-9103 correctness; gen_h2: dev-frozen family x length cell difficulty) and pre / post mention
    (pre cohorts: see r1/levels.csv acc vs acc_mention_recall / acc_mention_next). Per stratum level: accuracy by depth,
    first / last interval Daccuracy, late rescues (W at penultimate -> C at final), late regressions, never correct,
    always correct, first stable correct depth, oracle any-depth accuracy (descriptive only). Costs by fixed depth:
    success per 1k generated tokens, per 1k pass-tokens, logged seconds, I7 matched-batch decode GPU-seconds estimate;
    each reported separately.
R8  Within each model, standardize early / late correction and regression to overlapping gold-free starting-state
    cells (results/phase_r/manifest/r8_bins.json, dev-frozen) x difficulty; report overlap, excluded support and raw vs
    standardized estimates; no extrapolation to empty cells. Descriptive composition adjustment, not causal.
  PYTHONPATH=src .venv/bin/python src/r78_stats.py [--boot 10000] [--cohorts gen_h2]
"""
import argparse
import collections
import csv
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r_cohorts as RC  # noqa: E402
from r12_stats import MAIN_SPLIT, MIN_UNITS, SPLITS, boot_for, split_units, status_of, y_of  # noqa: E402
from r_common import B, MAN_R, RES, brow, first_stable, intervals, passes, rates, unit_transitions, wcsv  # noqa: E402

TRANS = ("CC", "CW", "WC", "WW")


def seq_by_rep(C, u, rule="strict"):
    """replicate -> correctness indicators in depth order (replicates present at every depth)."""
    reps = set.intersection(*[set(C.data[P][u]) for P in C.depths])
    return {k: [y_of(C, C.data[P][u][k], rule) for P in C.depths] for k in sorted(reps, key=str)}


def outcome_arrays(C, U):
    """per-unit (replicates averaged) R7 outcome indicators."""
    A = collections.defaultdict(dict)
    D = list(C.depths)
    for u in U:
        acc = collections.defaultdict(list)
        for k, ys in seq_by_rep(C, u).items():
            acc["late_rescue"].append(float(ys[-2] < 1 and ys[-1] >= 1))
            acc["late_regression"].append(float(ys[-2] >= 1 and ys[-1] < 1))
            acc["never_correct"].append(float(all(y < 1 for y in ys)))
            acc["always_correct"].append(float(all(y >= 1 for y in ys)))
            acc["oracle_any_depth"].append(float(any(y >= 1 for y in ys)))
            acc["rescued_only_at_final"].append(float(all(y < 1 for y in ys[:-1]) and ys[-1] >= 1))
            fs = first_stable(ys)
            for i, P in enumerate(D):
                acc[f"acc_d{P}"].append(ys[i])
                acc[f"first_stable_d{P}"].append(float(fs == i))
            acc["first_stable_never"].append(float(fs is None))
            a1, b1 = 0, 1
            acc["dacc_first"].append(ys[b1] - ys[a1])
            acc["dacc_last"].append(ys[-1] - ys[-2])
        for k, v in acc.items():
            A[k][u] = float(np.mean(v))
    return A


def strata_of(C, u, bins):
    m = C.units[u]
    out = {}
    if m.get("synthetic"):
        out["family"] = m.get("family")
        out["length"] = m.get("length")
        cd = (bins.get(f"{C.name}|{C.model}|{C.kind}", {}).get("cell_difficulty") or {}).get("label", {})
        if cd:
            out["dev_difficulty"] = cd.get(m.get("stratum"))
    else:
        out["dataset"] = m.get("dataset")
        out["domain"] = m.get("domain")
        if m.get("dev_difficulty"):
            out["dev_difficulty"] = m["dev_difficulty"]
    if m.get("n_steps") is not None:
        ns = m["n_steps"]
        out["n_steps"] = "<=4" if ns <= 4 else "5-8" if ns <= 8 else "9-12" if ns <= 12 else ">12"
    if m.get("step_index") is not None:
        si = m["step_index"]
        out["step_index"] = "1" if si <= 1 else "2-4" if si <= 4 else "5-8" if si <= 8 else ">8"
    return {k: v for k, v in out.items() if v is not None}


def r7(C, split, b, bins, out):
    U = split_units(C, split)
    st = status_of(C, split, len(U))
    if len(U) < MIN_UNITS or len(C.depths) < 2:
        return
    lab0 = dict(C.label(), split=split, depths="/".join(map(str, C.depths)))
    # whole cohort
    Bt = boot_for(C, U, b)
    P_, D_, N_ = Bt.means(outcome_arrays(C, U))
    for k in P_:
        out["r7_outcomes"].append(brow(dict(lab0, stratifier="all", level="all", measure=k), P_[k], D_[k], N_[k], status=st))
    # strata
    S = collections.defaultdict(lambda: collections.defaultdict(list))
    for u in U:
        for s, v in strata_of(C, u, bins).items():
            S[s][str(v)].append(u)
    for s, levels in S.items():
        if len(levels) < 2:
            continue
        for v, Us in sorted(levels.items()):
            if len(Us) < MIN_UNITS:
                out["r7_outcomes"].append(dict(lab0, stratifier=s, level=v, measure="n_units", n=len(Us), estimate=None,
                                               missing=True, status="unavailable (too few units)"))
                continue
            Bs = boot_for(C, Us, b)
            P_, D_, N_ = Bs.means(outcome_arrays(C, Us))
            for k in P_:
                out["r7_outcomes"].append(brow(dict(lab0, stratifier=s, level=v, measure=k), P_[k], D_[k], N_[k], status=st))
    # costs by fixed depth (free generation)
    if C.rep_kind == "seed":
        thr = decode_throughput()
        for P in C.depths:
            A = collections.defaultdict(dict)
            for u in U:
                reps = C.data[P][u].values()
                A["acc"][u] = float(np.mean([r["y"] for r in reps]))
                A["n_gen"][u] = float(np.mean([r["n_gen"] for r in reps]))
                A["pass_tokens"][u] = P * A["n_gen"][u]
                ts = [r["t_sec"] for r in reps if r.get("t_sec") is not None]
                if ts:
                    A["t_sec_logged"][u] = float(np.mean(ts))
                A["capped"][u] = float(np.mean([r["cat"] == "capped" for r in reps]))
            P_, D_, N_ = Bt.means(A)
            lab = dict(lab0, depth=P)
            for k in P_:
                out["r7_costs"].append(brow(dict(lab, measure=k), P_[k], D_[k], N_[k], status=st))
            out["r7_costs"].append(brow(dict(lab, measure="success_per_1k_generated_tokens"), 1000 * P_["acc"] / P_["n_gen"],
                                        1000 * D_["acc"] / D_["n_gen"], N_["acc"], status=st))
            out["r7_costs"].append(brow(dict(lab, measure="success_per_1k_pass_tokens"), 1000 * P_["acc"] / P_["pass_tokens"],
                                        1000 * D_["acc"] / D_["pass_tokens"], N_["acc"], status=st))
            out["r7_costs"].append(brow(dict(lab, measure="success_per_pass"), P_["acc"] / P, D_["acc"] / P, N_["acc"], status=st,
                                        note="accuracy / loop passes"))
            tp = thr.get((C.model, P))
            if tp:
                out["r7_costs"].append(brow(dict(lab, measure="gpu_sec_est_per_problem_decode_b32"), P_["n_gen"] / tp, D_["n_gen"] / tp,
                                            N_["acc"], status=st, note=f"I7 matched-batch decode {tp:.0f} tok/s per request stream x32"))
                out["r7_costs"].append(brow(dict(lab, measure="success_per_gpu_sec_est"), P_["acc"] * tp / P_["n_gen"],
                                            D_["acc"] * tp / D_["n_gen"], N_["acc"], status=st))


_THR = None


def decode_throughput():
    """I7 matched-batch bench: aggregate decode tok/s at 32 concurrent requests (mean over reps) per (model, depth)."""
    global _THR
    if _THR is None:
        _THR = {}
        p = "results/phase_i/i7/latency.csv"
        if os.path.exists(p):
            acc = collections.defaultdict(list)
            for r in csv.DictReader(open(p)):
                if r.get("kind") == "decode":
                    acc[(r["model"], int(r["P"]))].append(float(r["tok_per_sec"]))
            _THR = {k: float(np.mean(v)) for k, v in acc.items()}
    return _THR


# ------------------------------------------------------------------ R8
def cut_label(x, cut):
    return 0 if x <= cut[0] else 1 if x <= cut[1] else 2


def start_cell(C, u, a, bins):
    """gold-free starting-state cell at depth a (None if a needed bin is not frozen)."""
    B_ = bins.get(f"{C.name}|{C.model}|{C.kind}", {})
    reps = C.data[a][u]
    parts = []
    if C.rep_kind == "world":
        if "abs_m" not in B_:
            return None
        parts.append("m" + str(cut_label(float(np.mean([abs(r["m"]) for r in reps.values()])), B_["abs_m"]["cut"])))
        hs = [r["H"] for r in reps.values() if r.get("H") is not None]
        if "H" in B_ and hs:
            parts.append("H" + str(cut_label(float(np.mean(hs)), B_["H"]["cut"])))
    else:
        if "log_len" not in B_:
            return None
        parts.append("L" + str(cut_label(float(np.mean([math.log(max(1, r["n_gen"])) for r in reps.values()])), B_["log_len"]["cut"])))
        if len(reps) > 1:
            preds = [r.get("pred") for r in reps.values()]
            parts.append("agree" if len(set(preds)) == 1 and preds[0] is not None else "disagree")
    m = C.units[u]
    if m.get("synthetic"):
        parts.append(f"len{m.get('length')}")
    elif m.get("dev_difficulty"):
        parts.append(m["dev_difficulty"])
    return "|".join(parts)


def r8(C, split, b, bins, out):
    U = split_units(C, split)
    st = status_of(C, split, len(U))
    ivs = intervals(C.depths)
    if len(U) < MIN_UNITS or len(ivs) < 2:
        return
    lab0 = dict(C.label(), split=split)
    early, late = ivs[0], ivs[-1]
    cells = {}
    for iv in (early, late):
        for u in U:
            cells[(iv, u)] = start_cell(C, u, iv[0], bins)
    if any(v is None for v in cells.values()):
        out["r8"].append(dict(lab0, measure="status", estimate=None, missing=True,
                              status="unavailable (dev-frozen bins not yet available for this cohort x model)"))
        return
    allcells = sorted(set(cells.values()))
    Bt = boot_for(C, U, b)
    arrays = {}
    for iv in (early, late):
        a, bb = iv
        for u in U:
            t_acc = collections.defaultdict(list)
            for k in sorted(set(C.data[a][u]) & set(C.data[bb][u]), key=str):
                t = unit_transitions(y_of(C, C.data[a][u][k], "strict"), y_of(C, C.data[bb][u][k], "strict"))
                for x, v in t.items():
                    t_acc[x].append(v)
            c = cells[(iv, u)]
            for s in allcells:
                for x in TRANS:
                    arrays.setdefault(f"{iv}|{s}|{x}", {})[u] = float(np.mean(t_acc[x])) if c == s else 0.0
            for x in TRANS:
                arrays.setdefault(f"{iv}|all|{x}", {})[u] = float(np.mean(t_acc[x]))
    P_, D_, N_ = Bt.means(arrays)
    res = {}
    for which, num, den_keys in (("c", "WC", ("WC", "WW")), ("r", "CW", ("CC", "CW"))):
        mass = {(iv, s): sum(P_[f"{iv}|{s}|{x}"] for x in den_keys) for iv in (early, late) for s in allcells}
        overlap = [s for s in allcells if mass[(early, s)] > 0 and mass[(late, s)] > 0]
        tot = sum(mass[(iv, s)] for iv in (early, late) for s in allcells)
        ov = sum(mass[(iv, s)] for iv in (early, late) for s in overlap)
        w = {s: (mass[(early, s)] + mass[(late, s)]) / ov for s in overlap} if ov > 0 else {}
        for iv in (early, late):
            denp = sum(P_[f"{iv}|all|{x}"] for x in den_keys)
            dend = sum(D_[f"{iv}|all|{x}"] for x in den_keys)
            with np.errstate(divide="ignore", invalid="ignore"):
                raw_p = P_[f"{iv}|all|{num}"] / denp if denp > 0 else float("nan")
                raw_d = np.where(dend > 0, D_[f"{iv}|all|{num}"] / np.where(dend > 0, dend, 1), np.nan)
                std_p = sum(w[s] * P_[f"{iv}|{s}|{num}"] / mass[(iv, s)] for s in overlap) if overlap else float("nan")
                std_d = np.zeros(Bt.J.b)
                for s in overlap:
                    dd = sum(D_[f"{iv}|{s}|{x}"] for x in den_keys)
                    std_d = std_d + w[s] * np.where(dd > 0, D_[f"{iv}|{s}|{num}"] / np.where(dd > 0, dd, 1), np.nan)
                if not overlap:
                    std_d = np.full(Bt.J.b, np.nan)
            res[(which, iv)] = (raw_p, raw_d, std_p, std_d)
            excl = sum(mass[(iv, s)] for s in allcells if s not in overlap)
            ivm = sum(mass[(iv, s)] for s in allcells)
            lab = dict(lab0, rate=which, interval=f"{iv[0]}->{iv[1]}", role="early" if iv == early else "late",
                       cells_total=len(allcells), cells_overlap=len(overlap))
            out["r8"].append(brow(dict(lab, measure=f"{which}_raw"), raw_p, raw_d, N_[f"{iv}|all|CC"], status=st))
            out["r8"].append(brow(dict(lab, measure=f"{which}_standardized"), std_p, std_d, N_[f"{iv}|all|CC"], status=st))
            out["r8"].append(dict(lab, measure="excluded_support_share", n=N_[f"{iv}|all|CC"],
                                  estimate=round(excl / ivm, 6) if ivm > 0 else None, status=st))
        out["r8"].append(dict(lab0, rate=which, measure="overlap_share_pooled", estimate=round(ov / tot, 6) if tot > 0 else None,
                              cells_total=len(allcells), cells_overlap=len(overlap), status=st))
        for kind, i in (("raw", 0), ("standardized", 2)):
            pe, de = res[(which, early)][i], res[(which, early)][i + 1]
            pl, dl = res[(which, late)][i], res[(which, late)][i + 1]
            out["r8"].append(brow(dict(lab0, rate=which, interval=f"{late[0]}->{late[1]} minus {early[0]}->{early[1]}",
                                       measure=f"delta_{which}_{kind}"), pl - pe, dl - de, len(U), status=st))
            if split == MAIN_SPLIT.get(C.name, "all") and C.name != "pre_o2":
                r_ = brow(dict(), pl - pe, dl - de, len(U))
                out["primary"].append(dict(test="R8", model=C.model, contrast=f"{C.name}/{C.kind}/{split}: late {late[0]}->{late[1]} minus "
                                           f"first {early[0]}->{early[1]}", measure=f"delta_{which}_{kind}", n=len(U),
                                           estimate=r_["estimate"], lo=r_["lo"], hi=r_["hi"], p=r_["p"], status=st, runtime=""))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=B)
    ap.add_argument("--cohorts", default="")
    a = ap.parse_args(argv)
    which = [x for x in a.cohorts.split(",") if x] or None
    bp = f"{MAN_R}/r8_bins.json"
    bins = json.load(open(bp)) if os.path.exists(bp) else {}
    out = collections.defaultdict(list)
    for spec in RC.all_cohorts(which):
        C = RC.load(*spec)
        for split in SPLITS[C.name]:
            r7(C, split, a.boot, bins, out)
            r8(C, split, a.boot, bins, out)
        print(f"[r78] {spec}", flush=True)
    os.makedirs(f"{RES}/r7", exist_ok=True)
    os.makedirs(f"{RES}/r8", exist_ok=True)
    sfx = "" if which is None else "_" + "_".join(which)
    wcsv(f"{RES}/r7/outcomes{sfx}.csv", out["r7_outcomes"])
    wcsv(f"{RES}/r7/costs_by_depth{sfx}.csv", out["r7_costs"])
    wcsv(f"{RES}/r8/standardized{sfx}.csv", out["r8"])
    if which is None:
        wcsv(f"{RES}/r8/primary_r8.csv", out["primary"])
    print(f"[r78] outcomes={len(out['r7_outcomes'])} costs={len(out['r7_costs'])} r8={len(out['r8'])}")
    _ = (passes, rates)


if __name__ == "__main__":
    main()
