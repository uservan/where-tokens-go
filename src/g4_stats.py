"""Phase G §G4 statistics (CPU).

Outcome per continuation: correct final answer inside the allowance (noncompletion = failure, also reported).
Unit = question (seeds averaged); equal weight per question then per represented set; 10,000 stratified (set) cluster
bootstrap draws, seed 417, percentile CI, centered p with plus-one correction. Strata: held-out (G1 held-out half,
primary), dev (G1), phase_f_exploratory (G0 questions). Contrasts:
  main_D_interaction   [acc(D_restored) - acc(D_neutral)] at reader S  minus  the same at reader D
  sec_S_interaction    [acc(S_intact) - acc(S_neutral)] at reader S   minus  the same at reader D
  within-reader effects (restored - neutral, intact - neutral, intact - deleted, corrupt - neutral, retdel - intact)
Also wrong-value propagation (corrupted value reappears in the continuation; answer accuracy under D_corrupt),
regenerated step rate (the omitted value reappears in D_intact / D_neutral continuations), suffix tokens, net tokens
including the insertion, noncompletion, the 8,192-token censoring subset and immediate forced answers.
  python src/g4_stats.py -> results/phase_g/g4/*.csv
"""
import collections
import json
import os
import re

import numpy as np

from g2_stats import strat_boot, wcsv

OUT = "results/phase_g/g4"
DEEP = {"tml": 5, "dory": 4}
END = {"tml": "<|end_message|>", "dory": "</think>"}


def grade_row(r):
    from analyze import grade as g0grade, last_boxed
    from g_grade import grade as g1grade
    m = r["model"]
    if END[m] not in r["out"]:
        return False, True
    fin = r["out"].split(END[m], 1)[1]
    pred = last_boxed(fin)
    if r["which"] == "g0":
        return bool(g0grade(r["dataset"], pred, r["gold"])), False
    return bool(g1grade(r["qkind"], pred, r["gold"])), False


def load(m, long=False):
    rows = []
    for P in (1, DEEP[m]):
        fn = f"outputs/phase_g/g4/cont_{m}_r{P}{'_long' if long else ''}.jsonl"
        if os.path.exists(fn):
            rows += [json.loads(l) for l in open(fn)]
    for r in rows:
        r["correct"], r["noncomplete"] = grade_row(r)
        r["regen"] = bool(re.search(rf"(?<![\d.]){re.escape(r['value'])}(?![\d])", r["out"]))
        r["cv_seen"] = bool(re.search(rf"(?<![\d.]){re.escape(r['corrupted_value'])}(?![\d])", r["out"]))
    return rows


def per_q(rows, meas):
    q = collections.defaultdict(lambda: collections.defaultdict(list))
    meta = {}
    for r in rows:
        q[r["qid"]][(r["arm"], r["reader"])].append(float(r[meas]))
        meta[r["qid"]] = (r["dataset"], r["split"])
    return {k: {a: np.mean(v) for a, v in d.items()} for k, d in q.items()}, meta


