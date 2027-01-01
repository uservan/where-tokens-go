"""Phase P0 offline tests (CPU, tiny randomly initialised HF Dory with the REAL per-loop cache classes: 6 layers,
input 0-1 / recurrent 2-3 / output 4-5, sliding window 8 + full layers, 4 loops; no weights). Deterministic fixtures
that catch cascading overwrites, aliasing, wrong slot maps and read/storage confusion before any GPU run.
  PYTHONPATH=src .venv/bin/python tests/test_p0.py
"""
import copy
import sys

import torch
import torch.nn.functional as F

sys.path.insert(0, "src")
torch.set_grad_enabled(False)

import jkl_arch as A  # noqa: E402
import p0_backend as B  # noqa: E402

NL, S_, E_, D, W = 6, 2, 4, 4, 8


class TinyRunner:
    """mimics jkl_hf.Runner.forward / logp for Dory (final-norm hook, chunked prefill with the native cache)."""

    def __init__(self):
        from transformers import DoryConfig, DoryForCausalLM
        torch.manual_seed(0)
        cfg = DoryConfig(vocab_size=97, hidden_size=32, intermediate_size=64, num_hidden_layers=NL, num_attention_heads=2,
                         num_key_value_heads=1, head_dim=16, sliding_window=W, n_input_layers=2, n_output_layers=2,
                         n_recurrent_loops=D, max_position_embeddings=256)
        cfg._attn_implementation = "sdpa"
        self.model = DoryForCausalLM(cfg).float().eval()
        for p in self.model.parameters():
            p.data.add_(torch.randn_like(p) * 0.05)
        self.m = "dory"
        self.loc = A.locate(self.model, "dory")
        self._h = None
        self.loc["final_norm"].register_forward_hook(lambda mod, i, o: setattr(self, "_h", o))

    def set_depth(self, P):
        self.loc["text"].config.n_recurrent_loops = P

    def forward(self, ids, P, chunk=2048, cache=None, loop=False):
        self.set_depth(P)
        x = torch.as_tensor(ids)[None]
        hs = []
        for s in range(0, x.shape[1], chunk):
            out = self.model(input_ids=x[:, s:s + chunk], use_cache=True, cache=cache, logits_to_keep=1)
            cache = out.cache
            hs.append(self._h[0])
        return torch.cat(hs), cache, None

    def logp(self, H):
        return F.log_softmax(A.readout(self.model, "dory", H, fp32=True), dim=-1)


_ARCH0 = dict(A.ARCH["dory"])
A.ARCH["dory"].update(core=(S_, E_), n_layers=NL, full_layers=[3, 5], sliding_window=W)
be = object.__new__(B.Backend)
be.m, be.R = "dory", TinyRunner()
be.loc = be.R.loc


def ids_of(n, s):
    g = torch.Generator().manual_seed(s)
    return torch.randint(4, 97, (n,), generator=g).tolist()


PRE = ids_of(14, 5)       # short: every layer holds every position
LONG = ids_of(23, 7)      # n = 22 > window: sliding layers hold the last 7 slots
A_ = ids_of(3, 11)
B_ = ids_of(4, 12)


def test_maps():
    for m in ("tml", "ouro"):
        for P in range(1, 6 if m == "tml" else 5):
            cm = B.cache_map(m, P)
            assert len(cm) == A.n_cache_layers(m, P)
            rm = B.reads_map(m, P)
            s, e = A.ARCH[m]["core"]
            assert all(r["reads_idx"] == r["writes_idx"] for r in rm)
            assert sum(1 for r in rm if r["pass_"] is not None) == P * (e - s)
    cm = B.cache_map("dory", D)
    assert len(cm) == NL + (D - 1) * (E_ - S_)
    assert {x["attn"] for x in cm if x["layer"] in (3, 5)} == {"full"}


def test_identity_exact_zero():
    pre = be.prefill(PRE, D)
    nat = be.margin(pre, A_, B_)
    for kv in ("kv", "k", "v"):
        c = be.rolled(pre, B.rollback_ops("dory", D, D, range(pre.n), kv=kv))
        assert B.max_storage_diff(c, pre.cache, "dory", D) == 0.0
        ed = be.margin(pre, A_, B_, cache=c)
        assert ed["lp_a"] == nat["lp_a"] and ed["lp_b"] == nat["lp_b"], (ed, nat)
    c = be.rolled(pre, B.rollback_ops("dory", D, 1, []))  # empty position set
    assert be.margin(pre, A_, B_, cache=c)["margin"] == nat["margin"]


