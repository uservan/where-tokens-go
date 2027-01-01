"""Phase R frozen manifest (lane RA). Written BEFORE new contrasts are inspected; never overwritten once committed
(re-running only appends cohort snapshots / fills dev bins that did not exist yet, never changes a frozen entry).

results/phase_r/manifest/
  definitions.json   endpoint conventions, cohorts, splits, intervals, decomposition, R7 strata, R8 bin rules,
                     code hashes of the analysis modules at freeze time
  cohorts.json       per cohort x model x kind: unit counts and sha16 of the sorted common-ID list per split
  r8_bins.json       dev-frozen gold-free bin cutpoints (filled once per cohort x model when dev units exist)
  PYTHONPATH=src .venv/bin/python src/r_manifest.py [--bins-only]
"""
import argparse
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r_cohorts as RC  # noqa: E402
from r_common import CONSTANTS, MAN_R, sha16  # noqa: E402

CODE = ("src/r_common.py", "src/r_cohorts.py", "src/r12_stats.py", "src/r78_stats.py")

DEFINITIONS = dict(
    plan="docs/phase-r-diminishing-returns.md", baseline_commit="c6b2194", o1_ledger_sha=RC.O1_SHA,
    constants=CONSTANTS,
    endpoint=dict(
        primary="O1 correct-candidate-wins on the identical pre-mention prefix: m = log p(value+term) - log p(foil+term) "
                "(full forced sequences, fixed terminator); correct iff m > TIE_EPS (strict); ties |m| <= TIE_EPS reported",
        sensitivities=["exclude: drop unit-world pairs with a tie at either depth of the interval",
                       "q1: Q1 convention m > 0 (no tie band)", "half: O2 win-rate convention, ties count 1/2"],
        sources=["pre_q1 (Phase Q1 rows, gated native depths; primary when present)",
                 "pre_o2 (Phase O lane C O2 rows, identical prefixes; interim / pilot diagnostic)"],
        separate_from="free-generation final-answer correctness (gen_* cohorts)"),
    transitions="CC/CW/WC/WW over common IDs; worlds (pre) / seeds (gen) averaged within problem; same-seed pairing primary,"
                " all cross-seed pairings and same-depth independent-seed churn as sampling baselines",
    rates="e = P(W_a); c = P(WC)/P(W_a); r = P(CW)/P(C_a); g = e*c - (1-e)*r == P(WC) - P(CW) == acc_b - acc_a; "
          "undefined rates (zero denominators) are missing; rates are ratios of stratum-equal-weighted means",
    decomposition="Dg = De*(cbar+rbar) + ebar*Dc - (1-ebar)*Dr with arithmetic midpoints; early = first adjacent native "
                  "interval, late = last; Ouro sensitivity 2->3 vs 3->4; consecutive interval pairs secondary; irregular "
                  "intervals (Dory 2->4, TML 1->3 / 3->5 in gen_h2) decomposed on raw g only, per-added-pass slopes "
                  "(g / passes) reported separately and labelled",
    weighting="stratum = family x length (synthetic) or dataset (natural), equal weight; cluster = base / passage group",
    bootstrap="src/i_boot.Joint, 10,000 draws, seed 417, centered two-sided plus-one p; BH across model x endpoint "
              "within lane RA primary rows; no Holm-six for Phase R",
    splits=dict(gen_h2="blind main, dev separate (Phase H split)", pre_q1="blind main, dev separate",
                pre_o2="blind / dev interim, pilot diagnostic", gen_i7syn="all (historical)", gen_i7mc="all (historical)",
                gen_ouro_nat="all (historical)", gen_ouro_syn="all (historical)"),
    r7=dict(strata=["family", "length (solver-required steps, synthetic)", "n_steps / step_index (O1 anchor, pre cohorts)",
                    "domain / dataset (natural)", "dev_difficulty (gen_i7mc: depth-1 seed-9103 correctness, an independent "
                    "seed; gen_h2: dev-split depth-1 accuracy of the family x length cell, tertiles)",
                    "pre vs post mention (pre cohorts: pre / mention_recall / mention_next accuracy by depth)"],
            outcomes=["late rescue (W at penultimate -> C at final depth)", "late regression (C -> W)", "never correct",
                      "always correct", "first stable correct depth", "oracle any-depth accuracy (descriptive only)"],
            costs="accuracy per 1k generated tokens, per 1k pass-tokens (depth x tokens), logged seconds, I7 matched-batch "
                  "decode throughput (GPU-seconds estimate, TML / Dory); reported separately, never combined"),
    r8=dict(cells="gold-free starting-state cells at the interval start depth: pre = tertiles of |m| (x tertiles of query "
                  "entropy when Q1 rows exist); gen = seed agreement of the two answers (when 2 seeds) x tertiles of mean "
                  "log generated length; x difficulty stratum (synthetic length; gen_i7mc dev_difficulty)",
            cutpoints="tertiles over dev-split units pooled over depths, frozen in r8_bins.json the first time dev units "
                      "exist for the cohort x model, never recomputed",
            standardization="c and r of early and late intervals re-weighted to the pooled starting mass of cells "
                            "populated in both intervals; overlap share, excluded support and raw vs standardized "
                            "reported; no extrapolation to empty cells; descriptive composition adjustment, not causal"),
)