def main():
    os.makedirs(OUT, exist_ok=True)
    con, arms, desc = [], [], []
    for m, D in DEEP.items():
        for long in (False, True):
            rows = load(m, long)
            if not rows:
                continue
            for meas in ("correct", "noncomplete", "regen", "cv_seen", "n_gen"):
                Q, meta = per_q(rows, meas)
                for split in ("heldout", "dev", "phase_f_exploratory", "all_g1"):
                    qs = [q for q in Q if (meta[q][1] == split or split == "all_g1" and meta[q][1] in ("heldout", "dev"))]
                    for arm in sorted({a for q in qs for a in Q[q]}):
                        v = [Q[q][arm] for q in qs if arm in Q[q]]
                        if v:
                            arms.append(dict(model=m, allowance=8192 if long else 2048, split=split, measure=meas, arm=arm[0],
                                             reader=arm[1], value=round(float(np.mean(v)), 4), n_q=len(v)))
                    if meas != "correct":
                        continue
                    defs = {
                        "main_D_interaction": (("D_restored", 1), ("D_neutral", 1), ("D_restored", D), ("D_neutral", D)),
                        "sec_S_interaction": (("S_intact", 1), ("S_neutral", 1), ("S_intact", D), ("S_neutral", D)),
                        "restored_minus_neutral_S": (("D_restored", 1), ("D_neutral", 1)),
                        "restored_minus_neutral_D": (("D_restored", D), ("D_neutral", D)),
                        "restored_minus_intact_S": (("D_restored", 1), ("D_intact", 1)),
                        "restored_minus_intact_D": (("D_restored", D), ("D_intact", D)),
                        "corrupt_minus_neutral_S": (("D_corrupt", 1), ("D_neutral", 1)),
                        "corrupt_minus_neutral_D": (("D_corrupt", D), ("D_neutral", D)),
                        "Sintact_minus_neutral_S": (("S_intact", 1), ("S_neutral", 1)),
                        "Sintact_minus_neutral_D": (("S_intact", D), ("S_neutral", D)),
                        "Sintact_minus_deleted_S": (("S_intact", 1), ("S_deleted", 1)),
                        "Sintact_minus_deleted_D": (("S_intact", D), ("S_deleted", D)),
                        "deletion_interaction": (("S_intact", 1), ("S_deleted", 1), ("S_intact", D), ("S_deleted", D)),
                        "retdel_minus_intact_S": (("S_retdel", 1), ("S_intact", 1)),
                        "retdel_minus_intact_D": (("S_retdel", D), ("S_intact", D)),
                    }
                    for name, ks in defs.items():
                        sub = [q for q in qs if all(k in Q[q] for k in ks)]
                        if len(sub) < 3:
                            con.append(dict(model=m, allowance=8192 if long else 2048, split=split, contrast=name, n_q=len(sub)))
                            continue
                        if len(ks) == 4:
                            v = [(Q[q][ks[0]] - Q[q][ks[1]]) - (Q[q][ks[2]] - Q[q][ks[3]]) for q in sub]
                        else:
                            v = [Q[q][ks[0]] - Q[q][ks[1]] for q in sub]
                        pt, lo, hi, p = strat_boot(v, [(meta[q][0],) for q in sub])
                        con.append(dict(model=m, allowance=8192 if long else 2048, split=split, contrast=name, estimate=round(pt, 4),
                                        lo=round(lo, 4), hi=round(hi, 4), p=round(p, 5), n_q=len(sub),
                                        n_sets=len({meta[q][0] for q in sub})))
            if not long:
                ins = collections.defaultdict(dict)
                for r in rows:
                    ins[r["qid"]][r["arm"]] = r["n_prefix"]
                for arm in ("D_restored", "D_neutral", "D_corrupt", "S_intact", "S_neutral"):
                    base = "D_intact" if arm.startswith("D") else "S_deleted"
                    for P in (1, D):
                        sub = [r for r in rows if r["arm"] == arm and r["reader"] == P and base in ins[r["qid"]]]
                        if sub:
                            desc.append(dict(model=m, arm=arm, reader=P, suffix_tokens=round(np.mean([r["n_gen"] for r in sub]), 1),
                                             insertion_tokens=round(np.mean([ins[r["qid"]][arm] - ins[r["qid"]][base] for r in sub]), 1),
                                             net_tokens=round(np.mean([r["n_gen"] + ins[r["qid"]][arm] - ins[r["qid"]][base] for r in sub]), 1),
                                             n=len(sub)))
    wcsv(f"{OUT}/contrasts.csv", con)
    wcsv(f"{OUT}/arms.csv", arms)
    wcsv(f"{OUT}/tokens.csv", desc)
    forced()
    funnel()


def forced():
    rows = []
    for m, D in DEEP.items():
        for P in (1, D):
            fn = f"outputs/phase_g/g4/forced_{m}_r{P}.jsonl"
            if not os.path.exists(fn):
                continue
            g = collections.defaultdict(list)
            for r in map(json.loads, open(fn)):
                for meas in ("margin", "gold_norm_lp", "gold_seq_lp"):
                    if r.get(meas) is not None:
                        g[(r["lane"], r["arm"], r["split"] if r["which"] == "g1" else "phase_f_exploratory", meas)].append(r[meas])
            for (lane, arm, split, meas), v in sorted(g.items()):
                rows.append(dict(model=m, reader=P, lane=lane, arm=arm, split=split, measure=meas, mean=round(float(np.mean(v)), 4), n=len(v)))
    wcsv(f"{OUT}/forced.csv", rows)


def funnel():
    rows = []
    for which in ("g0", "g1"):
        fn = f"outputs/phase_g/g3/pairs_{which}.jsonl"
        if not os.path.exists(fn):
            continue
        c = collections.Counter()
        for r in map(json.loads, open(fn)):
            if r["kind"] != "main":
                continue
            k = (r["model"], r["dataset"], r["split"])
            c[k + ("selected_pairs",)] += 1
            c[k + ("has_omitted_step",)] += any(s["label"] == "omitted" for s in r["steps"])
            c[k + ("has_verified_omitted",)] += any(s["label"] == "omitted" and s.get("ver_eqs") for s in r["steps"])
            c[k + ("g4_eligible",)] += r["g4"] is not None
            c[k + ("g4_retdel_control",)] += bool(r["g4"] and r["g4"].get("retained_ctrl"))
        for k, v in sorted(c.items()):
            rows.append(dict(which=which, model=k[0], dataset=k[1], split=k[2], item=k[3], n=v))
    wcsv(f"{OUT}/eligibility.csv", rows)


if __name__ == "__main__":
    main()
