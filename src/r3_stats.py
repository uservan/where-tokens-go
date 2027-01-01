"""Phase R lane RB, R3: do updates shrink, and where? Motion, update-norm ratio, JS and next-state margin by transition.

Per adjacent native interval a->b at the Q1 pre-mention query (identical sites; Q1 raw rows via q2_stats.native_sites,
read-only reuse) and, where Q2 states exist (Dory / Ouro heavy units with gated HF readout), the final normalized
state at the query:
  js        next-token Jensen-Shannon between depths a and b (top-256 + tail bucket: a lower bound; tail reported)
  motion    endpoint motion = cosine distance between z_a and z_b; rel_l2 = ||z_b - z_a|| / ||z_a||
  upd_pp    per-added-pass update norm ||z_b - z_a|| / (b - a)   (labelled per-pass; Dory 2->4 is one observed interval)
  upd_ratio ratio of sums  sum upd_pp(this interval) / sum upd_pp(previous interval) over units having both
  m_b       next-state margin (margin at the interval end b); g = m_b - m_a
grouped by the frozen transition label (rb_common: strict m > 0; CC / CW / WC / WW, ties separate), by trajectory
class (persistent correct / persistent wrong / mixed, common-ID units present at every usable depth) and by start-state
class (low entropy = H_a <= dev-frozen q25 per model x interval: confident_wrong, low_entropy_correct, correct_other,
wrong_other). Raw per-pass loop taps (Q2 `taps`, labelled RAW PASS TAPS, not native depth outputs) give per-pass
update norms inside the deepest native run. Falling motion alone does not establish a fixed point.
Blind = main, dev reported separately; synthetic and natural never pooled.
  PYTHONPATH=src .venv/bin/python src/r3_stats.py [--boot 10000]
Outputs: results/phase_r/rb/r3_{transitions,by_transition,contrasts,trajectories,position_classes,taps}.csv, r3_*.png
"""
import argparse
import collections
import glob
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rb_common as RB  # noqa: E402

METRICS = ("js", "motion", "rel_l2", "upd_pp", "m_a", "m_b", "g", "H_a", "tail")


# ------------------------------------------------------------------------------------------------ loaders (read-only)
_NATIVE_CACHE = {}


def native(m, split):
    if (m, split) not in _NATIVE_CACHE:
        _NATIVE_CACHE[(m, split)] = _native(m, split)
    return [dict(s) for s in _NATIVE_CACHE[(m, split)]]


def _native(m, split):
    """-> list of site dicts (uid, a, b, g, m_a, m_b, js, tail, H_a, base, stratum, synthetic) from Q1 raw rows."""
    try:
        import q2_stats
        S = q2_stats.native_sites(m, split)
    except Exception as e:  # noqa: BLE001  (Q1 not yet produced / import-time dependency missing)
        print(f"[r3] native sites {m} {split} unavailable: {e!r}", flush=True)
        return []
    out = []
    for (u, a, b), s in S.items():
        s = dict(s)
        s["m_b"] = s["m_a"] + s["g"]
        s["split"] = split
        out.append(s)
    return out


def states(m, qout="outputs/phase_q"):
    """-> {(uid, a, b): dict(motion, rel_l2, upd, upd_pp)} and {uid: per-pass raw tap update norms} from Q2 rows."""
    from q_common import unit_id
    rows = []
    for p in sorted(glob.glob(f"{qout}/q2/state_{m}*.jsonl")):
        rows += RB.load_jsonl(p)
    out, taps, seen = {}, {}, set()
    for r in rows:
        if r.get("key") in seen:
            continue
        seen.add(r.get("key"))
        f = f"{qout}/q2/vec/{m}/{r['key']}.npz"
        if not os.path.exists(f):
            continue
        V = np.load(f)
        u = unit_id(r["qid"], r["world"])
        ds = r["depths"]
        for a, b in zip(ds, ds[1:]):
            out[(u, a, b)] = state_pair(V[f"zq_{a}"], V[f"zq_{b}"], a, b)
        last = ds[-1]
        if f"taps_{last}" in V.files:
            T = V[f"taps_{last}"].astype(np.float64)
            taps[u] = dict(depth=last, upd=[float(np.linalg.norm(T[p] - T[p - 1]) / (np.linalg.norm(T[p - 1]) + 1e-30))
                                            for p in range(1, len(T))])
    return out, taps


