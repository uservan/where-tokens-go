"""Phase Q lane QB, Q4: link the induced pre-mention margin change to later behaviour (analysis frozen before outcomes).

Inputs (private): lane PC's P5 continuation records (identical arms, suffixes, seeds 16101/16102, T .6, top-p .95,
2048 cap, persistent edited cache, native cue-free generation) plus lane QB's own runs for missing cases
(outputs/phase_q/q4/*.jsonl, same schema). Every record is normalized by `norm()` to:
  unit (qid[#world]), base, stratum, model, arm in ARMS, seed, n_tokens, finished, correct (final), correct_at {512,
  1024, 2048}, first_step (immediate correct next step by the solver: 1 / 0 / None when no step was produced),
  repeat (explicit recalculation / repeated work: 0/1), margin (pre-mention margin under the arm, scored on a separate
  cache copy, never sent into generation).
Measures per record: success@B, cost = tokens to correct finish with failures charged CAP, first_step, repeat; per
unit x arm x seed; seeds averaged within unit, worlds averaged within base, strata equally weighted (i_boot.Joint).
Direct effects (reported separately from the association): arm - native for every measure; relevant - matched
irrelevant; uncensored length on matched successes (units where both arms succeed on the same seed).
Association (not mediation): on each independent seed s separately, tie-aware Spearman across units within each
edited arm (then averaged over arms) between the margin drop (native - arm margin) and the extra cost (cost_arm,s - cost_native,s); plus the pooled
two-seed estimate; base-cluster bootstrap 10,000 / seed 417 for every CI and p.
  PYTHONPATH=src .venv/bin/python src/q4_stats.py
"""
import collections
import glob
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import q3_core as C  # noqa: E402
from i_boot import Joint, add_bh, summarize  # noqa: E402

ARMS = ("native", "rollback_all", "relevant", "irrelevant")
# P5 arm names -> Q4 arm names (PC's schema; unknown names are kept as-is and reported)
ARM_ALIAS = {"native": "native", "global_k1": "rollback_all", "k1": "rollback_all", "global": "rollback_all",
             "dependency": "relevant", "dep": "relevant", "relevant": "relevant", "control": "irrelevant",
             "matched_control": "irrelevant", "ctrl": "irrelevant", "irrelevant": "irrelevant"}
SEEDS = (16101, 16102)
CAP = 2048
BUDGETS = (512, 1024, 2048)
P5_GLOB = "outputs/phase_p/p5/*.jsonl"


def norm(r):
    """P5 / Q4 record -> internal dict (None if it is not a continuation record). P5 fields: n, correct_512/1024/2048,
    cost_2048, recalc, label; Q4 fields: margin, first_step."""
    arm = ARM_ALIAS.get(str(r.get("arm")), r.get("arm"))
    if arm is None or r.get("seed") is None or r.get("eligible") is False:
        return None
    n = r.get("n_tokens", r.get("n", r.get("len")))
    ok = r.get("correct", r.get("success", r.get("correct_2048")))
    cat = r.get("correct_at") or {B: r[f"correct_{B}"] for B in BUDGETS if f"correct_{B}" in r}
    if not cat and ok is not None and n is not None:
        cat = {B: bool(ok) and int(n) <= B for B in BUDGETS}
    cat = {int(k): bool(v) for k, v in cat.items()}
    u = r.get("unit") or r.get("uid") or (r["qid"] if r.get("world") in (None, "A") else f"{r['qid']}#{r['world']}")
    rep = r.get("repeat", r.get("recalc"))
    return dict(unit=u, base=r.get("base") or r.get("qid"), stratum=r.get("stratum") or r.get("dataset"),
                model=r.get("model"), arm=arm, seed=int(r["seed"]), n_tokens=None if n is None else int(n),
                correct=None if ok is None else bool(ok), correct_at=cat, first_step=r.get("first_step"),
                repeat=None if rep is None else float(rep), margin=r.get("margin"), kind=r.get("kind", "natural"))


def merge(a, b):
    """field-wise merge of two normalized records of the same (unit, arm, seed): non-None values win."""
    o = dict(a)
    for k, v in b.items():
        if v is not None and v != {} and (o.get(k) is None or o.get(k) == {}):
            o[k] = v
    return o


def cost(x):
    if x["correct"] is None or x["n_tokens"] is None:
        return None
    return min(x["n_tokens"], CAP) if x["correct"] and x["n_tokens"] <= CAP else CAP


