"""Phase N5 multi-site state-edit engine on the validated fp32 HF paths (Dory: jkl_hf/loops; Ouro: official remote code).

Site semantics (index convention of jkl_hf: the state at position j predicts token j+1). Decode step t = 0 is the
forward of the LAST prefix token (it predicts suffix token 1); step t >= 1 is the forward of suffix token t. An edit at
step t replaces, inside that same forward, the pass-D output of the middle physical core block at the current position
for that row:  h_last -> h_last - alpha * dir,  u = h_last - h_first  (pass 1 and pass D of the SAME forward, i.e. of
this row's own current prefix, including all of its own earlier edits). Every operation downstream of the hook (layers
after mid in pass D, coda, norm, head) and every cache entry they write for this position is computed from the edited
state and kept for the rest of decoding (the cache is the row's own; no clean donor is ever copied in). Earlier layers
and passes at the current position, and all earlier positions, are untouched by design (tests/test_n5.py, --task det).

dir: 'u' (rollback / identity), 'random' (isotropic unit direction per row x site, from (qid, seed, site) only,
scaled to ||u|| of that site), 'donor' (an unrelated item's own native u sequence, rescaled to ||u|| per site).
normpres rescales the edited state to ||h_last||. Identity = alpha 0 through the patch path (delta exactly 0).
"""
import copy

import numpy as np
import torch
import torch.nn.functional as F

import jkl_arch as A
from jkl_common import SD

CHUNK = 2048


def mid_core_layer(m):
    """middle physical core block (round down) -> absolute layer index (Dory 17, Ouro 23, TML 11)."""
    s, e = A.ARCH[m]["core"]
    return s + (e - s - 1) // 2


class SitePatch:
    """Forward hook on one physical core layer. Within an armed forward the k-th call is pass k. Captures the layer
    output at the last position for every pass (pre-patch) and adds spec(pass, cap) -> per-row delta [B, d] (or None)
    to it. full=True additionally keeps the whole [B, T, d] output of passes 1 and D (teacher-forced donor capture).
    Disarmed: the hook returns immediately (no clone, no change)."""

    def __init__(self, module, D):
        self.D = D
        self.active, self.calls, self.spec, self.cap, self.new, self.full, self.fullcap = False, 0, None, {}, {}, False, {}
        self.n_applied = 0
        module.register_forward_hook(self._h)

    def arm(self, spec=None, full=False):
        self.active, self.calls, self.spec, self.cap, self.new, self.full, self.fullcap = True, 0, spec, {}, {}, full, {}

    def disarm(self):
        self.active = False

    def _h(self, mod, inp, out):
        if not self.active:
            return None
        self.calls += 1
        t = out[0] if isinstance(out, tuple) else out
        c = self.calls
        self.cap[c] = t[:, -1].detach().clone()
        if self.full and c in (1, self.D):
            self.fullcap[c] = t.detach().clone()
        delta = self.spec(c, self.cap) if self.spec else None
        if delta is None:
            return None
        t2 = t.clone()
        t2[:, -1] = t[:, -1] + delta.to(t.dtype)
        self.new[c] = t2[:, -1].detach().clone()
        self.n_applied += 1
        return (t2,) + tuple(out[1:]) if isinstance(out, tuple) else t2


def edit_delta(hD, h1, row, t, alpha=None):
    """delta (float64, [d]) for one row at site t; None if no edit (native, or t not a site)."""
    if row["kind"] == "native" or t not in row["sites"]:
        return None
    hD, h1 = hD.double(), h1.double()
    u = hD - h1
    al = row["alpha"] if alpha is None else alpha
    dm = row.get("dir", "u")
    if dm == "u":
        dv = u
    elif dm == "random":
        dv = row["rvec"](t).to(hD.device) * u.norm() * row.get("rscale", 1.0)
    elif dm == "donor":
        du = row["donor_u"][min(t, len(row["donor_u"]) - 1)].to(hD.device).double()
        dv = du * (u.norm() / du.norm().clamp_min(1e-30))
    else:
        raise ValueError(dm)
    new = hD - al * dv
    if row.get("normpres"):
        new = new * (hD.norm() / new.norm().clamp_min(1e-30))
    return new - hD


def unit_random(d, *salt):
    """fixed isotropic unit direction from (salt) only - never from outcomes."""
    import hashlib
    s = int(hashlib.sha256(repr(("n5_rand",) + salt).encode()).hexdigest()[:12], 16)
    g = torch.Generator().manual_seed(s)
    v = torch.randn(d, generator=g, dtype=torch.float64)
    return v / v.norm()


