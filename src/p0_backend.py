"""Phase P0 backend: one trusted per-pass K/V intervention path (Dory, Ouro: HF fp32) and native TML readouts (SGLang).

API (results/phase_p/p0/BACKEND_API.md is the contract for lanes PB / PC):

  cache_map(m, P)            per-pass STORAGE map: every cache entry (physical layer, pass) -> cache index, role
                             (pre / core / post), attention type (full / sliding window), RoPE, heads. Core entries exist
                             for every pass; prelude / coda (Dory input / output layers) only for pass 1 (they run once).
  reads_map(m, P)            per-pass READ map: at forward pass p, the attention call of physical layer l reads (and
                             writes its own current entry into) cache index cache_index(l, p): same layer, same pass,
                             earlier positions (sliding layers: last window-1 slots) plus self. Never another pass.
  Backend(m)                 jkl_hf.Runner in fp32 (Dory: transformers DoryForCausalLM sdpa, per_loop cache; Ouro:
                             official remote code in envs/ouro). Depth switched per call (S and D share weights).
    .prefill(ids, P)         native prefill of ids[:-1] at depth P -> Prefix (cache of positions 0..n-1, n = len-1).
                             The query position j = len(ids)-1 (token ids[-1]) is NOT in the cache: every branch feeds it
                             first, so its query, K and V are computed by the D current passes from the (edited) history.
    .branch(pre, cont, cache=None, ...)   score continuation token ids `cont` after the prefix on an INDEPENDENT deep
                             copy of `cache` (default: the native prefix cache). -> dict(lp per token, sum, n, first
                             [V] log-probs at the query if want_dist). Candidate tokens are never written to the
                             edited history; their own K/V are fresh.
    .margin(pre, cand_a, cand_b, cache=None)  full-string log p(a) - log p(b) + first-diverging-token details.
    .rolled(pre, ops)        deep copy of the native prefix cache with `ops` applied (donor = the immutable native
                             prefix cache itself, never the copy being edited).
  Ops (EditOp list; all positions are absolute prefix positions < n; core layers only):
    rollback_ops(m, P, k, positions, layers=None, kv='kv')   pass p -> native pass min(p, k) (P1). k >= P: identity
                                                              (ops that copy pass p onto itself through the same path).
    prev_pass_ops(m, P, positions, ...)                       pass p -> p-1 (previous-pass-only swap).
    single_pass_ops(m, P, p, donor_pass, positions, ...)      one pass only.
    edit_kv(cache, donor, m, ops)                             in-place on `cache`; `donor` must be a different object.
  ReadOverride(be, cache, reads)   read-time K/V substitution at chosen attention calls WITHOUT changing storage
                             (P2 single-call swaps): reads = {cache index: (donor K/V source, slots, k, v)}.
  QSwap(be, layer)           forward hook on the core layer's q_proj (pre-norm / pre-RoPE query projection, so the
                             positional encoding of the current position is re-applied natively): capture per pass or
                             replace pass p's query at chosen feed positions with pass p'`s query from the SAME forward.
  TMLNative(port, P)         TML readout only: native SGLang teacher-forced log-probs (g_gen_util.Client.seq_lp), the
                             validated Phase N path; no intervention (every TML hook / HF path failed N1).

Index convention (jkl_hf): the final state at position j predicts token j+1; cached K/V at position j represent token j.
Eligibility: INTERVENTION[m][P] is filled only from results/phase_p/validation_parts/pa.csv by p0_validate.verdict();
callers must check `intervention_ok(m, P)` before any causal use (no inference from failed hooks).
"""
import copy
import dataclasses
import json
import os

import jkl_arch as A

SD = {"tml": (1, 5), "dory": (1, 4), "ouro": (1, 4)}
SECONDARY = {"ouro": (3,)}
P0_DEPTHS = {"tml": (1, 5), "dory": (1, 4), "ouro": (1, 3, 4)}
VERDICT = "results/phase_p/p0/backend_verdict.json"
CHUNK = 2048



def _attn_type(m, layer):
    a = A.ARCH[m]
    if a["sliding_window"] is None or layer in a["full_layers"]:
        return "full"
    return "sliding"


