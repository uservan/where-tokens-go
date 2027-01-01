"""Phase R lane RB, R4: at the first differing candidate token, is a late update small, misaligned, or both?

Inputs (read-only): Q2 state rows + private vectors (outputs/phase_q/q2/state_{m}*.jsonl, vec/{m}/{key}.npz: zd_P = final
normalized state at the first diverging candidate position at native depth P, dvec = correct-minus-foil output-row
difference incl. the Dory per-token logit scale; Dory / Ouro heads have no bias and no softcap), Q1 raw rows (full
forced sequence likelihood margins, native within-repeat noise on dev).
Per unit and adjacent native interval a->b (identical token, identical forced prefix):
  dz = zd_b - zd_a, |dz| (displacement norm), |w| = |dvec| (candidate output-row difference), cos(w, dz) (alignment)
  proj = w . dz ; dgap_pre = logit gap change (pre-softcap) ; identity proj == dgap_pre (exact up to fp32 round-off)
  dgap_post = change of log p(value tok) - log p(foil tok) after log-softmax (post-softcap; equals dgap_pre when the
  head has no softcap) -- reported separately
  g_seq = Q1 full-string forced-likelihood margin change (never attributed to one vector)
Noise floor (predeclared, frozen on dev before blind is read): tau_tok[m] = q95 over dev units and native depths of the
|repeat - original| first-diverging-token log-prob gap on the Q1 native runtime (doubled: noise at a plus at b),
floored at 1e-4 nats; if no dev repeat exists yet, 0.02 nats (the Q1 repeat gate) labelled fallback.
Alignment is a ratio of sums sum(proj) / sum(|w| |dz|) over units with |dgap_pre| >= tau (excluded count and
excluded |dgap| mass reported); never per-unit ratios. Early (first) vs late (final) interval: |dz| per added pass,
|w|, ratio-of-sums alignment, mean dgap. Small late updates: final-interval units with |dz| / |zd_a| <= dev-frozen q25
(per model): mean dgap_pre, share > tau, share < -tau, mean g_seq and share g_seq > 0.
The final-head projection is an algebraic identity, not independent causal evidence.
  PYTHONPATH=src .venv/bin/python src/r4_stats.py [--boot 10000]
Outputs: results/phase_r/rb/r4_{units_summary,early_late,small_late,identity}.csv
"""
import argparse
import collections
import glob
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rb_common as RB  # noqa: E402

TAU_FLOOR, TAU_FALLBACK = 1e-4, 0.02


def pair_measures(za, zb, w, pa, pb, a, b):
    """pure: one interval's R4 measures from two states, the head direction and the two per-depth scalar dicts."""
    za, zb, w = (np.asarray(x, np.float64) for x in (za, zb, w))
    dz = zb - za
    dn, wn = float(np.linalg.norm(dz)), float(np.linalg.norm(w))
    proj = float(w @ dz)
    dpre = pb["logit_gap"] - pa["logit_gap"]
    dpost = pb["lp_gap"] - pa["lp_gap"]
    return dict(a=a, b=b, dz=dn, dz_pp=dn / (b - a), w=wn, wdz=wn * dn, proj=proj,
                cos=proj / (wn * dn) if wn * dn > 0 else None, rel_dz=dn / (float(np.linalg.norm(za)) + 1e-30),
                dgap_pre=dpre, dgap_post=dpost, id_err=abs(proj - dpre), post_minus_pre=abs(dpost - dpre),
                id_tol=1e-3 * max(1.0, abs(dpre)))


def load_units(m, qout="outputs/phase_q"):
    from q_common import unit_id
    rows, seen, out = [], set(), []
    for p in sorted(glob.glob(f"{qout}/q2/state_{m}*.jsonl")):
        rows += RB.load_jsonl(p)
    for r in rows:
        if r.get("key") in seen or r.get("div_pos") is None:
            continue
        seen.add(r.get("key"))
        f = f"{qout}/q2/vec/{m}/{r['key']}.npz"
        if not os.path.exists(f):
            continue
        V = np.load(f)
        if "dvec" not in V.files:
            continue
        ds = r["depths"]
        for a, b in zip(ds, ds[1:]):
            if f"zd_{a}" not in V.files or f"zd_{b}" not in V.files:
                continue
            x = pair_measures(V[f"zd_{a}"], V[f"zd_{b}"], V["dvec"], r["per_depth"][str(a)], r["per_depth"][str(b)], a, b)
            x.update(uid=unit_id(r["qid"], r["world"]), base=r["base"], stratum=r["stratum"], split=r["split"],
                     synthetic=r["synthetic"], lp_gap_a=r["per_depth"][str(a)]["lp_gap"],
                     lp_gap_b=r["per_depth"][str(b)]["lp_gap"])
            out.append(x)
    return out


