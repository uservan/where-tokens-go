"""Phase R common definitions (lane RA): frozen endpoint conventions, transition tables, correction / regression
rates, the net-gain identity, the symmetric midpoint decomposition, per-pass slopes, exact-prefix checks, duplicate
shard prevention and a ratio-aware wrapper over the shared Phase I cluster bootstrap (src/i_boot.py).

Pure helpers are unit-tested in tests/test_r_common.py. Definitions here are frozen by
results/phase_r/manifest/definitions.json (written by src/r_manifest.py, committed before new contrasts are inspected).

Conventions (plan docs/phase-r-diminishing-returns.md R1-R2):
  * correct-candidate-wins on the identical pre-mention prefix: m = log p(value+term) - log p(foil+term);
    primary 'strict': correct iff m > TIE_EPS, tie iff |m| <= TIE_EPS (ties count as not correct, reported);
    'exclude': units with a tie at either depth of a pair are dropped; 'q1': Q1's own convention (m > 0, no band);
    'half': O2 win-rate convention (ties count one half).
  * transition table for an adjacent native pair a->b over units: CC, CW, WC, WW (fractions; worlds / seeds averaged
    within problem first). e = P(W at a); c = P(WC)/P(W) (conditional correction); r = P(CW)/P(C) (regression);
    g = e*c - (1-e)*r == P(WC) - P(CW) == acc_b - acc_a; undefined rates (zero denominators) are missing (NaN).
  * stratum-equal weighting: every rate is a ratio of stratum-equal-weighted means (family x length or dataset), so the
    identity g = e*c - (1-e)*r holds exactly at the weighted level too.
  * midpoint decomposition of Dg = g2 - g1: Dg = De*(cbar + rbar) + ebar*Dc - (1 - ebar)*Dr, bars = arithmetic
    midpoints of the two intervals (exact).
  * per-added-pass slope = g / (b - a), labelled; irregular intervals (b - a > 1, e.g. Dory 2->4) are decomposed on
    raw g only.
"""
import hashlib
import json
import math
import os

import numpy as np

OUT = "outputs/phase_r"
RES = "results/phase_r"
MAN_R = f"{RES}/manifest"
CACHE = f"{OUT}/cache"
LOG = "outputs/phase_i/logs/i.log"
TIE_EPS = 1e-8
B, SEED = 10000, 417
# native depths per model (plan: TML 1-5 only where native validated; Dory 1/2/4, never 3; Ouro 1-4, 2-4 sensitivity)
DEPTHS = {"tml": (1, 2, 3, 4, 5), "dory": (1, 2, 4), "ouro": (1, 2, 3, 4)}
N_VALIDATED = {"tml": (1, 3, 5), "dory": (1, 2, 4), "ouro": (1, 2, 3, 4)}
RULES = ("strict", "exclude", "q1", "half")
CONSTANTS = dict(TIE_EPS=TIE_EPS, B=B, SEED=SEED, DEPTHS=DEPTHS, N_VALIDATED=N_VALIDATED, RULES=RULES)


# ------------------------------------------------------------------ endpoint conventions
def is_tie(m, eps=TIE_EPS):
    return m is not None and abs(m) <= eps


def classify(m, rule="strict", eps=TIE_EPS):
    """margin -> correctness indicator under a frozen rule (None if m is None). 'exclude' classifies like 'strict';
    the caller drops pairs with ties (pair_ok)."""
    if m is None or (isinstance(m, float) and math.isnan(m)):
        return None
    if rule in ("strict", "exclude"):
        return 1.0 if m > eps else 0.0
    if rule == "q1":
        return 1.0 if m > 0 else 0.0
    if rule == "half":
        return .5 if abs(m) <= eps else (1.0 if m > 0 else 0.0)
    raise ValueError(rule)


def pair_ok(ma, mb, rule):
    return not (rule == "exclude" and (is_tie(ma) or is_tie(mb)))


# ------------------------------------------------------------------ transition tables and rates
def unit_transitions(ya, yb):
    """per-unit CC/CW/WC/WW for one pairing of correctness indicators in [0, 1] (fractional allowed for 'half')."""
    return dict(CC=ya * yb, CW=ya * (1 - yb), WC=(1 - ya) * yb, WW=(1 - ya) * (1 - yb))