def cache_map(m, P):
    """-> list of dict(idx, layer, pass, role, attn, window, rope, kv_heads, q_heads, head_dim) for depth P."""
    a = A.ARCH[m]
    s, e = a["core"]
    out = []
    for p in range(1, P + 1):
        for l in range(a["n_layers"]):
            core = s <= l < e
            if p > 1 and not core:
                continue
            role = "core" if core else ("pre" if l < s else "post")
            out.append(dict(idx=A.cache_index(m, l, p), layer=l, pass_=p, role=role, attn=_attn_type(m, l),
                            window=A.ARCH[m]["sliding_window"] if _attn_type(m, l) == "sliding" else None, rope=a["rope_in_cache"],
                            kv_heads=a["kv_heads"], q_heads=a["q_heads"], head_dim=a["head_dim"],
                            non_kv_state=a["non_kv_state"] if core or m == "tml" else None))
    assert len(out) == A.n_cache_layers(m, P), (len(out), A.n_cache_layers(m, P))
    assert sorted(x["idx"] for x in out) == list(range(len(out)))
    return out


def reads_map(m, P):
    """-> list of dict(pass_, layer, reads_idx, writes_idx, reads_positions) in execution order of one forward."""
    a = A.ARCH[m]
    s, e = a["core"]
    order = [(1, l) for l in range(0, s)]
    for p in range(1, P + 1):
        order += [(p, l) for l in range(s, e)]
    order += [(1, l) for l in range(e, a["n_layers"])]  # coda / output layers run once, after the last pass
    out = []
    for p, l in order:
        i = A.cache_index(m, l, p)
        w = A.ARCH[m]["sliding_window"] if _attn_type(m, l) == "sliding" else None
        out.append(dict(pass_=p if s <= l < e else None, layer=l, reads_idx=i, writes_idx=i,
                        reads_positions=f"max(0, t-{w - 1})..t" if w else "0..t",
                        note="coda/output: reads states computed from the LAST pass" if l >= e and m != "ouro" else ""))
    return out


# ---------------------------------------------------------------- storage access (works on real and fixture caches)

def kv_at(cache, m, idx):
    """(K, V) tensor references [B, H, slots, d] of cache index idx (TML / Dory DynamicCache layers; Ouro official
    UniversalTransformerCache lists or ouro_hf.StaticUTCache)."""
    if m == "ouro":
        if hasattr(cache, "k") and hasattr(cache, "len"):
            return cache.k[idx, :, :, :cache.len], cache.v[idx, :, :, :cache.len]
        return cache.key_cache[idx], cache.value_cache[idx]
    lay = cache.layers[idx]
    return lay.keys, lay.values


def slots_of(K, n_cached, positions):
    """absolute positions -> storage slots of a (possibly sliding) layer holding the last K.shape[-2] of n_cached."""
    off = n_cached - K.shape[-2]
    return [a - off for a in positions if 0 <= a - off < K.shape[-2]]


@dataclasses.dataclass(frozen=True)
class EditOp:
    layer: int
    pass_: int           # pass whose stored history is replaced
    donor_pass: int      # donor pass (same physical layer, same positions) in the donor cache
    positions: tuple     # absolute positions (< n_cached)
    k: bool = True
    v: bool = True


def core_layers(m, layers=None):
    s, e = A.ARCH[m]["core"]
    ls = list(range(s, e)) if layers is None else list(layers)
    bad = [l for l in ls if not s <= l < e]
    if bad:
        raise ValueError(f"{m}: layers {bad} are not shared core layers (no per-pass history)")
    return ls


def _kvflags(kv):
    if kv not in ("kv", "k", "v"):
        raise ValueError(kv)
    return "k" in kv, "v" in kv


def rollback_ops(m, P, k, positions, layers=None, kv="kv"):
    """P1: for every core layer and pass p = 2..P replace history with native pass min(p, k). k >= P -> identity ops
    (pass p <- pass p of the donor through the same code path). k < 1 is invalid."""
    if k < 1:
        raise ValueError("k >= 1")
    kk, vv = _kvflags(kv)
    pos = tuple(sorted(set(positions)))
    ops = []
    for l in core_layers(m, layers):
        for p in range(2, P + 1):
            ops.append(EditOp(l, p, min(p, k) if k < P else p, pos, kk, vv))
    return ops


def prev_pass_ops(m, P, positions, layers=None, kv="kv"):
    kk, vv = _kvflags(kv)
    pos = tuple(sorted(set(positions)))
    return [EditOp(l, p, p - 1, pos, kk, vv) for l in core_layers(m, layers) for p in range(2, P + 1)]


