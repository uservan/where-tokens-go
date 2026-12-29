"""Phase M0 measurement primitives (pure numpy; no scipy in the project venv).

rankdata_avg: tie-aware ranks, identical to scipy.stats.rankdata(method="average") (unit-tested against brute force).
spearman_tie: Pearson correlation of average ranks; None for n < 20 or a constant input (missing, never 0).
spearman_legacy: the J3 statistic as originally computed (argsort-of-argsort ranks: ties broken by array order).
frac_top: fractional top-q membership weights (ties at the threshold share the remaining mass), so overlap statistics
  are invariant to the order of tied values.
js_np: exact Jensen-Shannon divergence (nats) between two log-prob vectors (symmetric).
cos_from_norms: exact cosine distance of a and b from |a|, |b| and |b - a| (law of cosines), used to recover the
  loop-end S->D endpoint cosine from stored RMS norms and net displacement; adjacent pairs, where the cosine was stored
  directly, validate the recovery.
token_kind: the J2 site tagger (jkl_hf.site_positions) applied to one decoded piece, for the current token y_j and the
  next token y_(j+1) separately.
"""
import numpy as np

MIN_N = 20
_LOGIC = ("however", "but", "therefore", "thus", "so", "because", "if", "unless", "not")
_RECHECK = ("wait", "check", "verify", "recheck", "double", "actually", "hmm")
_OPS = ("+", "-", "*", "/", "=", "<", ">", "^")
KINDS = ("step_onset", "number", "operator", "logical_switch", "recheck", "interior")


def rankdata_avg(x):
    x = np.asarray(x, dtype=np.float64)
    order = np.argsort(x, kind="mergesort")
    xs = x[order]
    n = len(x)
    ranks = np.empty(n, dtype=np.float64)
    if n == 0:
        return ranks
    starts = np.flatnonzero(np.r_[True, xs[1:] != xs[:-1]])
    ends = np.r_[starts[1:], n]
    avg = (starts + ends - 1) / 2.0 + 1.0  # 1-based average rank of each tie block
    ranks[order] = np.repeat(avg, ends - starts)
    return ranks


def _pearson(a, b):
    a = a - a.mean()
    b = b - b.mean()
    den = np.sqrt((a * a).sum() * (b * b).sum())
    if den == 0:
        return None
    return float((a * b).sum() / den)


def spearman_tie(a, b, min_n=MIN_N):
    a, b = np.asarray(a, np.float64), np.asarray(b, np.float64)
    ok = np.isfinite(a) & np.isfinite(b)
    a, b = a[ok], b[ok]
    if len(a) < min_n or np.all(a == a[0]) or np.all(b == b[0]):
        return None
    return _pearson(rankdata_avg(a), rankdata_avg(b))


def spearman_legacy(a, b):
    """verbatim J3 statistic (jkl_stats_j1.spearman), kept for reproduction only."""
    ra = np.argsort(np.argsort(a)).astype(float)
    rb = np.argsort(np.argsort(b)).astype(float)
    if ra.std() == 0 or rb.std() == 0:
        return None
    return float(np.corrcoef(ra, rb)[0, 1])


def frac_top(x, q):
    """weights in [0, 1] summing to q * n: 1 above the threshold, the remaining mass shared equally among ties at it."""
    x = np.asarray(x, np.float64)
    n = len(x)
    k = q * n
    if n == 0 or k <= 0:
        return np.zeros(n)
    xs = np.sort(x)[::-1]
    t = xs[min(n - 1, int(np.ceil(k)) - 1)]
    gt, eq = x > t, x == t
    w = gt.astype(np.float64)
    w[eq] = (k - gt.sum()) / eq.sum()
    return w


def top_overlap(x, y, q):
    """sum_i w_x(i) w_y(i) / (q n): share of x's top-q mass that is also in y's top-q (chance = q)."""
    wx, wy = frac_top(x, q), frac_top(y, q)
    return float((wx * wy).sum() / (q * len(x)))


def js_np(lp, lq):
    lp, lq = np.asarray(lp, np.float64), np.asarray(lq, np.float64)
    p, q = np.exp(lp), np.exp(lq)
    m = 0.5 * (p + q)
    lm = np.log(np.maximum(m, 1e-300))
    return float(0.5 * (np.where(p > 0, p * (lp - lm), 0).sum() + np.where(q > 0, q * (lq - lm), 0).sum()))


def cos_from_norms(na, nb, dist):
    na, nb, dist = (np.asarray(v, np.float64) for v in (na, nb, dist))
    cos = (na * na + nb * nb - dist * dist) / np.maximum(2 * na * nb, 1e-300)
    return 1.0 - np.clip(cos, -1.0, 1.0)


def token_kind(piece, prev_piece):
    low = piece.strip().lower()
    if prev_piece is not None and prev_piece.endswith("\n"):
        return "step_onset"
    if any(ch.isdigit() for ch in piece):
        return "number"
    if low in _OPS:
        return "operator"
    if low in _LOGIC:
        return "logical_switch"
    if low in _RECHECK:
        return "recheck"
    return "interior"
