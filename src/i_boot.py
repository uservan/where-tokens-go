"""Phase I clustered bootstrap shared by every lane.

Unit = base question (seeds, then orders, averaged within it before this module sees it). Clusters = passages (shared
context) or the question itself, resampled within dataset. One draw matrix W (b x units, counts) is built once per
analysis and reused for every cut / arm / contrast, so all estimates resample jointly. Estimate = equal-weight mean over
datasets of the within-dataset mean (units with a missing value are dropped from that statistic only; their cluster
weights are renormalized within the dataset). 10,000 draws, seed 417, centered two-sided plus-one p.
"""
import collections

import numpy as np

B, SEED = 10000, 417


class Joint:
    def __init__(self, units, ds_of, cluster_of, b=B, seed=SEED):
        """units: list of unit ids; ds_of / cluster_of: unit -> dataset / cluster id."""
        self.units = list(units)
        self.ix = {u: i for i, u in enumerate(self.units)}
        self.ds = [ds_of(u) for u in self.units]
        self.dsets = sorted(set(self.ds))
        rng = np.random.default_rng(seed)
        n = len(self.units)
        self.W = np.zeros((b, n), dtype=np.float32)
        self.b = b
        self.dsmask = {d: np.array([x == d for x in self.ds]) for d in self.dsets}
        for d in self.dsets:
            members = [i for i in range(n) if self.ds[i] == d]
            cl = collections.defaultdict(list)
            for i in members:
                cl[cluster_of(self.units[i])].append(i)
            keys = sorted(cl, key=str)
            draw = rng.integers(0, len(keys), size=(b, len(keys)))
            cnt = np.zeros((b, len(keys)), dtype=np.float32)
            for j in range(len(keys)):
                cnt[:, j] = (draw == j).sum(1)
            for j, k in enumerate(keys):
                for i in cl[k]:
                    self.W[:, i] = cnt[:, j]

    def stat(self, values, datasets=None):
        """values: dict unit -> float (missing/None/nan dropped). -> (point, bootstrap array, n units, per-dataset n)."""
        v = np.full(len(self.units), np.nan)
        for u, x in values.items():
            if u in self.ix and x is not None:
                v[self.ix[u]] = float(x)
        ok = np.isfinite(v)
        pts, bss, nds = [], [], {}
        for d in (datasets or self.dsets):
            m = self.dsmask[d] & ok
            if m.sum() == 0:
                continue
            nds[d] = int(m.sum())
            pts.append(v[m].mean())
            w = self.W[:, m]
            s = w.sum(1)
            bs = np.where(s > 0, (w * v[m]).sum(1) / np.maximum(s, 1e-9), np.nan)
            bss.append(bs)
        if not pts:
            return None, None, 0, {}
        bs = np.nanmean(np.vstack(bss), 0)
        return float(np.mean(pts)), bs, int(sum(nds.values())), nds


NUM_FLOOR = 1e-8


def summarize(point, bs, level=.95):
    if point is None:
        return None, None, None
    a = (1 - level) / 2
    lo, hi = np.nanpercentile(bs, [100 * a, 100 * (1 - a)])
    p = (1 + np.sum(np.abs(bs - point) >= abs(point))) / (np.sum(np.isfinite(bs)) + 1)
    if abs(point) < NUM_FLOOR:  # float round-off (e.g. JS ~1e-11 for an exact identity patch) is not an effect
        p = 1.0
    return float(lo), float(hi), float(p)


def row(label, point, bs, n, nds=None, level=.95):
    lo, hi, p = summarize(point, bs, level)
    r = dict(label, n=n, estimate=None if point is None else round(point, 5), lo=None if lo is None else round(lo, 5),
             hi=None if hi is None else round(hi, 5), p=None if p is None else round(p, 5))
    if nds:
        r["n_by_dataset"] = ";".join(f"{k}:{v}" for k, v in sorted(nds.items()))
    return r


def holm(ps):
    m, order = len(ps), sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * m, 0.0
    for k, i in enumerate(order):
        run = max(run, min(1.0, (m - k) * ps[i]))
        adj[i] = run
    return adj


def bh(ps):
    ps = np.asarray(ps, float)
    n = len(ps)
    if n == 0:
        return []
    o = np.argsort(ps)
    q = np.empty(n)
    prev = 1.0
    for i in range(n - 1, -1, -1):
        prev = min(prev, ps[o[i]] * n / (i + 1))
        q[o[i]] = prev
    return list(q)


def add_bh(rows, key="p"):
    idx = [i for i, r in enumerate(rows) if r.get(key) is not None]
    for i, q in zip(idx, bh([rows[i][key] for i in idx])):
        rows[i]["q_bh"] = round(float(q), 5)
    return rows