def single_pass_ops(m, P, p, donor_pass, positions, layers=None, kv="kv"):
    if not (1 <= p <= P and 1 <= donor_pass <= P):
        raise ValueError((p, donor_pass, P))
    kk, vv = _kvflags(kv)
    pos = tuple(sorted(set(positions)))
    return [EditOp(l, p, donor_pass, pos, kk, vv) for l in core_layers(m, layers)]


def edit_kv(cache, donor, m, ops, n_cached):
    """Apply ops in place to `cache` reading ONLY from `donor` (immutable; must be a distinct object, so edits can never
    cascade: an op never reads a value written by an earlier op). -> number of (op, slot) writes."""
    import torch
    if donor is cache:
        raise ValueError("donor must be an immutable cache distinct from the edited copy (no cascading overwrites)")
    nw = 0
    for op in ops:
        if op.pass_ > 1:
            core_layers(m, [op.layer])
        Kd, Vd = kv_at(cache, m, A.cache_index(m, op.layer, op.pass_))
        Ks, Vs = kv_at(donor, m, A.cache_index(m, op.layer, op.donor_pass))
        if Kd.shape != Ks.shape:
            raise ValueError(f"shape mismatch {tuple(Kd.shape)} vs donor {tuple(Ks.shape)}")
        if any(p >= n_cached or p < 0 for p in op.positions):
            raise ValueError("edit positions must be historical (< n_cached)")
        sl = slots_of(Kd, n_cached, op.positions)
        if not sl:
            continue
        ix = torch.as_tensor(sl, device=Kd.device, dtype=torch.long)
        if op.k:
            Kd[..., ix, :] = Ks[..., ix, :]
        if op.v:
            Vd[..., ix, :] = Vs[..., ix, :]
        nw += len(sl)
    return nw


def clone(cache):
    """independent deep copy (no storage shared with the source; tests/test_p0.py and the GPU no-alias gate)."""
    return copy.deepcopy(cache)


def storage_fingerprint(cache, m, P):
    """exact checksum per cache index (float64 sums of K and V) for restore / no-alias checks."""
    out = []
    for i in range(A.n_cache_layers(m, P)):
        K, V = kv_at(cache, m, i)
        out.append((float(K.double().sum()), float(V.double().sum()), float(K.double().abs().sum()),
                    float(V.double().abs().sum())))
    return out


def max_storage_diff(c1, c2, m, P):
    """max |c1 - c2| over every K / V entry (same shapes required)."""
    mx = 0.0
    for i in range(A.n_cache_layers(m, P)):
        (K1, V1), (K2, V2) = kv_at(c1, m, i), kv_at(c2, m, i)
        mx = max(mx, float((K1.float() - K2.float()).abs().max()), float((V1.float() - V2.float()).abs().max()))
    return mx


# ---------------------------------------------------------------- eligibility

def verdict():
    return json.load(open(VERDICT)).get("verdict", {}) if os.path.exists(VERDICT) else {}


def intervention_ok(m, P, batched=False):
    """True only if the P0 GPU gate passed for (m, P) (results/phase_p/p0/backend_verdict.json)."""
    v = verdict().get(f"{m}_p{P}", {})
    return bool(v.get("intervention_validated")) and (not batched or bool(v.get("batch_validated")))


def read_override_ok(m, P):
    """read-time override path (ReadOverride) validated separately from the storage path."""
    return bool(verdict().get(f"{m}_p{P}", {}).get("read_override_validated"))


def readout_ok(m, P):
    return bool(verdict().get(f"{m}_p{P}", {}).get("readout_validated"))


# ---------------------------------------------------------------- GPU backend

@dataclasses.dataclass
class Prefix:
    ids: list
    P: int
    cache: object
    n: int        # cached positions 0..n-1
    last: int     # token id at the query position n