def state_pair(za, zb, a, b):
    za, zb = np.asarray(za, np.float64), np.asarray(zb, np.float64)
    dz = zb - za
    na, nb, nd = np.linalg.norm(za), np.linalg.norm(zb), np.linalg.norm(dz)
    cos = float(za @ zb / (na * nb + 1e-30))
    return dict(motion=1 - cos, rel_l2=float(nd / (na + 1e-30)), upd=float(nd), upd_pp=float(nd / (b - a)))


def attach(sites, st):
    """join state measures onto native sites; previous-interval per-pass update for the update-norm ratio."""
    by = {(s["uid"], s["a"], s["b"]): s for s in sites}
    for k, s in by.items():
        s.update(st.get(k, {}))
    prev = {}
    for (u, a, b), s in by.items():
        prev[(u, b)] = s
    for (u, a, b), s in by.items():
        p = prev.get((u, a))
        s["upd_pp_prev"] = None if p is None else p.get("upd_pp")
    return sites


def label_sites(sites, m, split, kind):
    """transition label, tie-aware sensitivities, start-state class (dev-frozen entropy q25 per model x interval)."""
    byiv = collections.defaultdict(list)
    for s in sites:
        byiv[(s["a"], s["b"])].append(s)
    for (a, b), L in byiv.items():
        key = f"r3_Hq25|{m}|{kind}|{a}->{b}"
        dev = [s for s in native(m, "dev") if s["a"] == a and s["b"] == b
               and s["synthetic"] == (kind == "synthetic")] if split != "dev" else L
        h_lo, _ = RB.frozen_get(key, lambda: RB.quantile([s["H_a"] for s in dev], 25))
        for s in L:
            s["trans"] = RB.transition(s["m_a"], s["m_b"])
            s["trans_ge0"] = RB.transition(s["m_a"], s["m_b"], "ge0")
            s["trans_q1"] = RB.transition(s["m_a"], s["m_b"], "q1")
            s["pos"] = RB.position_class(s["m_a"], s["H_a"], h_lo)
    # trajectory class on common-ID units (present at every interval)
    ivs = sorted(byiv)
    per_u = collections.defaultdict(dict)
    for s in sites:
        per_u[s["uid"]][(s["a"], s["b"])] = s
    for u, d in per_u.items():
        if len(d) != len(ivs):
            for s in d.values():
                s["traj"] = None
            continue
        ms = [d[ivs[0]]["m_a"]] + [d[iv]["m_b"] for iv in ivs]
        c = RB.trajectory_class(ms)
        for s in d.values():
            s["traj"] = c
    return sites, ivs


