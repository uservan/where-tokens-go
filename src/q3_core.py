"""Phase Q lane QB, Q3 core: separate historical refinement from remaining computation (docs/phase-q-loop-accumulation.md).

Definitions (index convention of jkl_hf: the state at position j predicts token j+1; passes are 1-based).
  unit      one (problem, world) pre-mention cut: prefix ids `pre` (ending with the cue) and two candidate id lists
            (value / foil, same fixed terminator). History = pre[:-1] (cached); current = the query pre[-1] plus the
            candidate tokens (computed fresh at the reader depth, never written into the donor history).
  M(r,k)    margin log p(value) - log p(foil) at current depth r, every VISIBLE history position's core K/V for pass p
            replaced by the native pass min(p,k) K/V of the same physical layer and position (P1 mapping: donor =
            the immutable native depth-r history; passes <= k are untouched, so M(r,r) is the native margin).
            Prelude, coda (TML coda / Dory output layers) and the query's own K/V stay native depth r.
  g_ab      M(b,b) - M(a,a) for an adjacent native pair a < b.
  H         historical release  M(b,b) - M(b,a)
  R         remaining change    M(b,a) - M(a,a)      (coda, architecture and mixed-cache effects included)
            H + R = g_ab exactly (telescoping of the same three numbers).
  path-1    history held at pass 1 throughout: R1 = M(b,1) - M(a,1), H1 = g_ab - R1; interaction = R - R1.
Never edit the donor in place: p0_backend.Backend.rolled deep-copies and reads only from the native donor.
"""
import hashlib
import json
import os

import jkl_arch as A

CFG = "phase-q-qb-v1"
OUT = "outputs/phase_q/q3"
OUT4 = "outputs/phase_q/q4"
RES = "results/phase_q"
LOG = "outputs/phase_i/logs/i.log"
# native depths usable as endpoints (P0/Q0); raw pass taps inside a deeper run are allowed only as donors k
NATIVE = {"tml": (1, 2, 3, 4, 5), "dory": (1, 2, 4), "ouro": (1, 2, 3, 4)}
FINAL = {"tml": (4, 5), "dory": (2, 4), "ouro": (3, 4)}   # primary interval a -> b (last natively supported)
MODELS = ("tml", "dory", "ouro")


def sha(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()[:16]


def key(*parts):
    return sha([CFG, *parts])


# ------------------------------------------------------------------------------------------------ grid / decomposition
def intervals(m):
    d = NATIVE[m]
    return list(zip(d[:-1], d[1:]))


def grid_cells(m, depths=None):
    """triangular grid needed for every adjacent native interval plus path-1: {(r, k)} with r native, k <= r.
    k ranges over every pass 1..r (raw pass donors such as Dory k=3 inside r=4 are labelled raw_donor)."""
    ds = depths or NATIVE[m]
    return sorted({(r, k) for r in ds for k in range(1, r + 1)})


def decompose(M, a, b):
    """M: dict (r, k) -> margin. -> dict of the exact decomposition of g_ab (None where a cell is missing)."""
    need = [(b, b), (b, a), (a, a)]
    if any(M.get(c) is None for c in need):
        return None
    g = M[(b, b)] - M[(a, a)]
    H = M[(b, b)] - M[(b, a)]
    R = M[(b, a)] - M[(a, a)]
    o = dict(a=a, b=b, m_a=M[(a, a)], m_b=M[(b, b)], m_ba=M[(b, a)], g=g, H=H, R=R, resid=(H + R) - g)
    if M.get((b, 1)) is not None and M.get((a, 1)) is not None:
        R1 = M[(b, 1)] - M[(a, 1)]
        o.update(m_b1=M[(b, 1)], m_a1=M[(a, 1)], R1=R1, H1=g - R1, inter=R - R1)
    # per-pass release ladder at depth b: M(b,k) - M(b,k-1), k = 2..b (sums to M(b,b) - M(b,1))
    lad = [M.get((b, k)) for k in range(1, b + 1)]
    if all(x is not None for x in lad):
        o["ladder"] = [lad[i] - lad[i - 1] for i in range(1, len(lad))]
    return o


def telescopes(M, m, tol=1e-9):
    """sum over adjacent native intervals of (H + R) == M(D,D) - M(S,S) and every H + R == g."""
    tot, ok = 0.0, True
    for a, b in intervals(m):
        d = decompose(M, a, b)
        if d is None:
            return None
        ok &= abs(d["resid"]) <= tol
        tot += d["H"] + d["R"]
    ds = NATIVE[m]
    return ok and abs(tot - (M[(ds[-1], ds[-1])] - M[(ds[0], ds[0])])) <= tol


# ------------------------------------------------------------------------------------------------ cache mapping
# The mapping itself is Phase P lane PA's (p0_backend.rollback_ops / prev_pass_ops / edit_kv: donor = the immutable
# native prefix cache, no cascading writes); lane QB does not carry its own copy.
def core_layers(m):
    s, e = A.ARCH[m]["core"]
    return range(s, e)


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
                    pass   # torn last line after preemption: ignored, the key is redone
    return out


def done_keys(p):
    return {r.get("key") for r in load_jsonl(p)}


def append(p, row):
    """atomic-enough append (one write call, flushed, fsynced)."""
    os.makedirs(os.path.dirname(p), exist_ok=True)
    s = json.dumps(row, default=str) + "\n"
    with open(p, "a") as f:
        f.write(s)
        f.flush()
        os.fsync(f.fileno())


def lane_done(tag):
    try:
        return f"[i] {tag} all done" in open(LOG).read()
    except OSError:
        return False


# ------------------------------------------------------------------------------------------------ frozen subsets
_SUB25 = None
Q0_SUBSET = "outputs/phase_q/manifest/q0_subset25.jsonl"   # lane QA (if present: authoritative, aligned to P5)
LEDGER = "outputs/phase_o/manifest/o1_ledger.jsonl"


def sub25(it):
    """frozen 25% by base for expensive controls: lane QA's Q0 subset when it exists, else the O1 ledger's frozen
    `sub25` flag (outcome-free hash subset, same one P5/O5 use)."""
    global _SUB25
    if _SUB25 is None:
        rows = load_jsonl(Q0_SUBSET)
        if rows:
            _SUB25 = ("q0", {r.get("base") or r.get("group") or r.get("qid") for r in rows})
        else:
            _SUB25 = ("ledger", {r["group"] for r in load_jsonl(LEDGER) if r.get("sub25")})
    return it.get("base") in _SUB25[1]