class Backend:
    def __init__(self, m, dtype=None):
        import torch
        from jkl_hf import Runner
        if m == "tml":
            raise ValueError("TML has no validated HF path: use TMLNative (readout only)")
        self.m = m
        self.R = Runner(m, dtype=dtype or torch.float32)
        self.tok = self.R.tok
        self.loc = self.R.loc

    def enc(self, s):
        return self.tok(s, add_special_tokens=False)["input_ids"]

    def prompt_ids(self, text):
        from jkl_common import HEADER
        ids = self.tok(self.tok.apply_chat_template([{"role": "user", "content": text}], tokenize=False,
                                                    add_generation_prompt=True), add_special_tokens=False)["input_ids"]
        return ids + (self.enc(HEADER[self.m]) if HEADER.get(self.m) else [])

    def prefill(self, ids, P, chunk=CHUNK):
        import torch
        with torch.no_grad():
            _, cache, _ = self.R.forward(list(ids[:-1]), P, chunk=chunk)
        return Prefix(list(ids), P, cache, len(ids) - 1, ids[-1])

    def rolled(self, pre, ops, donor=None):
        c = clone(pre.cache)
        edit_kv(c, donor if donor is not None else pre.cache, self.m, ops, pre.n)
        return c

    def forward_feed(self, pre, feed, cache, chunk=CHUNK):
        """forward feed tokens from position pre.n on `cache` (mutated) -> final states [len(feed), d]."""
        import torch
        with torch.no_grad():
            H, cache, _ = self.R.forward(list(feed), pre.P, chunk=chunk, cache=cache)
        return H, cache

    def branch(self, pre, cont, cache=None, want_dist=False, keep_cache=False, chunk=CHUNK, reads=None):
        """log p of cont given prefix (query token first); independent deep copy of cache (default native).
        reads: optional ReadOverride spec applied to the query forward only (storage of the copy untouched)."""
        import torch
        c = clone(pre.cache if cache is None else cache)
        feed = [pre.last] + list(cont[:-1])
        if reads:
            with ReadOverride(self, c, reads, pre.n):
                H, c = self.forward_feed(pre, feed, c, chunk=chunk)
        else:
            H, c = self.forward_feed(pre, feed, c, chunk=chunk)
        with torch.no_grad():
            L = self.R.logp(H.float())
            lp = L.gather(1, torch.as_tensor(list(cont), device=L.device)[:, None])[:, 0]
        out = dict(lp=[float(x) for x in lp], sum=float(lp.double().sum()), n=len(cont),
                   top1=[int(x) for x in L.argmax(1)])
        if want_dist:
            out["dist"] = L[0].detach()
        if keep_cache:
            out["cache"] = c
        else:
            del c
        return out

    def next_dist(self, pre, cache=None):
        """[V] fp32 log-probs of the next token at the query position (one-token branch)."""
        import torch
        c = clone(pre.cache if cache is None else cache)
        H, _ = self.forward_feed(pre, [pre.last], c)
        with torch.no_grad():
            return self.R.logp(H[-1:].float())[0]

    def margin(self, pre, a_ids, b_ids, cache=None):
        """full-string log p(a) - log p(b) on independent copies + first-diverging-token margin."""
        ra, rb = self.branch(pre, a_ids, cache), self.branch(pre, b_ids, cache)
        i = next((t for t in range(min(len(a_ids), len(b_ids))) if a_ids[t] != b_ids[t]), None)
        fd = None if i is None else ra["lp"][i] - rb["lp"][i]
        return dict(margin=ra["sum"] - rb["sum"], lp_a=ra["sum"], lp_b=rb["sum"], n_a=len(a_ids), n_b=len(b_ids),
                    first_div=i, first_div_margin=fd, per_token_margin=ra["sum"] / len(a_ids) - rb["sum"] / len(b_ids))

    def oneshot(self, ids, P):
        """uncached-style reference: ONE forward over the whole sequence (chunk = len) -> final states [T, d]."""
        import torch
        with torch.no_grad():
            H, _, _ = self.R.forward(list(ids), P, chunk=len(ids) + 1)
        return H


