"""Phase R lane RB shared helpers (R3-R6, "smaller updates or less useful directions?"; docs/phase-r-diminishing-returns.md).

Lane RB consumes Phase P / Q outputs read-only (never edits them) and binds as they land:
  Q1 raw keyed rows   outputs/phase_q/q1/q1_{m}_d{P}*.jsonl   via q2_stats.native_sites (margins, top-256 query JS)
  Q2 state rows       outputs/phase_q/q2/state_{m}*.jsonl + vec/{m}/{key}.npz (zq, zd, taps, dvec)
  Q3 M(r,k) grid      outputs/phase_q/q3/{m}_{set}*.jsonl     via q3_stats.load / cellmap and q3_core.decompose
  Q3 spans            outputs/phase_q/q3/spans_{m}_{set}.jsonl (final interval only; R5 extends to earlier intervals)
  P4 rows             outputs/phase_p/p4/run_{m}.jsonl
  P0 gates            p0_backend.readout_ok / intervention_ok (results/phase_p/p0/backend_verdict.json)

Frozen definitions (results/phase_r/rb/FROZEN_rb.md, committed before any R3-R6 contrast was inspected):
  correct at depth r  lane RA's frozen rule (src/r_common.py, results/phase_r/manifest/definitions.json): 'strict'
                      m_r > TIE_EPS (1e-8), m = full-string log p(value + term) - log p(foil + term) at the Q1
                      pre-mention cut; |m_r| <= TIE_EPS -> tie 'T' (reported; RB's CC/CW/WC/WW groups exclude pairs
                      with a tie = RA's 'exclude' rule); sensitivity 'ge0' counts ties as correct, 'q1' = Q1's own
                      convention (m > 0, no band; ties W).
  transition a->b     label(a) + label(b) in {CC, CW, WC, WW} (+ any pair containing T).
Statistics: i_boot.Joint (unit = base, dataset = stratum, cluster = base, 10,000 draws, seed 417), worlds averaged
within base, strata equally weighted, centered two-sided plus-one p; between-group and early-vs-late differences are
computed on the SAME draw matrix (paired where the same bases enter both); ratios of sums bootstrap num / den jointly.
"""
import collections
import csv
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i_boot import Joint, add_bh, summarize  # noqa: E402

LANE = "rb"
RES = "results/phase_r"
RRB = f"{RES}/rb"
OUT = "outputs/phase_r/rb"
LOG = "outputs/phase_i/logs/i.log"
MODELS = ("tml", "dory", "ouro")
NATIVE = {"tml": (1, 2, 3, 4, 5), "dory": (1, 2, 4), "ouro": (1, 2, 3, 4)}
TRANS = ("CC", "CW", "WC", "WW")
PRIMARY_COLS = ["test", "model", "contrast", "measure", "n", "estimate", "lo", "hi", "p", "status", "runtime"]
NB = 10000
SEED = 417
try:   # lane RA's frozen tie band (single source of truth for Phase R endpoint conventions)
    from r_common import TIE_EPS
except Exception:  # noqa: BLE001
    TIE_EPS = 1e-8


# ------------------------------------------------------------------------------------------------ transitions
def label(m, conv="strict"):
    """frozen correctness label of one margin. conv: strict (m > TIE_EPS C, m < -TIE_EPS W, else T), ge0 (ties C), q1 (m > 0 C else W)."""
    if m is None or (isinstance(m, float) and not math.isfinite(m)):
        return None
    if conv == "q1":
        return "C" if m > 0 else "W"
    if m > TIE_EPS:
        return "C"
    if m < -TIE_EPS:
        return "W"
    return {"strict": "T", "ge0": "C"}[conv]


def transition(ma, mb, conv="strict"):
    la, lb = label(ma, conv), label(mb, conv)
    if la is None or lb is None:
        return None
    return la + lb


def trajectory_class(ms, conv="strict"):
    """persistent_correct (C at every depth), persistent_wrong (W at every depth), else mixed (ties -> mixed)."""
    L = [label(x, conv) for x in ms]
    if any(x is None for x in L) or not L:
        return None
    if all(x == "C" for x in L):
        return "persistent_correct"
    if all(x == "W" for x in L):
        return "persistent_wrong"
    return "mixed"


def position_class(ma, Ha, h_lo):
    """start-state class at interval start a: low entropy = H_a <= dev-frozen q25 (per model x interval).
    -> confident_wrong (W, low H), low_entropy_correct (C, low H), correct_other, wrong_other, tie / None."""
    la = label(ma)
    if la is None or Ha is None or h_lo is None:
        return None
    if la == "T":
        return "tie"
    low = Ha <= h_lo
    return {("W", True): "confident_wrong", ("C", True): "low_entropy_correct",
            ("C", False): "correct_other", ("W", False): "wrong_other"}[(la, low)]


def ra_transitions():
    """lane RA's transition labels if published (outputs/phase_r/**/transitions*.jsonl with model, uid, a, b, label);
    -> {(model, uid, a, b): label} (possibly empty). Used only to cross-check RB's own labels (same frozen rule)."""
    import glob
    out = {}
    for p in sorted(glob.glob("outputs/phase_r/**/transitions*.jsonl", recursive=True)):
        if "/rb/" in p:
            continue
        for r in load_jsonl(p):
            try:
                out[(r["model"], r["uid"], int(r["a"]), int(r["b"]))] = r["label"]
            except (KeyError, TypeError, ValueError):
                continue
    return out


