"""K1 / L2 statistics and the four primary tests (CPU; runs on whatever is complete).

K1 (exploratory): per arm minus native D at the same prefix: JS of the next-token distribution, top-1 flip rate,
  Delta NLL of the emitted next token, Delta gold log-prob / margin at the answer cue; native S minus native D as the
  reference gap; arm-vs-control contrasts (all_past - random32 is not size-matched, so last32 - random32 is the
  matched one; adjacent and norm_matched as alternative explanations). Unit = discovery question, dataset strata.
L2 (primary per model): failure-penalized suffix tokens (correct = actual tokens through completion, otherwise 2048),
  anchor swap minus control swap, averaged over the two suffix seeds within base item; equal weight per family x
  length cell; base items resampled within cells (10,000 draws, seed 417). Secondary: each swap minus identity,
  correctness, next verified update (step j+1) presence and wrong steps, cap rate, eligibility / unmatched counts,
  and the fraction of rows where a later query demonstrably saw the edit.
Primary table: L1-TML, L1-Dory (results/phase_jkl/l1/contrasts.csv, blind, budget 1024) and L2-TML, L2-Dory; Holm over
  the four, an unavailable / untestable test counted as p = 1 for the adjustment only. Gate status from J0 is attached;
  a test whose model failed J0 on the intervention runtime is labelled diagnostic.
  python src/jkl_stats_k.py -> results/phase_jkl/{k1,l2}/*.csv, results/phase_jkl/primary.csv
"""
import collections
import csv
import json
import os

import numpy as np

from i_boot import Joint, add_bh, holm, row
from jkl_common import L2_CAP, OUT, RES, SD, load_jsonl, wcsv


def k1():
    res = []
    for m in ("tml", "dory"):
        R = load_jsonl(f"{OUT}/k1/{m}.jsonl")
        if not R:
            continue
        units = sorted({r["qid"] for r in R})
        by = {r["qid"]: r for r in R}
        J = Joint(units, lambda u: by[u]["dataset"], lambda u: (by[u]["dataset"], u))
        arms = sorted({a for r in R for a in r["arms"]})
        for kind in ("all", "natural", "synthetic"):
            us = [u for u in units if kind == "all" or by[u]["kind"] == kind]
            if not us:
                continue
            Jk = J if kind == "all" else Joint(us, lambda u: by[u]["dataset"], lambda u: (by[u]["dataset"], u))
            for arm in arms:
                for meas in ("js_next", "flip", "nll_y", "gold_lp", "gold_margin", "label_js"):
                    def val(u, arm=arm, meas=meas):
                        a = by[u]["arms"].get(arm, {})
                        d = by[u]["arms"]["native_D"]
                        if a.get(meas) is None:
                            return None
                        if meas in ("nll_y", "gold_lp", "gold_margin"):
                            return None if d.get(meas) is None else a[meas] - d[meas]
                        return float(a[meas])
                    pt, bs, n, nds = Jk.stat({u: val(u) for u in us})
                    res.append(row(dict(model=m, kind=kind, arm=arm, measure=meas if meas in ("js_next", "flip", "label_js") else f"delta_{meas}_vs_D"),
                                   pt, bs, n, nds))
            for a1, a2 in (("last32", "random32"), ("all_past", "norm_matched"), ("all_past", "adjacent"), ("all_past", "identity")):
                for meas in ("js_next", "gold_margin"):
                    def dv(u, a1=a1, a2=a2, meas=meas):
                        x, y = by[u]["arms"].get(a1, {}).get(meas), by[u]["arms"].get(a2, {}).get(meas)
                        return None if x is None or y is None else x - y
                    pt, bs, n, nds = Jk.stat({u: dv(u) for u in us})
                    res.append(row(dict(model=m, kind=kind, arm=f"{a1}-{a2}", measure=meas), pt, bs, n, nds))
    os.makedirs(f"{RES}/k1", exist_ok=True)
    wcsv(f"{RES}/k1/effects.csv", add_bh(res))
    return res