# ------------------------------------------------------------------------------------------------- caches
def _ouro_lists(c):
    return hasattr(c, "key_cache") and not getattr(c, "layers", None)


def repeat_cache(cache, B, m=None):
    c = copy.deepcopy(cache)
    if B == 1:
        return c
    if _ouro_lists(c):
        c.key_cache = [k.repeat_interleave(B, 0) if k is not None else None for k in c.key_cache]
        c.value_cache = [v.repeat_interleave(B, 0) if v is not None else None for v in c.value_cache]
        return c
    c.batch_repeat_interleave(B)
    for lay in getattr(c, "layers", []):
        for attr in ("conv_states", "recurrent_states"):
            cs = getattr(lay, attr, None)
            if cs:
                for j, t in list(cs.items()):
                    if t is not None and t.shape[0] == 1:
                        cs[j] = t.repeat_interleave(B, 0)
    return c


def select_cache(cache, idx):
    """keep batch rows idx. Dory/TML: batch_select_indices plus the linear-attention conv / recurrent states (the M7
    fix); Ouro: the official cache's flat key/value lists."""
    if _ouro_lists(cache):
        cache.key_cache = [k.index_select(0, idx.to(k.device)) if k is not None else None for k in cache.key_cache]
        cache.value_cache = [v.index_select(0, idx.to(v.device)) if v is not None else None for v in cache.value_cache]
        return cache
    n0 = None
    for lay in getattr(cache, "layers", []):
        k = getattr(lay, "keys", None)
        if isinstance(k, torch.Tensor) and k.dim() > 0:
            n0 = k.shape[0]
            break
    cache.batch_select_indices(idx)
    for lay in getattr(cache, "layers", []):
        for attr in ("conv_states", "recurrent_states"):
            cs = getattr(lay, attr, None)
            if cs:
                for j, t in list(cs.items()):
                    if t is not None and t.shape[0] != len(idx) and (n0 is None or t.shape[0] == n0):
                        cs[j] = t.index_select(0, idx.to(t.device))
    return cache


def cache_kv(cache, i):
    """(K, V) of flat cache slot i (Dory DynamicCache layer i; Ouro key/value list entry i)."""
    if _ouro_lists(cache):
        return cache.key_cache[i], cache.value_cache[i]
    lay = cache.layers[i]
    return lay.keys, lay.values


def n_slots(cache):
    return len(cache.key_cache) if _ouro_lists(cache) else len(cache.layers)


# ------------------------------------------------------------------------------------------------- sampling
def top_p_sample(logits, gens, T=0.6, p=0.95, k=2048):
    """batched nucleus sampling (identical to Phase M7): nucleus within the top-k on GPU (exact full sort fallback
    when the top-k mass is < p), one CPU multinomial draw per row from its own generator (common random numbers)."""
    z = logits.float() / T
    pr = torch.softmax(z, -1)
    tv, ti = pr.topk(min(k, pr.shape[-1]), dim=-1)
    out = []
    tvc, tic = tv.cpu(), ti.cpu()
    for i in range(pr.shape[0]):
        sp, si = tvc[i], tic[i]
        if float(sp.sum()) < p:
            sp, si = pr[i].sort(descending=True)
            sp, si = sp.cpu(), si.cpu()
        cs = sp.cumsum(0)
        keep = cs - sp < p
        q = sp * keep
        q = q / q.sum()
        out.append(int(si[torch.multinomial(q, 1, generator=gens[i]).item()]))
    return out


def js_rows(lp, lq):
    """exact JS (nats) between rows of two fp32/64 log-prob matrices."""
    m_ = torch.logsumexp(torch.stack([lp, lq]), 0) - np.log(2)
    return 0.5 * ((lp.exp() * (lp - m_)).sum(-1) + (lq.exp() * (lq - m_)).sum(-1))