def avg_transitions(pairs):
    """pairs: list of (ya, yb) pairings for one unit (seeds, worlds) -> averaged CC/CW/WC/WW, or None if empty."""
    pairs = [(a, b) for a, b in pairs if a is not None and b is not None]
    if not pairs:
        return None
    t = [unit_transitions(a, b) for a, b in pairs]
    return {k: float(np.mean([x[k] for x in t])) for k in ("CC", "CW", "WC", "WW")}


def safe_div(a, b, eps=1e-12):
    """a / b with missing (NaN) for a zero (or negative) denominator; works on scalars and numpy arrays."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.where(b > eps, a / np.where(b > eps, b, 1.0), np.nan)
    return float(out) if out.ndim == 0 else out


def rates(P):
    """P: dict CC/CW/WC/WW (means; scalars or equal-length arrays) -> acc_a, acc_b, dacc, churn, e, c, r, g, g_err."""
    CC, CW, WC, WW = (np.asarray(P[k], float) for k in ("CC", "CW", "WC", "WW"))
    tot = CC + CW + WC + WW
    e = safe_div(WC + WW, tot)
    c = safe_div(WC, WC + WW)
    r = safe_div(CW, CC + CW)
    acc_a, acc_b = safe_div(CC + CW, tot), safe_div(CC + WC, tot)
    dacc = acc_b - acc_a
    # g from the rates when both are defined; when a rate is undefined its term has zero weight (e = 0 or 1)
    ec = np.where(np.isfinite(c), np.asarray(e) * np.nan_to_num(c), 0.0)
    er = np.where(np.isfinite(r), (1 - np.asarray(e)) * np.nan_to_num(r), 0.0)
    g = ec - er
    out = dict(acc_a=acc_a, acc_b=acc_b, dacc=dacc, p_wc_minus_cw=safe_div(WC - CW, tot), churn=safe_div(CW + WC, tot),
               e=e, c=c, r=r, g=g, g_err=np.abs(g - dacc))
    return {k: (float(v) if np.ndim(v) == 0 else v) for k, v in out.items()}


def midpoint(e1, c1, r1, e2, c2, r2):
    """symmetric midpoint decomposition of Dg = g2 - g1 with g = e*c - (1-e)*r (scalars or arrays)."""
    e1, c1, r1, e2, c2, r2 = (np.asarray(x, float) for x in (e1, c1, r1, e2, c2, r2))
    g1, g2 = e1 * c1 - (1 - e1) * r1, e2 * c2 - (1 - e2) * r2
    de, dc, dr = e2 - e1, c2 - c1, r2 - r1
    eb, cb, rb = (e1 + e2) / 2, (c1 + c2) / 2, (r1 + r2) / 2
    t_e, t_c, t_r = de * (cb + rb), eb * dc, -(1 - eb) * dr
    dg = g2 - g1
    out = dict(g1=g1, g2=g2, dg=dg, term_error_mix=t_e, term_correction=t_c, term_regression=t_r,
               recon_err=np.abs(dg - (t_e + t_c + t_r)))
    return {k: (float(v) if np.ndim(v) == 0 else v) for k, v in out.items()}


def passes(a, b):
    return int(b) - int(a)


def per_pass(g, a, b):
    """per-added-pass slope over interval a->b (clearly labelled; equals g for adjacent single-pass intervals)."""
    return np.asarray(g, float) / passes(a, b)


def irregular(a, b):
    return passes(a, b) != 1


def intervals(depths):
    return list(zip(depths, depths[1:]))


def first_stable(ys):
    """ys: correctness indicators in depth order -> index of the first depth from which every later one is correct
    (None = never stably correct). Same convention as q1_stats.first_stable on margins (> 0)."""
    k = None
    for i in range(len(ys) - 1, -1, -1):
        if ys[i] is not None and ys[i] >= 1:
            k = i
        else:
            break
    return k


# ------------------------------------------------------------------ identity / join checks
def prefix_consistent(hashes):
    """exact prefix matching: all non-missing prefix hashes of one unit across depths/sources must be identical."""
    hs = {h for h in hashes if h is not None}
    return len(hs) <= 1


def dedup(rows, keyf=lambda r: r.get("key")):
    """first write wins; -> (rows, n_duplicates). Keys identify a forward pass (duplicate shards never double count)."""
    seen, out, dup = set(), [], 0
    for r in rows:
        k = keyf(r)
        if k in seen:
            dup += 1
            continue
        seen.add(k)
        out.append(r)
    return out, dup


def rkey(**kw):
    """anti-join key over (revision, item, world, prefix hash, candidate, seed, writer, depth, intervention)."""
    fields = ("revision", "item", "world", "prefix", "candidate", "seed", "writer", "depth", "intervention")
    return hashlib.sha1(json.dumps({f: kw.get(f) for f in fields}, sort_keys=True).encode()).hexdigest()[:16]


def anti_join(wanted, existing):
    """wanted: list of key dicts; existing: set of rkeys -> the key dicts whose forward pass is missing."""
    return [w for w in wanted if rkey(**w) not in existing]


def shard_conflicts(lanes):
    """lanes: list of dicts with 'tag' and 'shard' ('i/n') over the same output -> list of conflicting tag pairs
    (identical shard index twice, or mixed n). Used to refuse duplicate shards before enqueueing."""
    bad, seen = [], {}
    for L in lanes:
        out, sh = L.get("out"), L.get("shard")
        if not sh:
            continue
        i, n = map(int, sh.split("/"))
        for (o, j, m), t in seen.items():
            if o == out and ((m == n and j == i) or m != n):
                bad.append((t, L["tag"]))
        seen[(out, i, n)] = L["tag"]
    return bad


def sha16(obj):
    s = obj if isinstance(obj, str) else json.dumps(obj, sort_keys=True)
    return hashlib.sha256(s.encode()).hexdigest()[:16]


def h256(*parts):
    return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()


def dev_split(*parts):
    """frozen hash split for cohorts without a native dev split (1 in 5 -> dev, same rule as jkl split_of)."""
    return "dev" if int(h256("phase_r_split", *parts)[:8], 16) % 5 == 0 else "blind"


# ------------------------------------------------------------------ bootstrap (Phase I Joint, ratio-aware)
class RBoot:
    """Joint cluster bootstrap (src/i_boot.Joint: clusters resampled within stratum, strata weighted equally, 10,000
    draws, seed 417). Arbitrary smooth functions of stratum-equal-weighted means are evaluated per draw, so rates are
    ratios of means (never means of unstable per-unit ratios) and every contrast is paired over the same draws."""

    def __init__(self, units, stratum_of, cluster_of, b=B, seed=SEED):
        from i_boot import Joint
        self.J = Joint(sorted(units), stratum_of, cluster_of, b=b, seed=seed)
        self.units = self.J.units
        self._cache = {}

    def mean(self, name, values):
        pt, bs, n, nds = self.J.stat(values)
        if pt is None:
            pt, bs = float("nan"), np.full(self.J.b, np.nan)
        self._cache[name] = (pt, bs, n)
        return pt, bs, n

    def means(self, arrays):
        """arrays: name -> {unit: value} -> (points {name: float}, draws {name: array}, n {name: int})"""
        P, D, N = {}, {}, {}
        for k, v in arrays.items():
            P[k], D[k], N[k] = self.mean(k, v)
        return P, D, N


def summarize(point, bs, level=.95):
    """i_boot.summarize with missing handling (NaN point or no finite draws -> all None)."""
    from i_boot import summarize as S
    if point is None or not np.isfinite(point):
        return None, None, None
    bs = np.asarray(bs, float)
    if np.isfinite(bs).sum() < 10:
        return None, None, None
    return S(point, bs, level)


def brow(label, point, bs, n, **extra):
    lo, hi, p = summarize(point, bs)
    ok = point is not None and np.isfinite(point)
    return dict(label, n=n, estimate=round(float(point), 6) if ok else None, lo=None if lo is None else round(lo, 6),
                hi=None if hi is None else round(hi, 6), p=None if p is None else round(p, 6),
                missing=not ok, **extra)


def wcsv(path, rows):
    from jkl_common import wcsv as W
    W(path, rows if rows else [dict(note="no rows")])


def load_jsonl(path):
    from jkl_common import load_jsonl as L
    return L(path)
