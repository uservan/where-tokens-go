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
Never edit the donor in place: cap_history returns a new cache object whose tensors are fresh clones.
"""
import copy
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
def _is_ouro_lists(c):
    return hasattr(c, "key_cache") and not getattr(c, "layers", None)


def _kv(cache, i):
    if _is_ouro_lists(cache):
        return cache.key_cache[i], cache.value_cache[i]
    lay = cache.layers[i]
    return lay.keys, lay.values


def _set_kv(cache, i, k=None, v=None):
    if _is_ouro_lists(cache):
        if k is not None:
            cache.key_cache[i] = k
        if v is not None:
            cache.value_cache[i] = v
        return
    lay = cache.layers[i]
    if k is not None:
        lay.keys = k
    if v is not None:
        lay.values = v


def core_layers(m):
    s, e = A.ARCH[m]["core"]
    return range(s, e)


def cap_history(cache, m, r, k=None, parts="kv", layers=None, positions=None, conv=False, donor=None, src=None):
    """-> (NEW cache, info). Deep copy of the native depth-r history `cache` in which core K (parts has 'k') and/or V
    ('v') of pass p is replaced by a clone of pass donor(p) at the same physical layer and positions.
    donor default: min(p, k) (P1 mapping). donor(p) == p with src given = same-pass copy from another buffer
    (unchanged-world / independent-prefill control); identity=True-like maps (donor(p) == p, src None) go through the
    assignment path too. Sources are ALWAYS read from the untouched original (`src` or `cache`), never from the copy,
    so adjacent donors (p -> p-1) cannot cascade. layers: restrict to these physical core layers; positions: restrict
    to these absolute history positions (sliding layers: positions outside the kept window are skipped and counted).
    TML conv states are left native unless conv=True (reported separately, P1). The donor is never written."""
    import torch
    if donor is None:
        donor = (lambda p: min(p, k))
    base = cache if src is None else src
    new = copy.deepcopy(cache)
    Ls = [l for l in core_layers(m) if layers is None or l in layers]
    n_slots, skipped, n_maps = 0, 0, 0
    for p in range(1, r + 1):
        q = donor(p)
        if q is None or (q == p and src is None and not getattr(donor, "identity", False)):
            continue
        assert 1 <= q <= r, (p, q)
        n_maps += 1
        for l in Ls:
            si, di = A.cache_index(m, l, q), A.cache_index(m, l, p)
            Ks, Vs = _kv(base, si)
            if positions is None:
                _set_kv(new, di, Ks.clone() if "k" in parts else None, Vs.clone() if "v" in parts else None)
                n_slots += Ks.shape[-2]
            else:
                Kd, Vd = _kv(new, di)
                T = Kd.shape[-2]
                total = T if _is_ouro_lists(new) else getattr(new.layers[di], "cumulative_length", T)
                off = total - T
                sl = [x - off for x in positions if 0 <= x - off < T]
                skipped += len(positions) - len(sl)
                if sl:
                    ix = torch.as_tensor(sl, device=Kd.device, dtype=torch.long)
                    if "k" in parts:
                        Kd = Kd.clone()
                        Kd[..., ix, :] = Ks[..., ix, :]
                    if "v" in parts:
                        Vd = Vd.clone()
                        Vd[..., ix, :] = Vs[..., ix, :]
                    _set_kv(new, di, Kd if "k" in parts else None, Vd if "v" in parts else None)
                n_slots += len(sl)
            if conv and m == "tml":
                cs_src, cs_dst = base.layers[si].conv_states, new.layers[di].conv_states
                for j in list(cs_dst):
                    if cs_src.get(j) is not None:
                        cs_dst[j] = cs_src[j].clone()
    return new, dict(n_slots=n_slots, skipped=skipped, n_maps=n_maps)


def identity_donor():
    f = (lambda p: p)
    f.identity = True
    return f


def cache_fingerprint(cache):
    """cheap exact-enough fingerprint (float64 sums and a strided sample of every K/V) for donor-immutability checks."""
    import torch
    n = len(cache.key_cache) if _is_ouro_lists(cache) else len(cache.layers)
    fp = []
    for i in range(n):
        K, V = _kv(cache, i)
        for t in (K, V):
            if t is None or not isinstance(t, torch.Tensor) or t.numel() == 0:
                fp.append(None)
                continue
            f = t.reshape(-1)
            fp.append((tuple(t.shape), float(f.double().sum()), float(f[::max(1, f.numel() // 257)].double().abs().sum())))
    return sha(fp)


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