class ReadOverride:
    """Read-time K/V substitution at chosen cache indices (attention calls) for the next forwards, storage untouched.
    reads = {idx: dict(K=tensor or None, V=tensor or None, positions=abs positions)} where K/V are DONOR tensors laid out
    like the stored history (slots of the prefix cache). Install with `with ReadOverride(be, cache, reads, n_cached):`."""

    def __init__(self, be, cache, reads, n_cached):
        self.m, self.cache, self.reads, self.n = be.m, cache, reads, n_cached
        self.calls = {}

    def __enter__(self):
        orig = self.cache.update
        self._orig = orig
        m, reads, n, calls = self.m, self.reads, self.n, self.calls

        def upd(key_states, value_states, layer_idx, *a, **kw):
            K, V = orig(key_states, value_states, layer_idx, *a, **kw)
            r = reads.get(layer_idx)
            if r is None:
                return K, V
            import torch
            calls[layer_idx] = calls.get(layer_idx, 0) + 1
            T_new = key_states.shape[-2]
            tot = n + T_new if calls[layer_idx] == 1 else None
            if tot is None:
                return K, V  # only the first forward after arming (the query forward) is overridden
            off = tot - K.shape[-2]
            src_K, src_V = r.get("K"), r.get("V")
            dn = r.get("donor_n", n)
            S0 = src_K if src_K is not None else src_V
            soff = dn - S0.shape[-2]
            pos = [p for p in r["positions"] if 0 <= p - off < K.shape[-2] - T_new and 0 <= p - soff < S0.shape[-2]]
            if not pos:
                return K, V
            ix = torch.as_tensor([p - off for p in pos], device=K.device, dtype=torch.long)
            six = torch.as_tensor([p - soff for p in pos], device=K.device, dtype=torch.long)
            K2, V2 = K.clone(), V.clone()
            for T2, S in ((K2, src_K), (V2, src_V)):
                if S is not None:
                    T2[..., ix, :] = S[..., six, :].to(T2.dtype)
            r.setdefault("n_overridden", []).append(len(pos))
            return K2, V2

        self.cache.update = upd
        return self

    def __exit__(self, *exc):
        self.cache.update = self._orig
        try:
            del self.cache.update  # restore the class method (instance attribute removed)
        except AttributeError:
            pass
        return False


class QSwap:
    """Forward hook on layers[layer].self_attn.q_proj. Within an armed forward the c-th call is pass c.
    arm(capture=True) keeps every pass's q_proj output; arm(replace={p: p_src}, positions=[feed idx]) replaces pass p's
    query projection at the given feed indices with pass p_src's from the SAME forward (p_src < p, already computed), or
    with an external tensor replace={p: tensor [B, T, q_dim]}."""

    def __init__(self, be, layer):
        self.mod = be.loc["layers"][layer].self_attn.q_proj
        self.layer = layer
        self.active, self.calls, self.cap, self.replace, self.pos, self.capture = False, 0, {}, {}, None, True
        self.h = self.mod.register_forward_hook(self._h)

    def arm(self, replace=None, positions=None, capture=True):
        self.active, self.calls, self.cap, self.replace, self.pos, self.capture = True, 0, {}, replace or {}, positions, capture

    def disarm(self):
        self.active = False

    def remove(self):
        self.h.remove()

    def _h(self, mod, inp, out):
        if not self.active:
            return None
        self.calls += 1
        c = self.calls
        if self.capture:
            self.cap[c] = out.detach().clone()
        src = self.replace.get(c)
        if src is None:
            return None
        S = self.cap[src] if isinstance(src, int) else src
        o2 = out.clone()
        if self.pos is None:
            o2[:] = S.to(o2.dtype)
        else:
            o2[:, self.pos] = S[:, self.pos].to(o2.dtype)
        return o2


class TMLNative:
    """TML readout on the native SGLang server (script/run_i.sh starts it at depth P): teacher-forced log-probs only."""

    def __init__(self, port, P):
        from g_gen_util import Client
        from jkl_common import HEADER
        self.m, self.P = "tml", P
        self.c = Client("tml", "sglang", port)
        self.tok = self.c.tok
        self.hdr = self.c.enc(HEADER["tml"])

    def enc(self, s):
        return self.c.enc(s)

    def prompt_ids(self, text):
        return self.c.prompt_ids(text) + self.hdr

    def branch_ids(self, prefix_ids, cont):
        lp = self.c.seq_lp(list(prefix_ids) + list(cont), len(prefix_ids))
        return dict(lp=[float(x) for x in lp], sum=float(sum(lp)), n=len(cont))

    def margin_ids(self, prefix_ids, a_ids, b_ids):
        ra, rb = self.branch_ids(prefix_ids, a_ids), self.branch_ids(prefix_ids, b_ids)
        i = next((t for t in range(min(len(a_ids), len(b_ids))) if a_ids[t] != b_ids[t]), None)
        return dict(margin=ra["sum"] - rb["sum"], lp_a=ra["sum"], lp_b=rb["sum"], n_a=len(a_ids), n_b=len(b_ids),
                    first_div=i, first_div_margin=None if i is None else ra["lp"][i] - rb["lp"][i])