def load(m, kind=None):
    """P5 blind records (lane PC) merged with lane QB's Q4 records by (unit, arm, seed)."""
    by = {}
    for p in sorted(glob.glob(P5_GLOB)) + sorted(glob.glob(f"{C.OUT4}/q4_*.jsonl")):
        if "_pilot" in p or "_dev" in p:
            continue
        for r in C.load_jsonl(p):
            if r.get("split") not in (None, "blind"):
                continue
            x = norm(r)
            if x and x["model"] == m and (kind is None or x["kind"] == kind):
                k = (x["unit"], x["arm"], x["seed"])
                by[k] = merge(by[k], x) if k in by else x
    return list(by.values())


def _rank(v):
    """average ranks (ties share the mean rank)."""
    v = np.asarray(v, float)
    o = np.argsort(v, kind="mergesort")
    rk = np.empty(len(v))
    i = 0
    while i < len(v):
        j = i
        while j + 1 < len(v) and v[o[j + 1]] == v[o[i]]:
            j += 1
        rk[o[i:j + 1]] = (i + j) / 2.0
        i = j + 1
    return rk


def spearman(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if len(x) < 3:
        return None
    a, b = _rank(x), _rank(y)
    if a.std() == 0 or b.std() == 0:
        return None
    return float(np.corrcoef(a, b)[0, 1])


def per_unit(rows):
    """-> {(unit, arm, seed): record} (last record wins on duplicate keys)."""
    return {(x["unit"], x["arm"], x["seed"]): x for x in rows}


def effects(rows, nboot=10000):
    """direct arm effects vs native, relevant - irrelevant, matched-success length. -> list of result rows."""
    if not rows:
        return []
    m = rows[0]["model"]
    P = per_unit(rows)
    units = sorted({x["unit"] for x in rows})
    base_of = {x["unit"]: x["base"] for x in rows}
    strat_of = {x["base"]: x["stratum"] for x in rows}

    def meas(x):
        o = {f"succ@{B}": float(x["correct_at"].get(B, False)) if x["correct"] is not None else None for B in BUDGETS}
        o["cost"] = cost(x)
        o["first_step"] = None if x["first_step"] is None else float(x["first_step"])
        o["repeat"] = None if x["repeat"] is None else float(x["repeat"])
        o["margin"] = x["margin"]
        return o

    def base_mean(vals_by_unit):
        by = collections.defaultdict(list)
        for u, v in vals_by_unit.items():
            if v is not None and np.isfinite(v):
                by[base_of[u]].append(v)
        return {b: float(np.mean(v)) for b, v in by.items()}

    bases = sorted(strat_of)
    J = Joint(bases, lambda b: strat_of[b], lambda b: b, b=nboot)
    out = []
    names = [f"succ@{B}" for B in BUDGETS] + ["cost", "first_step", "repeat", "margin"]
    contrasts = [(a, "native") for a in ARMS[1:]] + [("relevant", "irrelevant")]
    for arm in ARMS:
        for nm in names:
            vu = {}
            for u in units:
                v = [meas(P[(u, arm, s)])[nm] for s in SEEDS if (u, arm, s) in P]
                v = [x for x in v if x is not None]
                vu[u] = float(np.mean(v)) if v else None
            pt, bs, n, _ = J.stat(base_mean(vu))
            if n:
                lo, hi, p = summarize(pt, bs)
                out.append(dict(model=m, contrast=f"level:{arm}", measure=nm, n=n, estimate=pt, lo=lo, hi=hi, p=None))
    for a, b in contrasts:
        for nm in names:
            vu = {}
            for u in units:
                d = []
                for s in SEEDS:
                    if (u, a, s) in P and (u, b, s) in P:
                        x, y = meas(P[(u, a, s)])[nm], meas(P[(u, b, s)])[nm]
                        if x is not None and y is not None:
                            d.append(x - y)
                vu[u] = float(np.mean(d)) if d else None
            pt, bs, n, _ = J.stat(base_mean(vu))
            if n:
                lo, hi, p = summarize(pt, bs)
                out.append(dict(model=m, contrast=f"{a}-{b}", measure=nm, n=n, estimate=pt, lo=lo, hi=hi, p=p))
        # uncensored length on matched successes (same unit and seed, both correct within CAP)
        vu = {}
        for u in units:
            d = [P[(u, a, s)]["n_tokens"] - P[(u, b, s)]["n_tokens"] for s in SEEDS
                 if (u, a, s) in P and (u, b, s) in P and P[(u, a, s)]["correct"] and P[(u, b, s)]["correct"]
                 and P[(u, a, s)]["n_tokens"] <= CAP and P[(u, b, s)]["n_tokens"] <= CAP]
            vu[u] = float(np.mean(d)) if d else None
        pt, bs, n, _ = J.stat(base_mean(vu))
        if n:
            lo, hi, p = summarize(pt, bs)
            out.append(dict(model=m, contrast=f"{a}-{b}", measure="len_matched_success", n=n, estimate=pt, lo=lo,
                            hi=hi, p=p))
    return out


def association(rows, nboot=10000, seed=417):
    """Spearman(margin drop, extra cost) across units WITHIN each edited arm (arm-level differences are direct effects,
    reported by effects(); pooling arms would confound the association with them), averaged over edited arms with equal
    weight; per independent seed and pooled over both seeds; base-cluster bootstrap (same draws for every arm)."""
    if not rows:
        return []
    m = rows[0]["model"]
    P = per_unit(rows)
    units = sorted({x["unit"] for x in rows})
    base_of = {x["unit"]: x["base"] for x in rows}
    pts = collections.defaultdict(list)   # (seed, arm) -> list of (base, drop, extra)
    for u in units:
        for arm in ARMS[1:]:
            for s in SEEDS:
                if (u, arm, s) not in P or (u, "native", s) not in P:
                    continue
                xa, xn = P[(u, arm, s)], P[(u, "native", s)]
                if xa["margin"] is None or xn["margin"] is None or cost(xa) is None or cost(xn) is None:
                    continue
                pts[(s, arm)].append((base_of[u], xn["margin"] - xa["margin"], cost(xa) - cost(xn)))
    bases = sorted({t[0] for v in pts.values() for t in v})
    rng = np.random.default_rng(seed)
    draws = [rng.integers(0, len(bases), len(bases)) for _ in range(nboot)] if bases else []
    bix = {b: i for i, b in enumerate(bases)}

    def stat(sel, w=None):
        vals = []
        for arm in ARMS[1:]:
            xs, ys = [], []
            for s in sel:
                for b, x, y in pts.get((s, arm), []):
                    k = 1 if w is None else int(w[bix[b]])
                    xs += [x] * k
                    ys += [y] * k
            r = spearman(xs, ys)
            if r is not None:
                vals.append(r)
        return float(np.mean(vals)) if vals else None

    out = []
    for lab, sel in [(f"seed={s}", [s]) for s in SEEDS] + [("pooled", list(SEEDS))]:
        n = len({t[0] for s in sel for arm in ARMS[1:] for t in pts.get((s, arm), [])})
        pt = stat(sel)
        row = dict(model=m, contrast="assoc", measure=f"spearman_drop_vs_extra_cost {lab}", n=n, estimate=pt,
                   lo=None, hi=None, p=None)
        if pt is not None:
            bs = []
            for d in draws:
                w = np.bincount(d, minlength=len(bases))
                v = stat(sel, w)
                bs.append(np.nan if v is None else v)
            row["lo"], row["hi"], row["p"] = summarize(pt, np.array(bs))
        out.append(row)
    return out


def main():
    import q3_stats as S3
    res = []
    for m in C.MODELS:
        for kind in ("synthetic", "natural"):          # kept separate (natural = exploratory transfer)
            rows = load(m, kind)
            for r in effects(rows) + association(rows):
                res.append(dict(r, kind=kind))
    add_bh(res)
    S3.write_csv(f"{C.RES}/q4/effects.csv", res, ["model", "kind", "contrast", "measure", "n", "estimate", "lo", "hi", "p", "q_bh"])
    plot(res, f"{C.RES}/q4/cost_effects.png")
    print(f"[q4_stats] {len(res)} rows")
    return res


def plot(res, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ms = [m for m in C.MODELS if any(r["model"] == m and r["measure"] == "cost" for r in res)]
    if not ms:
        return
    fig, axes = plt.subplots(1, len(ms), figsize=(4.2 * len(ms), 3.2), squeeze=False)
    for ax, m in zip(axes[0], ms):
        rs = [r for r in res if r["model"] == m and r["measure"] == "cost" and "-" in r["contrast"]]
        y = np.arange(len(rs))
        ax.errorbar([r["estimate"] for r in rs], y, xerr=[[r["estimate"] - r["lo"] for r in rs],
                    [r["hi"] - r["estimate"] for r in rs]], fmt="o", color="#4C72B0", capsize=2)
        ax.set_yticks(y, [r["contrast"] for r in rs])
        ax.axvline(0, color="k", lw=.6)
        ax.set_title(m)
        ax.set_xlabel(f"failure-penalized cost difference (tokens, cap {CAP})")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