def q1_raw(m, split):
    """{uid: {depth: pre-block}} from Q1 raw rows (usable depths only)."""
    try:
        from q1_stats import usable_depths
        from q_common import load_rows, unit_id
    except Exception:  # noqa: BLE001
        return {}
    D = collections.defaultdict(dict)
    for P in usable_depths(m):
        for r in load_rows("q1", "q1", m, P):
            if r["split"] == split:
                D[unit_id(r["qid"], r["world"])][P] = r["pre"]
    return D


def tok_repeat_noise(pre):
    """|repeat - original| first-diverging-token log-prob gap of one Q1 dev record (None if absent)."""
    d = pre.get("div_pos")
    rep = pre.get("repeat")
    if d is None or not rep:
        return None
    try:
        g0 = pre["value"]["lp"][d] - pre["foil"]["lp"][d]
        g1 = rep["value"][d] - rep["foil"][d]
    except (IndexError, KeyError, TypeError):
        return None
    return abs(g1 - g0)


def noise_floor(m):
    def comp():
        dev = q1_raw(m, "dev")
        v = [tok_repeat_noise(pre) for d in dev.values() for pre in d.values()]
        v = [x for x in v if x is not None]
        if len(v) < 8:
            return None
        return dict(tau=max(TAU_FLOOR, 2 * float(np.percentile(v, 95))), n=len(v), source="q1_dev_repeat_q95x2")
    t, src = RB.frozen_get(f"r4_tau|{m}", comp)
    if t is None:
        return dict(tau=TAU_FALLBACK, n=0, source="fallback_q1_repeat_gate_0.02"), "fallback (not frozen)"
    return t, src


def attach_seq(units, m):
    for split in ("dev", "blind"):
        Q = q1_raw(m, split)
        for x in units:
            if x["split"] != split:
                continue
            d = Q.get(x["uid"], {})
            if x["a"] in d and x["b"] in d:
                ma = sum(d[x["a"]]["value"]["lp"]) - sum(d[x["a"]]["foil"]["lp"])
                mb = sum(d[x["b"]]["value"]["lp"]) - sum(d[x["b"]]["foil"]["lp"])
                x["g_seq"] = mb - ma
                dv = d[x["b"]].get("div") or {}
                da = d[x["a"]].get("div") or {}
                if dv and da:
                    x["g_div_native"] = (dv["v_lp"] - dv["f_lp"]) - (da["v_lp"] - da["f_lp"])
                    x["xrt_err"] = abs(x["g_div_native"] - x["dgap_post"])
    return units


