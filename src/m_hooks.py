"""Phase M native hooks (lane C): read-only capture of every core layer at every pass, plus single-site branch patches.

Per decoder-layer call (layer l, pass p; pre/post layers have pass 1 only) at selected absolute positions:
  resid_in     residual stream entering the layer
  attn_branch  actual attention-branch output as it enters the residual update
               Dory: post_attention_layernorm(attn)   Ouro: input_layernorm_2(attn)
  h_mid        residual after the attention update (input of the MLP half)
  mlp_branch   actual MLP-branch output  Dory: post_feedforward_layernorm(mlp)  Ouro: post_attention_layernorm_2(mlp)
  out          residual leaving the layer
plus (Dory only, needed for exact reconstruction of the nGPT interpolation residual) x_n = input_layernorm(resid_in)
and h_mid_n = pre_feedforward_layernorm(h_mid).

Residual algebra (verified per architecture by `reconstruct`):
  Ouro (sandwich, additive):  h_mid = resid_in + attn_branch ;  out = h_mid + mlp_branch
  Dory (unit-sphere interp.): h_mid = x_n + r1 * (attn_branch - x_n) ;  out = h_mid_n + r2 * (mlp_branch - h_mid_n)
        with r1 = |lambda_1 * lambda_scale|, r2 = |lambda_2 * lambda_scale|  (modeling_dory.py DoryDecoderLayer)
The actual residual-stream updates are attn_update = h_mid - resid_in and mlp_update = out - h_mid (they include the
normalization for Dory; the branch outputs above are the raw branch vectors).
Loop exit of pass p = `out` of the last core layer at pass p (Dory; Ouro additionally normalizes it: the normalized
step state is what feeds the next step and the readout, captured by jkl_hf.Runner._steps).

Hooks never modify tensors unless a Patch is armed; tests/test_m_hooks.py checks hooked == unhooked bitwise.
Position bookkeeping: a forward pre-hook on the text model sets the absolute offset of each call (0 when no cache is
passed, else the running length), so chunked prefill and incremental decode map to absolute indices. Index convention:
the state at position j predicts token j+1.
TML is not mapped here until lane B validates a TML backend (outputs/phase_m/manifest/tml_backend.json).
"""
import torch

SPEC = {
    "dory": dict(kind="interp", x_n="input_layernorm", attn_branch="post_attention_layernorm",
                 mid="pre_feedforward_layernorm", mlp_branch="post_feedforward_layernorm"),
    "ouro": dict(kind="add", attn_branch="input_layernorm_2", mid="post_attention_layernorm",
                 mlp_branch="post_attention_layernorm_2"),
}
NAMES = ("resid_in", "attn_branch", "h_mid", "mlp_branch", "out")


def _t(o):
    return o[0] if isinstance(o, tuple) else o


