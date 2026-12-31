"""N0 helpers: weighted cluster-bootstrap combinations, leave-one-out estimates, domains, small pure functions.

All estimates reuse one i_boot.Joint draw matrix (10,000 draws, seed 417, clusters resampled within dataset), so
per-dataset, leave-one-dataset-out (LODO), leave-one-domain-out (LODomain) and domain-weighted estimates resample
jointly. Equal dataset weight within domain, then equal domain weight (plan: statistical lock). Synthetic families are
never pooled with natural datasets.
"""
import collections
import json

import numpy as np

from i_boot import holm, summarize

DOMAIN = {
    "arlsat": "logic", "bbh_ld": "logic", "logiqa": "logic", "logiqa2": "logic", "reclor": "logic",
    "aime": "math", "gsm8k": "math", "math500": "math", "minerva": "math", "olympiad": "math", "svamp": "math",
    "arc": "science", "gpqa": "science", "obqa": "science", "mmlupro": "general",
}


def domain_of(d):
    if d is None:
        return "?"
    if str(d).startswith(("h2_", "syn:", "m7s")) or d in ("bool", "modaff", "pointer", "swap"):
        return "synthetic"
    return DOMAIN.get(d, "other")


def per_ds(J, values):
    """{dataset: (point, bootstrap array, n)} within-dataset means on the shared draws (missing values dropped)."""
    v = np.full(len(J.units), np.nan)
    for u, x in values.items():
        if u in J.ix and x is not None:
            try:
                v[J.ix[u]] = float(x)
            except (TypeError, ValueError):
                pass
    ok = np.isfinite(v)
    out = {}
    for d in J.dsets:
        m = J.dsmask[d] & ok
        if m.sum() == 0:
            continue
        w = J.W[:, m]
        s = w.sum(1)
        bs = np.where(s > 0, (w * v[m]).sum(1) / np.maximum(s, 1e-9), np.nan)
        out[d] = (float(v[m].mean()), bs, int(m.sum()))
    return out


def combine(per, weight=None, keep=None):
    """weighted mean over datasets of per_ds output. weight: dataset -> weight (default equal); keep: datasets used.
    Per draw, datasets with an undefined bootstrap mean are dropped and weights renormalized."""
    ds = [d for d in per if (keep is None or d in keep)]
    if not ds:
        return None, None, 0, {}
    w = np.array([1.0 if weight is None else float(weight(d) if callable(weight) else weight.get(d, 0.0)) for d in ds])
    if w.sum() <= 0:
        return None, None, 0, {}
    w = w / w.sum()
    pt = float(sum(wi * per[d][0] for wi, d in zip(w, ds)))
    B = np.vstack([per[d][1] for d in ds])
    M = np.isfinite(B)
    num = np.where(M, B, 0.0) * w[:, None]
    den = (M * w[:, None]).sum(0)
    bs = np.where(den > 0, num.sum(0) / np.maximum(den, 1e-12), np.nan)
    return pt, bs, int(sum(per[d][2] for d in ds)), {d: per[d][2] for d in ds}


def domain_weight(datasets):
    """equal dataset weight within domain, then equal domain weight."""
    by = collections.Counter(domain_of(d) for d in datasets)
    nd = len(by)
    return {d: 1.0 / (nd * by[domain_of(d)]) for d in datasets}


def brow(label, pt, bs, n, nds=None):
    lo, hi, p = summarize(pt, bs) if pt is not None else (None, None, None)
    if bs is not None and pt is not None and np.nanstd(bs) == 0:
        lo = hi = p = None
    r = dict(label, n=n, estimate=None if pt is None else round(pt, 5), lo=None if lo is None else round(lo, 5),
             hi=None if hi is None else round(hi, 5), p=None if p is None else round(p, 5))
    if nds:
        r["n_by_set"] = ";".join(f"{k}:{v}" for k, v in sorted(nds.items()))
    return r


def loo_rows(J, values, label, weight_mode="dataset"):
    """overall, per-dataset, LODO, LODomain (natural only when >1 domain) rows for one per-unit value dict.
    Also flags the dominant set (largest |weighted contribution| to the overall estimate)."""
    per = per_ds(J, values)
    if not per:
        return []
    ds = sorted(per)
    wfun = domain_weight(ds) if weight_mode == "domain" else {d: 1.0 / len(ds) for d in ds}
    rows = []
    pt, bs, n, nds = combine(per, wfun)
    rows.append(brow(dict(label, view="overall", left_out="", weighting=weight_mode), pt, bs, n, nds))
    contrib = {d: wfun[d] * per[d][0] for d in ds}
    dom = max(ds, key=lambda d: abs(contrib[d])) if len(ds) > 1 else None
    for d in ds:
        p1, b1, n1 = per[d]
        rows.append(brow(dict(label, view="by_set", left_out="", set=d, domain=domain_of(d), weighting="within set",
                              contribution=round(contrib[d], 5), dominant=d == dom), p1, b1, n1))
    if len(ds) > 1:
        for d in ds:
            keep = [x for x in ds if x != d]
            wk = domain_weight(keep) if weight_mode == "domain" else None
            p2, b2, n2, nd2 = combine(per, wk, keep)
            rows.append(brow(dict(label, view="LODO", left_out=d, domain=domain_of(d), weighting=weight_mode,
                                  dominant=d == dom), p2, b2, n2, nd2))
    doms = sorted({domain_of(d) for d in ds})
    if len(doms) > 1:
        for dm in doms:
            keep = [x for x in ds if domain_of(x) != dm]
            p3, b3, n3, nd3 = combine(per, domain_weight(keep), keep)
            rows.append(brow(dict(label, view="LODomain", left_out=dm, weighting="domain"), p3, b3, n3, nd3))
    return rows


def fp_cost(correct, finished, n, cap):
    """failure-penalized cost: a correct finish within the cap costs its length; anything else costs the cap."""
    return n if (correct and finished and n <= cap) else cap


def remap_label(pred, perm):
    """map a predicted option letter under a shuffled order back to the canonical letter. perm[i] = canonical index
    shown at displayed position i. None / unknown letters stay None (invalid, never counted correct)."""
    L = "ABCDEFGHIJ"
    if pred is None or len(pred) != 1 or pred.upper() not in L[:len(perm)]:
        return None
    return L[perm[L.index(pred.upper())]]


def holm_with_unavailable(rows):
    """rows: dicts with p and status; non-available rows count p = 1 for the adjustment only."""
    ps = [r["p"] if (r.get("p") is not None and r.get("status") == "available") else 1.0 for r in rows]
    return holm(ps)


def unique_keys(path):
    """resume dedup: unique 'key' values of a jsonl, ignoring partial (walltime-killed) lines."""
    seen = set()
    try:
        fh = open(path, errors="replace")
    except OSError:
        return seen
    for l in fh:
        try:
            k = json.loads(l).get("key")
        except (json.JSONDecodeError, AttributeError):
            continue
        if k:
            seen.add(k)
    return seen


def kappa(a, b):
    """Cohen's kappa for two boolean lists (None if undefined)."""
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    if len(a) == 0:
        return None
    po = float((a == b).mean())
    pe = float(a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean()))
    return None if pe >= 1 else round((po - pe) / (1 - pe), 4)