def code_hashes():
    return {p: hashlib.sha256(open(p, "rb").read()).hexdigest()[:16] for p in CODE if os.path.exists(p)}


def gen_dev_values(C):
    """gold-free per-unit baseline variables pooled over depths (dev units only)."""
    vals = dict(log_len=[])
    for P in C.depths:
        for u, reps in C.data.get(P, {}).items():
            if C.units[u].get("split") != "dev":
                continue
            vals["log_len"].append(float(np.mean([math.log(max(1, r["n_gen"])) for r in reps.values()])))
    return vals


def pre_dev_values(C):
    vals = dict(abs_m=[], H=[])
    for P in C.depths:
        for u, reps in C.data.get(P, {}).items():
            if C.units[u].get("split") != "dev":
                continue
            vals["abs_m"].append(float(np.mean([abs(r["m"]) for r in reps.values()])))
            hs = [r["H"] for r in reps.values() if r.get("H") is not None]
            if hs:
                vals["H"].append(float(np.mean(hs)))
    return vals


def tertiles(x):
    return [float(v) for v in np.quantile(np.asarray(x, float), [1 / 3, 2 / 3])] if len(x) >= 30 else None


def freeze_bins(bins, C):
    k = f"{C.name}|{C.model}|{C.kind}"
    vals = pre_dev_values(C) if C.rep_kind == "world" else gen_dev_values(C)
    cur = bins.setdefault(k, {})
    for v, x in vals.items():
        if v in cur:
            continue  # frozen
        t = tertiles(x)
        if t is not None:
            cur[v] = dict(cut=t, n_dev=len(x), frozen_at=time.strftime("%Y-%m-%dT%H:%M:%S"))
    if C.name == "gen_h2" and "cell_difficulty" not in cur:
        # dev-split depth-1 accuracy per family x length cell -> tertile label per cell (independent dev items)
        acc = {}
        for u, reps in C.data[C.depths[0]].items():
            if C.units[u].get("split") == "dev":
                acc.setdefault(C.units[u]["stratum"], []).append(float(np.mean([r["y"] for r in reps.values()])))
        if acc:
            m = {s: float(np.mean(v)) for s, v in acc.items()}
            cut = np.quantile(list(m.values()), [1 / 3, 2 / 3])
            cur["cell_difficulty"] = dict(acc_dev_depth1=m, cut=[float(c) for c in cut],
                                          label={s: ("hard" if a <= cut[0] else "medium" if a <= cut[1] else "easy") for s, a in m.items()},
                                          frozen_at=time.strftime("%Y-%m-%dT%H:%M:%S"))
    return bins


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--bins-only", action="store_true")
    a = ap.parse_args(argv)
    os.makedirs(MAN_R, exist_ok=True)
    dp = f"{MAN_R}/definitions.json"
    if not os.path.exists(dp) and not a.bins_only:
        json.dump(dict(DEFINITIONS, code_at_freeze=code_hashes(), frozen_at=time.strftime("%Y-%m-%dT%H:%M:%S"),
                       sha=sha16(DEFINITIONS)), open(dp, "w"), indent=1)
        print(f"[manifest] froze {dp}")
    cp, bp = f"{MAN_R}/cohorts.json", f"{MAN_R}/r8_bins.json"
    cohorts = json.load(open(cp)) if os.path.exists(cp) else {}
    bins = json.load(open(bp)) if os.path.exists(bp) else {}
    for spec in RC.all_cohorts():
        C = RC.load(*spec)
        k = "|".join(spec)
        snap = {}
        for split in ("all", "dev", "blind", "pilot"):
            U = C.common(split=None if split == "all" else split)
            if U:
                snap[split] = dict(n=len(U), sha16=sha16(sorted(U)))
        entry = cohorts.setdefault(k, {})
        if "first" not in entry and snap:
            entry["first"] = dict(snap, at=time.strftime("%Y-%m-%dT%H:%M:%S"), depths=list(C.depths))
        if snap:
            entry["latest"] = dict(snap, at=time.strftime("%Y-%m-%dT%H:%M:%S"), depths=list(C.depths))
        freeze_bins(bins, C)
    json.dump(cohorts, open(cp, "w"), indent=1)
    json.dump(bins, open(bp, "w"), indent=1)
    print(f"[manifest] cohorts={len(cohorts)} bins={len(bins)}")


if __name__ == "__main__":
    main()