def l2():
    res, elig, prim = [], [], {}
    for m in ("tml", "dory"):
        R = load_jsonl(f"{OUT}/l2/{m}.jsonl")
        if not R:
            continue
        c = collections.Counter((r["split"], r["eligible"], r.get("reason", "ok")) for r in R)
        for (sp, e, why), n in sorted(c.items()):
            elig.append(dict(model=m, split=sp, eligible=e, reason=why, n=n))
        for split in ("blind", "dev"):
            E = [r for r in R if r["eligible"] and r["split"] == split]
            if not E:
                continue
            by = {r["qid"]: r for r in E}
            units = sorted(by)
            J = Joint(units, lambda u: f"{by[u]['family']}_{by[u]['length']}", lambda u: (f"{by[u]['family']}_{by[u]['length']}", u))
            per = {u: {a: [x for x in by[u]["rows"] if x["arm"] == a] for a in ("identity", "anchor", "control")} for u in units}
            mean = lambda u, a, f: float(np.mean([f(x) for x in per[u][a]])) if per[u][a] else None
            meas = dict(fp_tokens=lambda x: x["fp_tokens"], correct=lambda x: float(x["correct"]),
                        next_update_present=lambda x: float(x["next_update_status"] == "present"),
                        capped=lambda x: float(not x["finished"]), n_wrong=lambda x: float(x["n_wrong"]),
                        n_suffix=lambda x: float(x["n_suffix"]))
            for nm, f in meas.items():
                for a in ("identity", "anchor", "control"):
                    pt, bs, n, nds = J.stat({u: mean(u, a, f) for u in units})
                    res.append(row(dict(model=m, split=split, measure=nm, contrast=f"level_{a}"), pt, bs, n, nds))
                for a1, a2 in (("anchor", "control"), ("anchor", "identity"), ("control", "identity")):
                    vals = {u: (mean(u, a1, f) - mean(u, a2, f)) if mean(u, a1, f) is not None and mean(u, a2, f) is not None else None for u in units}
                    pt, bs, n, nds = J.stat(vals)
                    r_ = row(dict(model=m, split=split, measure=nm, contrast=f"{a1}_minus_{a2}"), pt, bs, n, nds)
                    res.append(r_)
                    if split == "blind" and nm == "fp_tokens" and (a1, a2) == ("anchor", "control"):
                        prim[m] = r_
            seen = [v for r in E for v in (r.get("second_step_logit_diff") or {}).values()]
            res.append(dict(model=m, split=split, measure="later_query_sees_edit_fraction", n=len(seen),
                            estimate=float(np.mean([v > 0 for v in seen])) if seen else None))
    os.makedirs(f"{RES}/l2", exist_ok=True)
    wcsv(f"{RES}/l2/effects.csv", add_bh([r for r in res if "p" in r]) + [r for r in res if "p" not in r])
    wcsv(f"{RES}/l2/eligibility.csv", elig)
    return prim


def gates():
    g = {}
    # the runtime the K/L2 lanes use: Dory = fp32 HF (bf16 failed the gate narrowly), TML = bf16 HF (fake-quant did not help)
    for m, var in (("tml", "tml"), ("dory", "dory_fp32")):
        p = f"{OUT}/j0/{var}.json"
        if os.path.exists(p):
            j = json.load(open(p))
            g[m] = all(j.get(str(P), j.get(P, {})).get("gate_pass") for P in SD[m])
    return g


def primary(prim_l2):
    rows = []
    l1 = {}
    p = f"{RES}/l1/contrasts.csv"
    if os.path.exists(p):
        for r in csv.DictReader(open(p)):
            if r["split"] == "blind" and r["budget"] == "1024" and r["contrast"] == "writer_D_minus_S_success" and r["arm"] == "clean":
                l1[r["model"]] = r
    G = gates()
    for m in ("tml", "dory"):
        r = l1.get(m)
        rows.append(dict(test=f"L1-{m.upper() if m == 'tml' else 'Dory'}", model=m, contrast="D writer - S writer, success at budget 1024 (switch 512)",
                         n=r["n"] if r else 0, estimate=r["estimate"] if r else None, lo=r["lo"] if r else None,
                         hi=r["hi"] if r else None, p=float(r["p"]) if r and r["p"] not in ("", None) else None,
                         status="available" if r else "unavailable (not yet run)", runtime="serving runtime (validated)"))
    for m in ("tml", "dory"):
        r = prim_l2.get(m)
        gate = G.get(m)
        st = "available" if r else "unavailable (not yet run)"
        if r and gate is False:
            st = "diagnostic (J0 gate failed on the HF intervention runtime)"
        rows.append(dict(test=f"L2-{m.upper() if m == 'tml' else 'Dory'}", model=m, contrast="anchor swap - control swap, failure-penalized suffix tokens",
                         n=r["n"] if r else 0, estimate=r["estimate"] if r else None, lo=r["lo"] if r else None, hi=r["hi"] if r else None,
                         p=r["p"] if r else None, status=st, runtime=f"HF local (J0 gate {'pass' if gate else 'fail' if gate is False else 'pending'})"))
    ps = [x["p"] if x["p"] is not None and x["status"] == "available" else 1.0 for x in rows]
    for x, a in zip(rows, holm(ps)):
        x["p_for_holm"] = round(ps[rows.index(x)], 5)
        x["p_holm"] = round(a, 5)
    wcsv(f"{RES}/primary.csv", rows)
    return rows


def main():
    k1()
    prim = l2()
    rows = primary(prim)
    for r in rows:
        print(r["test"], r["status"], r["estimate"], r["p_holm"])


if __name__ == "__main__":
    main()