# ------------------------------------------------------------------------------------------------- packed caches
def ouro_static_cls(model):
    """fp32-capable preallocated Ouro cache (layout ut * 48 + layer, as the official UniversalTransformerCache and
    ouro_hf.StaticUTCache), batch rows left-padded, buffers grown in chunks; dtype = the model dtype."""
    UTC = __import__("sys").modules[type(model).__module__].UniversalTransformerCache

    class StaticUTCacheN5(UTC):
        def __init__(self, k, v, length):
            super().__init__(max_cache_size=k.shape[0])
            self.k, self.v, self.len, self.n = k, v, length, k.shape[0]

        def _grow(self, need):
            cur = self.k.shape[3]
            if need <= cur:
                return
            new = max(need, cur + 512)
            sh = list(self.k.shape)
            sh[3] = new
            k2 = torch.zeros(sh, dtype=self.k.dtype, device=self.k.device)
            v2 = torch.zeros_like(k2)
            k2[:, :, :, :cur] = self.k
            v2[:, :, :, :cur] = self.v
            self.k, self.v = k2, v2

        def update(self, key_states, value_states, layer_idx, cache_kwargs=None):
            q = key_states.shape[2]
            s = self.len
            if layer_idx == 0:
                self._grow(s + q)
            self.k[layer_idx, :, :, s:s + q] = key_states
            self.v[layer_idx, :, :, s:s + q] = value_states
            if layer_idx == self.n - 1:
                self.len = s + q
            return self.k[layer_idx, :, :, :s + q], self.v[layer_idx, :, :, :s + q]

        def get_seq_length(self, layer_idx=0):
            return self.len

        def get_mask_sizes(self, cache_position, layer_idx=0):
            return self.len + cache_position.shape[0], 0

        def select(self, idx):
            """keep rows idx (ascending): in-place compaction to the front, then a view (no second buffer)."""
            for j, src in enumerate(idx.tolist()):
                if src != j:
                    self.k[:, j].copy_(self.k[:, src])
                    self.v[:, j].copy_(self.v[:, src])
            self.k, self.v = self.k[:, :len(idx)], self.v[:, :len(idx)]
    return StaticUTCacheN5


def merge_caches(m, model, caches, reps, room=512):
    """B=1 prefix caches (prefix minus last token; lengths may differ) -> one batch cache with sum(reps) rows, each
    item's entries right-aligned (left zero padding, masked out by the 2D attention mask). -> (cache, Lp)."""
    if m == "ouro":
        lens = [c.key_cache[0].shape[2] for c in caches]
        Lp = max(lens)
        k0 = caches[0].key_cache[0]
        n = len(caches[0].key_cache)
        B = sum(reps)
        sh = (n, B, k0.shape[1], Lp + room, k0.shape[3])
        K = torch.zeros(sh, dtype=k0.dtype, device=k0.device)
        V = torch.zeros_like(K)
        r0 = 0
        for c, L, r in zip(caches, lens, reps):
            for i in range(n):
                K[i, r0:r0 + r, :, Lp - L:Lp] = c.key_cache[i][0]
                V[i, r0:r0 + r, :, Lp - L:Lp] = c.value_cache[i][0]
            r0 += r
        return ouro_static_cls(model)(K, V, Lp), Lp
    base = copy.deepcopy(caches[0])
    Lp = max(c.get_seq_length() for c in caches)
    for i, lay in enumerate(base.layers):
        ks = [c.layers[i].keys for c in caches]
        vs = [c.layers[i].values for c in caches]
        T = max(k.shape[-2] for k in ks)
        pad = lambda x: F.pad(x, (0, 0, T - x.shape[-2], 0))
        lay.keys = torch.cat([pad(k).repeat_interleave(r, 0) for k, r in zip(ks, reps)], 0)
        lay.values = torch.cat([pad(v).repeat_interleave(r, 0) for v, r in zip(vs, reps)], 0)
        if hasattr(lay, "cumulative_length"):
            lay.cumulative_length = max(c.layers[i].cumulative_length for c in caches)
        for attr in ("conv_states", "recurrent_states"):
            if getattr(lay, attr, None):
                raise NotImplementedError("packing of linear-attention states (TML) is not implemented")
    return base, Lp


def select_packed(m, cache, idx):
    if m == "ouro":
        cache.select(idx)
    else:
        select_cache(cache, idx)