def summarize_model(m, units, tau, nb):
    rows_sum, rows_el, rows_small, rows_id = [], [], [], []
    for split in ("blind", "dev"):
        for kind in ("synthetic", "natural"):
            U = [x for x in units if x["split"] == split and x["synthetic"] == (kind == "synthetic")]
            if not U:
                continue
            lab0 = dict(model=m, split=split, kind=kind, tau=RB.r5(tau))
            B = RB.Boot({x["base"]: x["stratum"] for x in U}, b=nb)
            ivs = sorted({(x["a"], x["b"]) for x in U})
            # identity validation
            for (a, b) in ivs:
                L = [x for x in U if (x["a"], x["b"]) == (a, b)]
                xr = [x["xrt_err"] for x in L if x.get("xrt_err") is not None]
                rows_id.append(dict(lab0, interval=RB.interval_label(a, b), units=len(L),
                                    id_err_max=RB.r5(max(x["id_err"] for x in L)),
                                    id_within_tol=sum(x["id_err"] <= x["id_tol"] for x in L),
                                    post_minus_pre_max=RB.r5(max(x["post_minus_pre"] for x in L)),
                                    xruntime_lp_gap_err_median=RB.r5(np.median(xr)) if xr else None, xruntime_n=len(xr)))
                for mt in ("dz", "dz_pp", "w", "dgap_pre", "dgap_post", "g_seq", "rel_dz"):
                    r = B.mean(RB.base_mean(L, mt))
                    if r["n"]:
                        rows_sum.append(dict(lab0, interval=RB.interval_label(a, b), a=a, b=b, measure=mt, **r))
                keep = [x for x in L if abs(x["dgap_pre"]) >= tau and x["wdz"] > 0]
                exc = [x for x in L if abs(x["dgap_pre"]) < tau]
                tot = sum(abs(x["dgap_pre"]) for x in L)
                r = B.ratio(RB.base_mean(keep, "proj"), RB.base_mean(keep, "wdz"))
                rows_sum.append(dict(lab0, interval=RB.interval_label(a, b), a=a, b=b, measure="align_ratio_of_sums",
                                     excluded_units=len(exc), excluded_mass=RB.r5(sum(abs(x["dgap_pre"]) for x in exc) / tot)
                                     if tot > 0 else None, **r))
                r = B.mean(RB.base_mean([dict(x, imp=float(x["dgap_pre"] > tau)) for x in L], "imp"))
                rows_sum.append(dict(lab0, interval=RB.interval_label(a, b), a=a, b=b, measure="share_dgap_gt_tau", **r))
            el = RB.early_late(ivs)
            if el:
                (a1, b1), (a2, b2) = el
                E = [x for x in U if (x["a"], x["b"]) == (a1, b1)]
                Lt = [x for x in U if (x["a"], x["b"]) == (a2, b2)]
                lab = dict(lab0, early=f"{a1}->{b1}", late=f"{a2}->{b2}",
                           note="dz_pp / dgap_pp are per-added-pass slopes (interval divided by its pass count)")
                for x in E + Lt:
                    x["dgap_pp"] = x["dgap_pre"] / (x["b"] - x["a"])
                for mt in ("dz_pp", "w", "dgap_pp", "rel_dz"):
                    r = B.diff(RB.base_mean(Lt, mt), RB.base_mean(E, mt))
                    if r["n"]:
                        rows_el.append(dict(lab, measure=f"late-early {mt}", **r))
                for nm, L in (("early", E), ("late", Lt)):
                    keep = [x for x in L if abs(x["dgap_pre"]) >= tau and x["wdz"] > 0]
                    r = B.ratio(RB.base_mean(keep, "proj"), RB.base_mean(keep, "wdz"))
                    rows_el.append(dict(lab, measure=f"{nm} align_ratio_of_sums", **r))
                # small late updates
                h, src = RB.frozen_get(f"r4_reldz_q25|{m}|{kind}|{a2}->{b2}", lambda: RB.quantile(
                    [x["rel_dz"] for x in units if x["split"] == "dev" and x["synthetic"] == (kind == "synthetic")
                     and (x["a"], x["b"]) == (a2, b2)], 25))
                if h is not None:
                    S = [dict(x, gt=float(x["dgap_pre"] > tau), lt=float(x["dgap_pre"] < -tau),
                              gs=None if x.get("g_seq") is None else float(x["g_seq"] > 0)) for x in Lt if x["rel_dz"] <= h]
                    labs = dict(lab0, interval=RB.interval_label(a2, b2), rel_dz_q25=RB.r5(h), threshold_source=src, units=len(S))
                    for mt, nm in (("dgap_pre", "mean dgap_pre"), ("gt", "share dgap > tau"), ("lt", "share dgap < -tau"),
                                   ("g_seq", "mean g_seq (full forced likelihood)"), ("gs", "share g_seq > 0")):
                        r = B.mean(RB.base_mean(S, mt))
                        rows_small.append(dict(labs, measure=nm, **r))
    return rows_sum, rows_el, rows_small, rows_id


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=RB.NB)
    a = ap.parse_args(argv)
    S, E, SM, ID, cov = [], [], [], [], []
    for m in ("dory", "ouro"):
        U = load_units(m)
        tau, src = noise_floor(m)
        cov.append(dict(analysis="R4", model=m, interval_units=len(U), tau=tau["tau"], tau_source=tau["source"],
                        tau_n=tau["n"], tau_state=src))
        if not U:
            continue
        attach_seq(U, m)
        s, e, sm, i = summarize_model(m, U, tau["tau"], a.boot)
        S += s
        E += e
        SM += sm
        ID += i
    cov.append(dict(analysis="R4", model="tml", interval_units=0, tau=None, tau_source="unavailable: no validated TML "
                    "HF / hook path (Phase N, P0); native-score-only, no state measures"))
    note = "unavailable: no Q2 state rows yet (outputs/phase_q/q2/state_*.jsonl; held on P0 readout verdict)"
    RB.wcsv(f"{RB.RRB}/r4_units_summary.csv", S, note)
    RB.wcsv(f"{RB.RRB}/r4_early_late.csv", E, note)
    RB.wcsv(f"{RB.RRB}/r4_small_late.csv", SM, note)
    RB.wcsv(f"{RB.RRB}/r4_identity.csv", ID, note)
    RB.wcsv(f"{RB.RRB}/r4_coverage.csv", cov)
    print(f"[r4] units {[c.get('interval_units') for c in cov]}", flush=True)
    return dict(S=S, E=E, SM=SM, ID=ID, cov=cov)


if __name__ == "__main__":
    main()