# ------------------------------------------------------------------------------------------------ analysis
def analyze(m, split, kind, sites, nb):
    lab0 = dict(model=m, split=split, kind=kind)
    sites, ivs = label_sites(sites, m, split, kind)
    bs = {}
    for s in sites:
        bs[s["base"]] = s["stratum"]
    B = RB.Boot(bs, b=nb)
    T, G, C, TR, P = [], [], [], [], []
    ra = RB.ra_transitions()
    for (a, b) in ivs:
        L = [s for s in sites if s["a"] == a and s["b"] == b]
        lab = dict(lab0, interval=RB.interval_label(a, b), a=a, b=b)
        cnt = collections.Counter(s["trans"] for s in L)
        agree = [ra[(m, s["uid"], a, b)] == s["trans"] for s in L if (m, s["uid"], a, b) in ra]
        T.append(dict(lab, units=len(L), **{k: cnt.get(k, 0) for k in TRANS_ALL},
                      ties=sum(v for k, v in cnt.items() if k and "T" in k),
                      CC_ge0=sum(s["trans_ge0"] == "CC" for s in L), WC_ge0=sum(s["trans_ge0"] == "WC" for s in L),
                      CW_ge0=sum(s["trans_ge0"] == "CW" for s in L), WW_ge0=sum(s["trans_ge0"] == "WW" for s in L),
                      with_state=sum("motion" in s for s in L),
                      ra_checked=len(agree), ra_agree=sum(agree) if agree else None))
        for t in RB.TRANS:
            for mt in METRICS:
                r = B.mean(RB.base_mean(L, mt, filt=lambda s, t=t: s["trans"] == t))
                if r["n"]:
                    G.append(dict(lab, group=t, metric=mt, **r))
            # update-norm ratio (ratio of sums over units with both intervals)
            sel = [s for s in L if s["trans"] == t and s.get("upd_pp") is not None and s.get("upd_pp_prev") is not None]
            if sel:
                r = B.ratio(RB.base_mean(sel, "upd_pp"), RB.base_mean(sel, "upd_pp_prev"))
                G.append(dict(lab, group=t, metric="upd_ratio_sum", **r))
        for mt in ("js", "motion", "rel_l2", "upd_pp", "m_b"):
            for g1, g2 in (("WC", "WW"), ("CW", "CC"), ("WW", "CC")):
                r = B.diff(RB.base_mean(L, mt, filt=lambda s, g=g1: s["trans"] == g),
                           RB.base_mean(L, mt, filt=lambda s, g=g2: s["trans"] == g))
                if r["n"]:
                    C.append(dict(lab, contrast=f"{g1}-{g2}", metric=mt, **r))
        for pc in ("confident_wrong", "low_entropy_correct", "correct_other", "wrong_other"):
            for mt in ("js", "motion", "rel_l2", "upd_pp", "g", "m_b"):
                r = B.mean(RB.base_mean(L, mt, filt=lambda s, pc=pc: s["pos"] == pc))
                if r["n"]:
                    P.append(dict(lab, group=pc, metric=mt, units=sum(s["pos"] == pc for s in L), **r))
        for tc in ("persistent_correct", "persistent_wrong", "mixed"):
            for mt in ("js", "motion", "rel_l2", "upd_pp", "m_a", "m_b", "g"):
                r = B.mean(RB.base_mean(L, mt, filt=lambda s, tc=tc: s.get("traj") == tc))
                if r["n"]:
                    TR.append(dict(lab, group=tc, metric=mt, units=sum(s.get("traj") == tc for s in L), **r))
    # early vs late per-pass motion / JS within transition groups (same draws; unit sets differ -> not paired by unit)
    el = RB.early_late(ivs)
    if el:
        (a1, b1), (a2, b2) = el
        for t in RB.TRANS + ("all",):
            for mt in ("js", "upd_pp", "motion"):
                f1 = lambda s, t=t: s["a"] == a1 and s["b"] == b1 and (t == "all" or s["trans"] == t)  # noqa: E731
                f2 = lambda s, t=t: s["a"] == a2 and s["b"] == b2 and (t == "all" or s["trans"] == t)  # noqa: E731
                v1, v2 = RB.base_mean(sites, mt, filt=f1), RB.base_mean(sites, mt, filt=f2)
                r = B.diff(v2, v1)
                if r["n"]:
                    C.append(dict(lab0, interval=f"late {a2}->{b2} minus early {a1}->{b1}", a=a2, b=b2,
                                  contrast=f"late-early|{t}", metric=mt, **r))
    return T, G, C, TR, P, sites


TRANS_ALL = ("CC", "CW", "WC", "WW")