# ------------------------------------------------------------------------------------------------- engine
class Engine:
    def __init__(self, R):
        self.R, self.m = R, R.m
        self.S, self.D = SD[self.m]
        self.mid = mid_core_layer(self.m)
        self.patch = SitePatch(R.loc["layers"][self.mid], self.D)
        tok = R.tok
        self.eos = {tok.eos_token_id}
        if self.m == "ouro":
            self.eos.add(tok.convert_tokens_to_ids("<|im_end|>"))
        self.eos.discard(None)
        self.dim = R.loc["lm_head"].weight.shape[1]

    def step(self, x, cache, mask=None, pos=None):
        """one forward of x [B, T] over cache -> (fp32 logits [B, V] of the last position, cache)."""
        R = self.R
        if self.m == "ouro":
            R._steps, R._gates = [], []
            kw = {}
            if mask is not None:
                L = cache.get_seq_length()
                kw = dict(attention_mask=mask, position_ids=pos,
                          cache_position=torch.arange(L, L + x.shape[1], device=x.device))
            o = R.model(input_ids=x, past_key_values=cache, use_cache=True, logits_to_keep=1, **kw)
            R._steps, R._gates = [], []
            return o.logits[:, -1].float(), o.past_key_values
        kw = dict(attention_mask=mask, position_ids=pos) if mask is not None else {}
        o = R.model(input_ids=x, cache=cache, use_cache=True, logits_to_keep=1, **kw)
        return A.readout(R.model, self.m, R._h[:, -1], fp32=True), o.cache

    @torch.no_grad()
    def prefill(self, ids, P=None):
        """cache after ids (B=1, chunked, hook disarmed)."""
        self.R.set_depth(P or self.D)
        self.patch.disarm()
        x = torch.as_tensor(ids, device=self.R.model.device)[None]
        cache = None
        for s in range(0, x.shape[1], CHUNK):
            _, cache = self.step(x[:, s:s + CHUNK], cache)
        return cache

    @torch.no_grad()
    def oneshot_logits(self, ids, P=None):
        self.R.set_depth(P or self.D)
        self.patch.disarm()
        lg, _ = self.step(torch.as_tensor(ids, device=self.R.model.device)[None], None)
        return lg[0]

    @torch.no_grad()
    def donor_u(self, ids, n0, n, P=None):
        """teacher-forced native u = h_D - h_1 at the mid layer for positions n0 .. n0+n-1 of ids (one forward)."""
        P = P or self.D
        self.R.set_depth(P)
        x = torch.as_tensor(ids[:n0 + n], device=self.R.model.device)[None]
        self.patch.arm(None, full=True)
        try:
            self.step(x, None)
        finally:
            self.patch.disarm()
        fc = self.patch.fullcap
        u = (fc[P][0, n0:n0 + n] - fc[1][0, n0:n0 + n]).double().cpu()
        self.patch.fullcap = {}
        return list(u)

    @torch.no_grad()
    def run(self, units, cap, P=None, prune=True, stop=None, track=None, keep_cache=None, packed=None):
        """Decode several units jointly. unit = dict(cache1 (B=1 cache of prefix[:-1]), last (last prefix token id),
        rows [row specs], gens [one torch.Generator per row], force optional {row index: token list}).
        Row spec: kind native|edit, seed, alpha, dir, sites (steps edited; step 0 = last prefix token), normpres,
        fixed ('first': suffix token 1 = the native row's token of the same unit and seed), rvec(t), donor_u.
        Rows always draw from their own generator (RNG streams aligned across arms), forcing overrides afterwards.
        Single unit & packed is None: plain repeated B=1 cache (the Phase M7 path); else left-padded packing.
        Finished rows leave the batch (prune). -> list per unit of list per row of dict(seq, fin, edits, ...)."""
        P = P or self.D
        R, dev = self.R, self.R.model.device
        R.set_depth(P)
        rows, gens, unit_of, force = [], [], [], {}
        for u_i, u in enumerate(units):
            for j, (rw, g) in enumerate(zip(u["rows"], u["gens"])):
                if u.get("force") and j in u["force"]:
                    force[len(rows)] = u["force"][j]
                rows.append(rw)
                gens.append(g)
                unit_of.append(u_i)
        B = len(rows)
        pk = (len(units) > 1) if packed is None else packed
        if pk:
            cache, Lp = merge_caches(self.m, R.model, [u["cache1"] for u in units], [len(u["rows"]) for u in units],
                                     room=cap + 1)
            Ls = []
            for u in units:
                Ls += [u["cache1"].get_seq_length() if self.m != "ouro" else u["cache1"].key_cache[0].shape[2]] * len(u["rows"])
            mask = torch.zeros((B, Lp + 1), dtype=torch.long, device=dev)
            for b, L in enumerate(Ls):
                mask[b, Lp - L:] = 1
            pos = torch.as_tensor(Ls, device=dev, dtype=torch.long)[:, None]
        else:
            assert len(units) == 1
            cache = repeat_cache(units[0]["cache1"], B, self.m)
            mask = pos = None
        nb = {}
        for b, rw in enumerate(rows):
            for c, rc in enumerate(rows):
                if rc["kind"] == "native" and unit_of[c] == unit_of[b] and rc["seed"] == rw["seed"]:
                    nb[b] = c
                    break
        eos = self.eos | set(stop or ())
        seqs = [[] for _ in range(B)]
        fin = [False] * B
        info = [dict(edits=[], intended=len([s for s in rw["sites"] if s < cap]) if rw["kind"] != "native" else 0,
                     diverged_at=None, own_entropy=[]) for rw in rows]
        act = list(range(B))
        cur = torch.as_tensor([u["last"] for u in units for _ in u["rows"]], device=dev, dtype=torch.long)[:, None]
        for t in range(cap):
            if not act:
                break
            arows = [rows[b] if not fin[b] else dict(kind="native", sites=frozenset()) for b in act]  # no edits after finish
            need = any(rw["kind"] != "native" and t in rw["sites"] for rw in arows)
            rec_t = {}

            def spec(c, capd, arows=arows, rec_t=rec_t, t=t):
                if c != P:
                    return None
                h1, hD = capd[1], capd[P]
                out = torch.zeros_like(hD)
                for i, rw in enumerate(arows):
                    dl = edit_delta(hD[i], h1[i], rw, t)
                    if dl is None:
                        continue
                    out[i] = dl.to(out.dtype)
                    newv = hD[i].double() + out[i].double()
                    rec_t[i] = dict(t=t, norm_u=float((hD[i].double() - h1[i].double()).norm()),
                                    norm_h=float(hD[i].double().norm()), norm_new=float(newv.norm()),
                                    norm_delta=float(out[i].double().norm()))
                return out
            self.patch.arm(spec if need else None)
            try:
                lg, cache = self.step(cur, cache, mask, pos)
            finally:
                self.patch.disarm()
            lp = F.log_softmax(lg.double(), -1)
            if track:
                track(t, list(act), lg)
            nxt = top_p_sample(lg, [gens[b] for b in act])
            where = {b: i for i, b in enumerate(act)}
            for i, b in enumerate(act):
                n_ = nb.get(b)
                if b in force:
                    if t < len(force[b]):
                        nxt[i] = force[b][t]
                elif rows[b].get("fixed") == "first" and t == 0 and n_ is not None and n_ in where:
                    nxt[i] = nxt[where[n_]]
            for i, b in enumerate(act):
                ent = float(-(lp[i].exp() * lp[i]).sum())
                d = rec_t.get(i)
                if d is not None:
                    n_ = nb.get(b)
                    same = n_ is not None and n_ != b and n_ in where and seqs[b] == seqs[n_]
                    d["js_vs_native"] = float(js_rows(lp[i], lp[where[n_]])) if same else None
                    d["entropy"] = round(ent, 5)
                    info[b]["edits"].append(d)
                if t < 160:
                    info[b]["own_entropy"].append(round(ent, 4))
            was = {b: fin[b] for b in act}  # no-prune mode: finished rows stay in the batch but emit nothing more
            for i, b in enumerate(act):
                if not was[b]:
                    seqs[b].append(nxt[i])
            for b in act:
                n_ = nb.get(b)
                if info[b]["diverged_at"] is None and n_ is not None and n_ != b and seqs[b] != seqs[n_][:len(seqs[b])]:
                    info[b]["diverged_at"] = t
            keep = []
            for i, b in enumerate(act):
                fin[b] = was[b] or nxt[i] in eos
                if not fin[b] or not prune:
                    keep.append(i)
            if not prune and all(fin[b] for b in act):
                break
            if len(keep) < len(act):
                act = [act[i] for i in keep]
                if act:
                    ki = torch.as_tensor(keep, device=dev)
                    select_packed(self.m, cache, ki) if pk else select_cache(cache, ki)
                    if pk:
                        mask, pos = mask[ki], pos[ki]
            if act:
                cur = torch.as_tensor([seqs[b][-1] for b in act], device=dev, dtype=torch.long)[:, None]
                if pk:
                    mask = torch.cat([mask, torch.ones((len(act), 1), dtype=mask.dtype, device=dev)], 1)
                    pos = pos + 1
        if keep_cache is not None:
            keep_cache["cache"], keep_cache["act"] = cache, act
        del cache
        res, b = [], 0
        for u in units:
            ur = []
            for _ in u["rows"]:
                d = dict(seq=seqs[b], fin=fin[b], **info[b])
                d["actual"] = len(d["edits"])
                ur.append(d)
                b += 1
            res.append(ur)
        return res