# ------------------------------------------------------------------------------------------------ intervals
def per_pass(x, a, b):
    """per-added-pass slope of an interval quantity (clearly labelled; 2->4 is ONE observed interval)."""
    return None if x is None else x / (b - a)


def interval_label(a, b):
    return f"{a}->{b}" + ("" if b - a == 1 else f" ({b - a}-pass interval)")


def early_late(ivs):
    """first and last observed interval of a model (None if fewer than two intervals)."""
    ivs = sorted(ivs)
    return (ivs[0], ivs[-1]) if len(ivs) >= 2 else None


# ------------------------------------------------------------------------------------------------ bootstrap
class Boot:
    """one draw matrix per (model, split, kind) analysis set; all statistics share it."""

    def __init__(self, base_stratum, b=NB, seed=SEED):
        self.bases = sorted(base_stratum)
        self.J = Joint(self.bases, lambda u: base_stratum[u], lambda u: u, b=b, seed=seed) if self.bases else None

    def stat(self, vals):
        if self.J is None:
            return None, None, 0, {}
        return self.J.stat(vals)

    def mean(self, vals):
        pt, bs, n, nds = self.stat(vals)
        return summ(pt, bs, n)

    def diff(self, v1, v2):
        """difference of two equal-weight means on the same draws (between groups or paired components)."""
        p1, b1, n1, _ = self.stat(v1)
        p2, b2, n2, _ = self.stat(v2)
        if p1 is None or p2 is None:
            return summ(None, None, 0)
        return summ(p1 - p2, b1 - b2, min(n1, n2))

    def ratio(self, num, den):
        """ratio of sums (equal-weight means of numerator and denominator per base) with joint draws; no p."""
        pn, bn, n, _ = self.stat(num)
        pd, bd, _, _ = self.stat(den)
        if pn is None or pd is None or abs(pd) < 1e-300:
            return summ(None, None, 0)
        with np.errstate(divide="ignore", invalid="ignore"):
            bs = bn / bd
        lo, hi = np.nanpercentile(bs, [2.5, 97.5])
        return dict(n=n, estimate=r5(pn / pd), lo=r5(lo), hi=r5(hi), p=None)


def r5(x):
    return None if x is None or not np.isfinite(x) else round(float(x), 6)


def summ(pt, bs, n):
    if pt is None:
        return dict(n=0, estimate=None, lo=None, hi=None, p=None)
    lo, hi, p = summarize(pt, bs)
    return dict(n=n, estimate=r5(pt), lo=r5(lo), hi=r5(hi), p=r5(p))


def base_mean(rows, key, base_of="base", filt=None):
    """rows (unit dicts with a base) -> {base: mean of key over its units (worlds)}; None / nan dropped."""
    acc = collections.defaultdict(list)
    for r in rows:
        if filt is not None and not filt(r):
            continue
        v = r.get(key)
        if v is None or (isinstance(v, float) and not math.isfinite(v)):
            continue
        acc[r[base_of]].append(float(v))
    return {b: float(np.mean(v)) for b, v in acc.items() if v}


def quantile(vals, q):
    v = np.asarray([x for x in vals if x is not None and np.isfinite(x)], float)
    return float(np.percentile(v, q)) if len(v) >= 8 else None


# ------------------------------------------------------------------------------------------------ frozen dev thresholds
FROZEN = f"{RRB}/frozen_dev.json"


def frozen_get(key, compute):
    """dev-frozen threshold: written once (the first time `compute()` returns a value), never recomputed; returns
    (value, source). Blind units are only ever classed against a value already on disk."""
    d = json.load(open(FROZEN)) if os.path.exists(FROZEN) else {}
    if key in d:
        return d[key], "frozen"
    v = compute()
    if v is None:
        return None, "unavailable"
    d[key] = v
    os.makedirs(os.path.dirname(FROZEN), exist_ok=True)
    tmp = FROZEN + ".tmp"
    json.dump(d, open(tmp, "w"), indent=1, sort_keys=True)
    os.replace(tmp, FROZEN)
    return v, "frozen_now"


# ------------------------------------------------------------------------------------------------ io
def load_jsonl(p):
    if not os.path.exists(p):
        return []
    out = []
    with open(p) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
    return out


def wcsv(path, rows, note=None):
    """atomic csv; an empty table gets one 'note' column explaining why (never silently empty)."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    if not rows:
        rows = [dict(note=note or "no rows: inputs not yet available")]
    cols = []
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    tmp = path + ".tmp"
    with open(tmp, "w", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in cols})
    os.replace(tmp, path)


def lane_done(tag):
    try:
        return f"[i] {tag} all done" in open(LOG).read()
    except OSError:
        return False


def finalize_bh(rows, key="p"):
    """BH across model x endpoint within lane RB (rows whose p is not None)."""
    return add_bh(rows, key)