def taps_table(m, taps, sites_by_uid):
    rows = []
    for tc in ("persistent_correct", "persistent_wrong", "mixed", "all"):
        L = [t for u, t in taps.items() if tc == "all" or sites_by_uid.get(u) == tc]
        if not L:
            continue
        D = L[0]["depth"]
        for p in range(len(L[0]["upd"])):
            v = [t["upd"][p] for t in L if len(t["upd"]) > p]
            rows.append(dict(model=m, group=tc, raw_tap_depth=D, pass_from=p + 1, pass_to=p + 2, units=len(v),
                             mean_rel_update=RB.r5(np.mean(v)), median_rel_update=RB.r5(np.median(v)),
                             label="RAW PASS TAPS inside the native depth-%d run (not native depth outputs)" % D))
    return rows


def plot(G, TR, path):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:  # noqa: BLE001
        return
    sel = [r for r in TR if r["split"] == "blind" and r["kind"] == "synthetic"]
    if not sel:
        return
    models = sorted({r["model"] for r in sel})
    mts = ("js", "upd_pp", "m_b")
    fig, ax = plt.subplots(len(models), len(mts), figsize=(4 * len(mts), 3 * len(models)), squeeze=False)
    for i, m in enumerate(models):
        for j, mt in enumerate(mts):
            for tc, c in (("persistent_correct", "#1f77b4"), ("persistent_wrong", "#d62728"), ("mixed", "#7f7f7f")):
                R = sorted([r for r in sel if r["model"] == m and r["metric"] == mt and r["group"] == tc], key=lambda r: r["b"])
                if not R:
                    continue
                x = [r["b"] for r in R]
                ax[i][j].errorbar(x, [r["estimate"] for r in R],
                                  yerr=[[r["estimate"] - (r["lo"] if r["lo"] is not None else r["estimate"]) for r in R],
                                        [(r["hi"] if r["hi"] is not None else r["estimate"]) - r["estimate"] for r in R]],
                                  marker="o", color=c, label=tc, capsize=2)
            ax[i][j].set_title(f"{m}: {mt} (interval end depth)")
            ax[i][j].set_xlabel("interval end b")
    ax[0][0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=RB.NB)
    a = ap.parse_args(argv)
    T, G, C, TR, P, TP, cov = [], [], [], [], [], [], []
    for m in RB.MODELS:
        st, taps = states(m) if m != "tml" else ({}, {})
        for split in ("blind", "dev"):
            S = native(m, split)
            for kind in ("synthetic", "natural"):
                sites = [dict(s) for s in S if s["synthetic"] == (kind == "synthetic")]
                cov.append(dict(analysis="R3", model=m, split=split, kind=kind, sites=len(sites),
                                with_state=sum(1 for s in sites if (s["uid"], s["a"], s["b"]) in st)))
                if not sites:
                    continue
                attach(sites, st)
                t, g, c, tr, p, lab = analyze(m, split, kind, sites, a.boot)
                T += t
                G += g
                C += c
                TR += tr
                P += p
                if split == "blind" and kind == "synthetic" and taps:
                    TP += taps_table(m, taps, {s["uid"]: s.get("traj") for s in lab})
    note = "unavailable: no Q1 rows yet (outputs/phase_q/q1/q1_*.jsonl); R3 binds automatically when Q1 lands"
    RB.wcsv(f"{RB.RRB}/r3_transitions.csv", T, note)
    RB.wcsv(f"{RB.RRB}/r3_by_transition.csv", G, note)
    RB.wcsv(f"{RB.RRB}/r3_contrasts.csv", C, note)
    RB.wcsv(f"{RB.RRB}/r3_trajectories.csv", TR, note)
    RB.wcsv(f"{RB.RRB}/r3_position_classes.csv", P, note)
    RB.wcsv(f"{RB.RRB}/r3_taps.csv", TP, "unavailable: no Q2 state rows with raw pass taps yet (outputs/phase_q/q2)")
    RB.wcsv(f"{RB.RRB}/r3_coverage.csv", cov)
    plot(G, TR, f"{RB.RRB}/r3_trajectories.png")
    print(f"[r3] sites {sum(c['sites'] for c in cov)} rows G={len(G)} C={len(C)}", flush=True)
    return dict(T=T, G=G, C=C, TR=TR, P=P, cov=cov)


if __name__ == "__main__":
    main()