class Capture:
    """Read-only capture at absolute `sites` (list of ints) for one sequence at a time.
    After a full forward: self.buf[(layer, pass, name)] -> fp32 tensor [n_sites, d] (rows of sites never seen stay 0
    and are flagged in self.seen)."""

    def __init__(self, model, layers, key, sites=(), names=NAMES, text=None):
        if key not in SPEC:
            raise ValueError(f"no hook map for {key}")
        self.key, self.spec, self.layers = key, SPEC[key], list(layers)
        self.names = tuple(names) + (("x_n", "h_mid_n") if SPEC[key]["kind"] == "interp" else ())
        self.handles, self.patches = [], []
        self.enabled = True
        self.offset, self.seen_len = 0, 0
        self.cnt = [0] * len(self.layers)
        self.calls = {}  # (layer, pass) -> number of chunk calls (sanity)
        self.text = text
        self.set_sites(sites)
        self._install()

    # ---- bookkeeping
    def set_sites(self, sites):
        self.sites = [int(s) for s in sites]
        self.buf, self.seen = {}, {}
        self._sites_t = None

    def _local(self, T, dev):
        """(rows into the site list, local positions in this call) for sites inside [offset, offset + T)."""
        if self._sites_t is None or self._sites_t.device != dev:
            self._sites_t = torch.as_tensor(self.sites, device=dev, dtype=torch.long)
        s = self._sites_t
        m = (s >= self.offset) & (s < self.offset + T)
        rows = m.nonzero()[:, 0]
        return rows, s[rows] - self.offset

    def _store(self, li, name, x):
        if not self.enabled or not self.sites:
            return
        p = self.cnt[li]
        rows, loc = self._local(x.shape[1], x.device)
        if len(rows) == 0:
            return
        k = (li, p, name)
        if k not in self.buf:
            self.buf[k] = torch.zeros(len(self.sites), x.shape[-1], device=x.device, dtype=torch.float32)
            self.seen[k] = torch.zeros(len(self.sites), device=x.device, dtype=torch.bool)
        self.buf[k][rows] = x[0, loc].float()
        self.seen[k][rows] = True

    def _patch(self, li, name, out):
        """armed patches: replace out[0, pos] of branch `name` at (layer, pass) by a vector (or fn(old) -> new)."""
        hit = [q for q in self.patches if q["layer"] == li and q["pass"] == self.cnt[li] and q["name"] == name
               and self.offset <= q["pos"] < self.offset + out.shape[1]]
        if not hit:
            return None
        out = out.clone()
        for q in hit:
            j = q["pos"] - self.offset
            old = out[0, j]
            new = q["fn"](old) if "fn" in q else q["vec"]
            out[0, j] = new.to(out.dtype)
            q["applied"] = q.get("applied", 0) + 1
        return out

    # ---- hooks
    def _install(self):
        H = self.handles
        if self.text is not None:
            H.append(self.text.register_forward_pre_hook(self._pre_text, with_kwargs=True))
        for li, L in enumerate(self.layers):
            H.append(L.register_forward_pre_hook(self._mk_pre(li), with_kwargs=True))
            H.append(L.register_forward_hook(self._mk_post(li)))
            sp = self.spec
            if sp["kind"] == "interp":
                H.append(getattr(L, sp["x_n"]).register_forward_hook(self._mk_out(li, "x_n")))
                H.append(getattr(L, sp["mid"]).register_forward_hook(self._mk_mid(li, both=True)))
            else:
                H.append(getattr(L, sp["mid"]).register_forward_hook(self._mk_mid(li, both=False)))
            H.append(getattr(L, sp["attn_branch"]).register_forward_hook(self._mk_out(li, "attn_branch", patch=True)))
            H.append(getattr(L, sp["mlp_branch"]).register_forward_hook(self._mk_out(li, "mlp_branch", patch=True)))

    def _pre_text(self, mod, args, kwargs):
        c = kwargs.get("cache", kwargs.get("past_key_values"))
        ids = kwargs.get("input_ids", args[0] if args else None)
        T = ids.shape[1] if ids is not None else kwargs["inputs_embeds"].shape[1]
        if c is None:
            self.seen_len = 0
        else:  # the model itself derives position ids from the cache length (also after a snapshot restore)
            try:
                self.seen_len = int(c.get_seq_length())
            except Exception:
                pass
        self.offset = self.seen_len
        self.seen_len += T
        self.cnt = [0] * len(self.layers)

    def _mk_pre(self, li):
        def f(mod, args, kwargs):
            self.cnt[li] += 1
            self.calls[(li, self.cnt[li])] = self.calls.get((li, self.cnt[li]), 0) + 1
            x = args[0] if args else kwargs["hidden_states"]
            self._store(li, "resid_in", x)
        return f

    def _mk_post(self, li):
        def f(mod, args, out):
            self._store(li, "out", _t(out))
        return f

    def _mk_out(self, li, name, patch=False):
        def f(mod, args, out):
            o = _t(out)
            new = self._patch(li, name, o) if patch and self.patches else None
            self._store(li, name, new if new is not None else o)
            return new
        return f

    def _mk_mid(self, li, both):
        def f(mod, args, out):
            self._store(li, "h_mid", args[0])
            if both:
                self._store(li, "h_mid_n", _t(out))
        return f

    def remove(self):
        for h in self.handles:
            h.remove()
        self.handles = []

    # ---- checks
    def reconstruct(self, rates=None):
        """max relative reconstruction error of the residual algebra over captured (layer, pass) cells.
        rates: Dory {layer: (r1, r2)} fp32 tensors [d]."""
        worst, n = 0.0, 0
        for (li, p, nm), _ in list(self.buf.items()):
            if nm != "out":
                continue
            g = lambda x: self.buf[(li, p, x)]
            ok = self.seen[(li, p, "out")]
            if not ok.any():
                continue
            if self.spec["kind"] == "add":
                e1 = (g("resid_in") + g("attn_branch") - g("h_mid"))[ok].norm(dim=-1) / g("h_mid")[ok].norm(dim=-1).clamp_min(1e-12)
                e2 = (g("h_mid") + g("mlp_branch") - g("out"))[ok].norm(dim=-1) / g("out")[ok].norm(dim=-1).clamp_min(1e-12)
            else:
                r1, r2 = rates[li]
                e1 = (g("x_n") + r1 * (g("attn_branch") - g("x_n")) - g("h_mid"))[ok].norm(dim=-1) / g("h_mid")[ok].norm(dim=-1).clamp_min(1e-12)
                e2 = (g("h_mid_n") + r2 * (g("mlp_branch") - g("h_mid_n")) - g("out"))[ok].norm(dim=-1) / g("out")[ok].norm(dim=-1).clamp_min(1e-12)
            worst = max(worst, float(e1.max()), float(e2.max()))
            n += 1
        return worst, n


def dory_rates(layers):
    return {li: ((L.lambda_1.float() * L.lambda_scale).abs(), (L.lambda_2.float() * L.lambda_scale).abs())
            for li, L in enumerate(layers)}


def passes_of(key, layer, depth, core):
    s, e = core
    return list(range(1, depth + 1)) if s <= layer < e else [1]


__all__ = ["SPEC", "NAMES", "Capture", "dory_rates", "passes_of"]
