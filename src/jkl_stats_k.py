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
K2 / K3 (exploratory): see k2() / k3().
  python src/jkl_stats_k.py -> results/phase_jkl/{k1,k2,k3,l2}/*.csv, results/phase_jkl/primary.csv
"""
import collections
import csv
import json
import os

import numpy as np

from i_boot import Joint, add_bh, holm, row
from jkl_common import EXPLORATORY, J0_RUNTIME, L2_CAP, OUT, RES, SD, load_jsonl, wcsv


def k1():
    res = []
    for m in ("tml", "dory", "ouro"):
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
    # BH: TML/Dory rows as before; the Ouro exploratory replication is its own family (never mixed in)
    main = add_bh([r for r in res if r["model"] not in EXPLORATORY])
    expl = add_bh([dict(r, scope="exploratory replication (not pooled, not in Holm)") for r in res if r["model"] in EXPLORATORY])
    res = main + expl
    wcsv(f"{RES}/k1/effects.csv", res)
    return res


def _late_mean(d, layers, late_idx):
    vals = [float(np.mean([d[str(l)][i] for i in late_idx if i < len(d[str(l)])])) for l in layers if str(l) in d]
    return float(np.mean(vals)) if vals else None


def k2():
    """K2 effects (exploratory). Depth block: shallow-donor K-only / V-only / both, all core layers and single layers,
    each minus native D at the same prefix; interaction = both - K - V (additive measures); attention-output relative
    norm change / cosine distance at the patched layer(s), late passes. World block: same-depth donors from world B
    and the alternate wording; agreement of the K-vs-V pattern between blocks."""
    res, agree = [], []
    for m in ("tml", "dory"):
        R = load_jsonl(f"{OUT}/k2/{m}.jsonl")
        if not R:
            continue
        S, D = SD[m]
        late_idx = list(range(1, D))  # attention records are per pass in call order: index p-1
        for block in ("depth", "world"):
            B_ = [r for r in R if r["block"] == block]
            if not B_:
                continue
            by = {r["qid"]: r for r in B_}
            units = sorted(by)
            J = Joint(units, lambda u: by[u]["dataset"], lambda u: (by[u]["dataset"], u))
            arms = sorted({a for r in B_ for a in r["arms"]})
            add_meas = ("nll_y", "fut_nll", "margin_gold", "lp_gold", "margin_goldA", "lp_goldA", "margin_goldB", "lp_goldB")

            def val(u, arm, meas):
                a = by[u]["arms"].get(arm, {})
                d = by[u]["arms"]["native_D"]
                if meas == "attn_rel_norm" or meas == "attn_cosdist":
                    if meas not in a:
                        return None
                    lay = [int(arm.split("_")[0][1:])] if arm.startswith("L") and arm[1].isdigit() else [int(x) for x in a[meas]]
                    return _late_mean(a[meas], lay, late_idx)
                if a.get(meas) is None:
                    return None
                if meas in add_meas:
                    return None if d.get(meas) is None else a[meas] - d[meas]
                return float(a[meas])
            meas_list = ("js_next", "flip", "label_js", "attn_rel_norm", "attn_cosdist") + add_meas
            for arm in arms:
                for meas in meas_list:
                    vals = {u: val(u, arm, meas) for u in units}
                    if all(v is None for v in vals.values()):
                        continue
                    pt, bs, n, nds = J.stat(vals)
                    res.append(row(dict(model=m, block=block, arm=arm, measure=meas if meas not in add_meas else f"delta_{meas}_vs_D"), pt, bs, n, nds))
            # interactions and K-vs-V contrasts
            pref = [("all", "all")] if block == "depth" else [("B_all", "B_all"), ("B_late", "B_late"), ("alt_all", "alt_all")]
            if block == "depth":
                pref += [(f"L{l}", f"L{l}") for l in sorted({int(a.split("_")[0][1:]) for a in arms if a.startswith("L") and a[1].isdigit()})]
            for p_, _ in pref:
                for meas in ("nll_y", "fut_nll", "margin_gold", "margin_goldA", "lp_goldB"):
                    f = lambda u, arm: val(u, arm, meas)
                    inter = {u: (None if None in (f(u, f"{p_}_KV"), f(u, f"{p_}_K"), f(u, f"{p_}_V")) else f(u, f"{p_}_KV") - f(u, f"{p_}_K") - f(u, f"{p_}_V")) for u in units}
                    kv = {u: (None if None in (f(u, f"{p_}_K"), f(u, f"{p_}_V")) else f(u, f"{p_}_K") - f(u, f"{p_}_V")) for u in units}
                    for nm, vals in (("interaction_KV_minus_K_minus_V", inter), ("K_minus_V", kv)):
                        if all(v is None for v in vals.values()):
                            continue
                        pt, bs, n, nds = J.stat(vals)
                        r_ = row(dict(model=m, block=block, arm=f"{p_}:{nm}", measure=f"delta_{meas}_vs_D"), pt, bs, n, nds)
                        res.append(r_)
                        if nm == "K_minus_V" and p_ in ("all", "B_all"):
                            agree.append(dict(model=m, block=block, arm=p_, measure=meas, estimate=r_["estimate"], lo=r_["lo"], hi=r_["hi"]))
    os.makedirs(f"{RES}/k2", exist_ok=True)
    wcsv(f"{RES}/k2/effects.csv", add_bh(res))
    # agreement: sign of K - V (on the gold-margin family) in the depth block vs the world block (B donor)
    ag = []
    for m in ("tml", "dory"):
        d = [a for a in agree if a["model"] == m and a["block"] == "depth" and a["measure"] == "margin_gold"]
        w = [a for a in agree if a["model"] == m and a["block"] == "world" and a["measure"] == "margin_goldA"]
        if d and w:
            sd, sw = np.sign(d[0]["estimate"] or 0), np.sign(w[0]["estimate"] or 0)
            ag.append(dict(model=m, depth_K_minus_V=d[0]["estimate"], world_K_minus_V=w[0]["estimate"], same_sign=bool(sd == sw),
                           note="interpret the depth K/V split only where it agrees with the matched-world split"))
    wcsv(f"{RES}/k2/kv_agreement.csv", ag)
    return res


K3_OFFS = ("1", "2", "4", "8", "16", "32", "64", "128")


def k3():
    """K3 effects by J3 quadrant (exploratory). Unit = quadrant x question (one site each); one joint bootstrap over
    all quadrants, clusters = question within dataset, so quadrant-minus-random contrasts use the same draws.
    Also: balance of the matching variables, censoring per offset, localization (offset of the largest JS)."""
    res, bal, cen = [], [], []
    for m in ("tml", "dory"):
        R = load_jsonl(f"{OUT}/k3/{m}.jsonl")
        if not R:
            continue
        by = {f"{r['quadrant']}|{r['qid']}": r for r in R}
        units = sorted(by)
        J = Joint(units, lambda u: by[u]["dataset"], lambda u: (by[u]["dataset"], by[u]["qid"]))
        quads = sorted({r["quadrant"] for r in R})
        arms = sorted({a for r in R for a in r["arms"]})
        for qd in quads:
            rs = [r for r in R if r["quadrant"] == qd]
            bal.append(dict(model=m, quadrant=qd, n=len(rs), mean_entS=round(float(np.mean([r["entS"] for r in rs])), 4),
                            mean_rel_pos=round(float(np.mean([r["rel_pos"] for r in rs])), 4),
                            digit_share=round(float(np.mean([r["digit"] for r in rs])), 4),
                            synthetic_share=round(float(np.mean([r["source"] == "synthetic" for r in rs])), 4),
                            writer_D_share=round(float(np.mean([r["writer"] == SD[m][1] for r in rs])), 4),
                            mean_H=round(float(np.mean([r["H"] for r in rs])), 2), censored_share=round(float(np.mean([r["censored"] for r in rs])), 4),
                            mean_js_site=float(np.mean([r["js"] for r in rs])), mean_motion_site=float(np.mean([r["motion"] for r in rs])),
                            n_identity_nonzero=int(sum(r["arms"]["identity"]["max_abs"] != 0 for r in rs))))
            for o in K3_OFFS:
                cen.append(dict(model=m, quadrant=qd, offset=int(o), n_at_risk=sum(o in r["arms"]["identity"]["dnll"] for r in rs), n_sites=len(rs)))

        def get(u, arm, meas):
            a = by[u]["arms"].get(arm)
            if a is None:
                return None
            if meas.startswith("dnll@") or meas.startswith("js@"):
                k_, o = meas.split("@")
                return a[k_].get(o)
            return a.get(meas)
        meas_list = ["mean_dnll", "mean_js", "max_js", "argmax_js_offset", "delta_gold_margin", "label_js"] + \
            [f"dnll@{o}" for o in K3_OFFS] + [f"js@{o}" for o in K3_OFFS]
        for arm in arms:
            for meas in meas_list:
                for qd in quads:
                    vals = {u: get(u, arm, meas) for u in units if by[u]["quadrant"] == qd}
                    if all(v is None for v in vals.values()):
                        continue
                    pt, bs, n, nds = J.stat(vals)
                    res.append(row(dict(model=m, quadrant=qd, arm=arm, measure=meas, contrast="level"), pt, bs, n, None))
                    if qd != "random" and "random" in quads:
                        vr = {u: get(u, arm, meas) for u in units if by[u]["quadrant"] == "random"}
                        pr, br, nr, _ = J.stat(vr)
                        if pt is not None and pr is not None:
                            res.append(row(dict(model=m, quadrant=qd, arm=arm, measure=meas, contrast="minus_random"), pt - pr, bs - br, n + nr, None))
    os.makedirs(f"{RES}/k3", exist_ok=True)
    wcsv(f"{RES}/k3/effects.csv", add_bh(res))
    wcsv(f"{RES}/k3/balance.csv", bal)
    wcsv(f"{RES}/k3/censoring.csv", cen)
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
    for m, var in J0_RUNTIME.items():
        p = f"{OUT}/j0/{var}.json"
        if os.path.exists(p):
            j = json.load(open(p))
            g[m] = all(j.get(str(P), j.get(P, {})).get("gate_pass") for P in SD[m])
    return g


def l2_lanes_done(m):
    """Both blind shards finished: the dispatcher log carries '[i] TAG all done' only after every task exited 0."""
    log = "outputs/phase_i/logs/i.log"
    txt = open(log).read() if os.path.exists(log) else ""
    return all(f"[i] jkl2_l2_{m}_s{k} all done" in txt for k in (0, 1))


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
        if r and not l2_lanes_done(m):
            st = "interim (L2 blind lanes still running; not a final result)"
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
    k2()
    k3()
    prim = l2()
    rows = primary(prim)
    for r in rows:
        print(r["test"], r["status"], r["estimate"], r["p_holm"])


if __name__ == "__main__":
    main()
