"""Phase Q shared statistics helpers (lane QA; lane QB may import read-only).

Bootstrap = src/i_boot.Joint: unit = base problem (worlds and seeds averaged within it first), dataset = stratum
(synthetic family x length, natural dataset; equal weight per stratum), cluster = base; 10,000 draws, seed 417,
centered plus-one two-sided p (NUM_FLOOR -> p = 1). Natural and synthetic are never pooled.
"""
import collections
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i_boot import Joint, row  # noqa: E402


def base_mean(per_unit, base_of):
    """{uid: value} -> {base: mean over its units (worlds)}; None / nan dropped."""
    acc = collections.defaultdict(list)
    for u, v in per_unit.items():
        if v is None or (isinstance(v, float) and not math.isfinite(v)):
            continue
        acc[base_of[u]].append(float(v))
    return {b: float(np.mean(v)) for b, v in acc.items() if v}


class Boot:
    """one joint draw matrix per (model, kind) analysis set; every statistic reuses it (paired resampling)."""

    def __init__(self, bases, stratum_of_base, b=10000, seed=417):
        self.J = Joint(sorted(bases), lambda u: stratum_of_base[u], lambda u: u, b=b, seed=seed)

    def row(self, label, values):
        pt, bs, n, nds = self.J.stat(values)
        if pt is None:
            return dict(label, n=0, estimate=None, lo=None, hi=None, p=None)
        return row(label, pt, bs, n, nds)


def avg_rank(x):
    """average ranks (ties share the mean rank)."""
    x = np.asarray(x, float)
    o = np.argsort(x, kind="mergesort")
    r = np.empty(len(x))
    xs = x[o]
    i = 0
    while i < len(x):
        j = i
        while j + 1 < len(x) and xs[j + 1] == xs[i]:
            j += 1
        r[o[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(x, y):
    """tie-aware Spearman (Pearson on average ranks); None if < 3 points or a constant vector."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if len(x) < 3:
        return None
    rx, ry = avg_rank(x), avg_rank(y)
    if rx.std() == 0 or ry.std() == 0:
        return None
    return float(np.corrcoef(rx, ry)[0, 1])


def js_bucketed(a, b):
    """Jensen-Shannon divergence (nats) between two top-k next-token lists [(id, lp)] after coarse-graining to their
    common support plus one 'other' bucket (exact when both tails vanish; otherwise a lower bound of the true JS by the
    data-processing inequality). -> (js, other_a, other_b)."""
    pa = {int(t): math.exp(x) for t, x in a}
    pb = {int(t): math.exp(x) for t, x in b}
    common = set(pa) & set(pb)
    va = [pa[t] for t in common]
    vb = [pb[t] for t in common]
    oa, ob = max(0.0, 1 - sum(va)), max(0.0, 1 - sum(vb))
    va.append(oa)
    vb.append(ob)
    js = 0.0
    for p, q in zip(va, vb):
        mm = (p + q) / 2
        if p > 0:
            js += .5 * p * math.log(p / mm)
        if q > 0:
            js += .5 * q * math.log(q / mm)
    return max(0.0, js), oa, ob


def sigmoid(x):
    return 1 / (1 + math.exp(-x)) if x > -700 else 0.0