def test_rollback_changes_and_targets_only_requested_slots():
    pre = be.prefill(PRE, D)
    pos = [1, 4, 9]
    c = be.rolled(pre, B.rollback_ops("dory", D, 2, pos))
    for e in B.cache_map("dory", D):
        (K0, V0), (K1, V1) = B.kv_at(pre.cache, "dory", e["idx"]), B.kv_at(c, "dory", e["idx"])
        dk = (K0 - K1).abs().amax(dim=(0, 1, 3))
        dv = (V0 - V1).abs().amax(dim=(0, 1, 3))
        off = pre.n - K0.shape[-2]
        changed = {off + x for x in torch.nonzero(dk + dv).flatten().tolist()}
        if e["role"] != "core" or e["pass_"] <= 2:
            assert not changed, e
        else:  # passes 3, 4 <- native pass 2 at exactly pos
            assert changed <= set(pos) and changed, (e, changed)
            K2, _ = B.kv_at(pre.cache, "dory", A.cache_index("dory", e["layer"], 2))
            sl = B.slots_of(K1, pre.n, pos)
            assert torch.equal(K1[..., sl, :], K2[..., sl, :])
    assert be.margin(pre, A_, B_, cache=c)["margin"] != be.margin(pre, A_, B_)["margin"]


def test_no_cascade_no_alias_restore():
    pre = be.prefill(PRE, D)
    fp0 = B.storage_fingerprint(pre.cache, "dory", D)
    nat = be.branch(pre, A_)
    c = be.rolled(pre, B.prev_pass_ops("dory", D, range(pre.n)))
    for l in range(S_, E_):  # pass 3 holds NATIVE pass 2 (not pass 1, which an in-place cascade would give)
        K3, _ = B.kv_at(c, "dory", A.cache_index("dory", l, 3))
        K2n, _ = B.kv_at(pre.cache, "dory", A.cache_index("dory", l, 2))
        K1n, _ = B.kv_at(pre.cache, "dory", A.cache_index("dory", l, 1))
        assert torch.equal(K3, K2n) and not torch.equal(K3, K1n)
    try:
        B.edit_kv(c, c, "dory", B.prev_pass_ops("dory", D, [0]), pre.n)
        raise AssertionError("donor is cache must raise")
    except ValueError:
        pass
    be.branch(pre, A_, cache=c)
    assert B.storage_fingerprint(pre.cache, "dory", D) == fp0  # donor / native untouched by edit and branches
    again = be.branch(pre, A_)
    assert again["lp"] == nat["lp"]  # restore: native rescoring is bit-identical
    c2 = B.clone(c)
    B.edit_kv(c2, pre.cache, "dory", B.rollback_ops("dory", D, 1, range(pre.n)), pre.n)
    assert B.max_storage_diff(c, c2, "dory", D) > 0  # copies are independent
    # restore an edited copy from the immutable native snapshot through the same op path -> exact native
    B.edit_kv(c2, pre.cache, "dory", B.rollback_ops("dory", D, D, range(pre.n)), pre.n)
    assert B.max_storage_diff(c2, pre.cache, "dory", D) == 0.0


def test_guards():
    pre = be.prefill(PRE, D)
    for bad in (lambda: B.rollback_ops("dory", D, 1, [0], layers=[0]),
                lambda: B.edit_kv(B.clone(pre.cache), pre.cache, "dory", B.rollback_ops("dory", D, 1, [pre.n]), pre.n),
                lambda: B.rollback_ops("dory", D, 0, [0])):
        try:
            bad()
            raise AssertionError("must raise")
        except ValueError:
            pass


def test_sliding_slot_map():
    pre = be.prefill(LONG, D)
    assert pre.n == 22
    old = [0, 3, 10]           # older than the window: invisible to sliding layers
    c = be.rolled(pre, B.rollback_ops("dory", D, 1, old))
    for e in B.cache_map("dory", D):
        if e["role"] != "core" or e["pass_"] == 1:
            continue
        K0, _ = B.kv_at(pre.cache, "dory", e["idx"])
        K1, _ = B.kv_at(c, "dory", e["idx"])
        if e["attn"] == "sliding":
            assert K0.shape[-2] == W - 1 and torch.equal(K0, K1)
        else:
            assert K0.shape[-2] == pre.n and not torch.equal(K0, K1)
    new = [20, 21]
    c = be.rolled(pre, B.rollback_ops("dory", D, 1, new))
    sl = [e for e in B.cache_map("dory", D) if e["role"] == "core" and e["pass_"] > 1 and e["attn"] == "sliding"]
    assert any(not torch.equal(B.kv_at(c, "dory", e["idx"])[0], B.kv_at(pre.cache, "dory", e["idx"])[0]) for e in sl)


def test_cached_vs_oneshot_and_future_invariance():
    for ids in (PRE, LONG):
        pre = be.prefill(ids, D)
        r = be.branch(pre, A_)
        H = be.R.forward(ids + A_[:-1], D, chunk=len(ids) + 10)[0]
        L = be.R.logp(H[len(ids) - 1:].float())
        ref = L.gather(1, torch.as_tensor(A_)[:, None])[:, 0]
        assert max(abs(a - float(b)) for a, b in zip(r["lp"], ref)) < 1e-4
        r2 = be.branch(pre, A_[:2])  # future tokens of the candidate do not affect earlier scores
        assert max(abs(a - b) for a, b in zip(r2["lp"], r["lp"][:2])) < 1e-5
        assert be.branch(pre, A_)["lp"] == r["lp"]  # repeat exactly


def test_edited_incremental_vs_one_forward():
    pre = be.prefill(LONG, D)
    c = be.rolled(pre, B.rollback_ops("dory", D, 1, range(pre.n)))
    one = be.branch(pre, B_, cache=c)
    cc = B.clone(c)
    feed = [pre.last] + B_[:-1]
    inc = []
    for i, t in enumerate(feed):
        H, cc = be.forward_feed(pre, [t], cc)
        inc.append(float(be.R.logp(H[-1:].float())[0, B_[i]]))
    assert max(abs(a - b) for a, b in zip(inc, one["lp"])) < 1e-4


def test_read_override():
    pre = be.prefill(LONG, D)
    nat = be.branch(pre, A_[:1])
    idx = [A.cache_index("dory", l, p) for l in range(S_, E_) for p in range(2, D + 1)]
    pos = list(range(pre.n))
    same = {i: dict(K=B.kv_at(pre.cache, "dory", i)[0], V=B.kv_at(pre.cache, "dory", i)[1], positions=pos) for i in idx}
    assert be.branch(pre, A_[:1], reads=same)["lp"] == nat["lp"]  # identity through the read path
    p1 = {A.cache_index("dory", l, p): dict(K=B.kv_at(pre.cache, "dory", A.cache_index("dory", l, 1))[0],
                                            V=B.kv_at(pre.cache, "dory", A.cache_index("dory", l, 1))[1], positions=pos)
          for l in range(S_, E_) for p in range(2, D + 1)}
    fp0 = B.storage_fingerprint(pre.cache, "dory", D)
    rd = be.branch(pre, A_[:1], reads=p1, keep_cache=True)
    st = be.branch(pre, A_[:1], cache=be.rolled(pre, B.rollback_ops("dory", D, 1, pos)))
    assert abs(rd["lp"][0] - st["lp"][0]) < 1e-6 and rd["lp"] != nat["lp"]  # one-token branch: read == storage edit
    for i in idx:  # storage of the branch copy kept the NATIVE history (read-only override)
        K0, Kb = B.kv_at(pre.cache, "dory", i)[0], B.kv_at(rd["cache"], "dory", i)[0]
        if K0.shape[-2] == pre.n:  # full layer: n historical slots + the query's own
            assert Kb.shape[-2] == pre.n + 1 and torch.equal(Kb[..., :pre.n, :], K0)
        else:  # sliding layer: window shifted by one
            assert torch.equal(Kb[..., :-1, :], K0[..., 1:, :])
    assert B.storage_fingerprint(pre.cache, "dory", D) == fp0


def test_qswap():
    pre = be.prefill(PRE, D)
    nat = be.branch(pre, A_)
    q = B.QSwap(be, 3)
    q.arm(replace={p: p for p in range(1, D + 1)})  # self-replacement
    r = be.branch(pre, A_)
    q.disarm()
    assert r["lp"] == nat["lp"] and q.calls == D
    q.arm(replace={D: 1}, positions=[0])  # pass-D query of the query position <- pass-1 query (same forward)
    r = be.branch(pre, A_)
    q.disarm()
    assert r["lp"] != nat["lp"]
    q.remove()
    assert be.branch(pre, A_)["lp"] == nat["lp"]


def test_ouro_layout_fixture():
    """Ouro official cache layout (flat key_cache / value_cache lists, index (p-1)*48 + l) on a fake object."""
    class UT:
        pass
    P, n = 3, 5
    c = UT()
    g = torch.Generator().manual_seed(3)
    c.key_cache = [torch.randn(1, 2, n, 4, generator=g) for _ in range(48 * P)]
    c.value_cache = [torch.randn(1, 2, n, 4, generator=g) for _ in range(48 * P)]
    d = copy.deepcopy(c)
    e = B.clone(c)
    B.edit_kv(e, d, "ouro", B.rollback_ops("ouro", P, 1, [1, 3], layers=[0, 47]), n)
    for p in (2, 3):
        for l in (0, 47):
            i = A.cache_index("ouro", l, p)
            assert torch.equal(e.key_cache[i][..., [1, 3], :], d.key_cache[l][..., [1, 3], :])
            assert torch.equal(e.key_cache[i][..., [0, 2, 4], :], d.key_cache[i][..., [0, 2, 4], :])
        assert torch.equal(e.key_cache[A.cache_index("ouro", 5, p)], d.key_cache[A.cache_index("ouro", 5, p)])
    assert all(torch.equal(x, y) for x, y in zip(c.key_cache, d.key_cache))  # source untouched
    assert len(B.cache_map("ouro", 4)) == 192 and B.rollback_ops("ouro", 4, 4, [0])[0].donor_pass == 2


if __name__ == "__main__":
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            n += 1
            print("ok", k)
    A.ARCH["dory"].clear()
    A.ARCH["dory"].update(_ARCH0)
    print(f"all {n} P0 tests passed")
