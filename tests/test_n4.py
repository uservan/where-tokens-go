"""Phase N lane D, N4 unit tests (CPU): offsets/site alignment, Tap hooked == unhooked, zero-noise identity, future
invariance of the edit, decomposition identities (proj + comp = dz, full replay JS = 0, exact gap identity, rank),
equal-rank random control, entropy pool, resume key stability.
  PYTHONPATH=src .venv/bin/python tests/test_n4.py
"""
import types

import numpy as np
import torch
import torch.nn.functional as F

import n4_common as C
import n4_run as R


def test_candidates_and_classes():
    t = "We have x = 3.\nStep 2: so x = 7 but wait"
    c = C.candidates(t)
    assert all(t[b] == " " or t[b - 1] == "\n" for b in c)
    b_step = t.index("Step")
    assert b_step in c and C.word_class(t, b_step) == "step_start"
    assert C.word_class(t, t.index(" 3.")) == "digit_op"
    assert C.word_class(t, t.index(" but")) == "logical"
    assert C.word_class(t, t.index(" wait")) == "check_revision"
    assert 0 not in c


def test_site_map_requires_token_start_and_prev():
    starts = [0, 2, 5, 9, 12]
    m = C.site_map(starts, 10, [2, 5, 7, 9, 12])
    assert 2 not in m          # token index 1: previous position would be in the wrapper
    assert m[5] == 10 + 2 - 1 and m[9] == 10 + 3 - 1
    assert 7 not in m          # no token starts at 7


def test_select_sites_frozen():
    a = C.select_sites(list(range(100)), "p1", 10)
    assert a == C.select_sites(list(range(100))[::-1], "p1", 10) and len(a) == 10 and a == sorted(a)


def test_truncate_on_whitespace():
    t = "abc " * 3000
    u = C.truncate(t, 100)
    assert len(u) <= 100 and t.startswith(u) and not u.endswith(" ")


class Block(torch.nn.Module):
    def __init__(self, d):
        super().__init__()
        self.lin = torch.nn.Linear(d, d)

    def forward(self, x):  # causal mix: cumulative mean, so later tokens never affect earlier ones
        return x + torch.tanh(self.lin(torch.cumsum(x, 1) / torch.arange(1, x.shape[1] + 1)[None, :, None]))


class Toy(torch.nn.Module):
    def __init__(self, d=16, L=4, V=50):
        super().__init__()
        torch.manual_seed(0)
        self.emb = torch.nn.Embedding(V, d)
        self.layers = torch.nn.ModuleList([Block(d) for _ in range(L)])
        self.body = torch.nn.Identity()

    def forward(self, ids):
        x = self.body(self.emb(ids))
        for L in self.layers:
            x = L(x)
        return x


def test_tap_identity_zero_noise_and_future():
    m = Toy()
    ids = torch.randint(0, 50, (1, 20))
    ref = m(ids)
    tap = R.Tap(m.body, m.layers)
    tap.want = {1, 3}
    out = m(ids)
    assert torch.equal(out, ref)
    assert torch.equal(tap.buf[3], ref[0].float())
    tap.pcall, tap.pfrom, tap.peps, tap.pgen = 1, 5, 0.0, torch.Generator().manual_seed(0)
    assert torch.equal(m(ids), ref)
    tap.peps = 0.2
    o2 = m(ids)
    assert torch.equal(o2[:, :5], ref[:, :5]) and not torch.equal(o2[:, 5:], ref[:, 5:])
    assert tap.applied == 2
    tap.remove()
    assert torch.equal(m(ids), ref)


def fake_model(V=200, d=24, seed=0):
    g = torch.Generator().manual_seed(seed)
    W = torch.randn(V, d, generator=g)
    return types.SimpleNamespace(Weff=W, V=V, z=lambda h: F.linear(h.float(), W))


def test_decompose_identities():
    M = fake_model()
    g = torch.Generator().manual_seed(1)
    hX = torch.randn(6, 24, generator=g)
    hY = hX + 0.3 * torch.randn(6, 24, generator=g)
    lpX, lpY = F.log_softmax(M.z(hX), -1), F.log_softmax(M.z(hY), -1)
    ids = dict(top=lpX.topk(100, 1).indices, deep=lpY.topk(100, 1).indices,
               lab=torch.randint(0, 200, (6, 100), generator=g), fixed=torch.arange(100)[None].expand(6, 100),
               prev=lpY.topk(100, 1).indices, freq=torch.randint(0, 200, (6, 100), generator=g), ent=None)
    d = R.decompose(M, hX, hY, lpX, lpY, ids, torch.Generator().manual_seed(2))
    assert np.allclose(d["gap_err"], 0, atol=1e-4)
    # d = 24 < K - 1: the K = 100 subspace spans everything -> projected-only replay reproduces Y, complement leaves X
    assert np.allclose(d["E_top100"], 1, atol=1e-5) and np.allclose(d["JP_top100"], 0, atol=1e-6)
    assert np.allclose(d["JC_top100"], d["js_XY"], rtol=1e-4, atol=1e-7)
    assert (d["R_top5"] == 4).all() and (d["R_rand5"] == 4).all()
    assert ((d["E_top5"] >= 0) & (d["E_top5"] <= 1 + 1e-6)).all()
    assert "E_ent5" not in d


def test_rank_and_projection_in_high_dim():
    M = fake_model(V=500, d=256)
    g = torch.Generator().manual_seed(3)
    hX = torch.randn(4, 256, generator=g)
    lpX = F.log_softmax(M.z(hX), -1)
    top = lpX.topk(100, 1).indices
    # dz inside the centred top-5 row space -> energy share 1 for top5
    rows = M.Weff[top[:, :5]]
    c = rows - rows.mean(1, keepdim=True)
    dz = c[:, 0] - 0.5 * c[:, 2]
    hY = hX + dz
    lpY = F.log_softmax(M.z(hY), -1)
    d = R.decompose(M, hX, hY, lpX, lpY, dict(top=top), torch.Generator().manual_seed(4))
    assert np.allclose(d["E_top5"], 1, atol=1e-5) and np.allclose(d["JP_top5"], 0, atol=1e-6)
    assert (d["E_rand5"] < .3).all()


def test_entropy_pool_excludes_same_item():
    p = R.EntPool()
    p.add("q1", {"a": (np.array([1.0, 2.0]), np.array([[1, 2], [3, 4]]))})
    assert p.donor("q1", "a", np.array([1.0])) is None
    p.add("q2", {"a": (np.array([5.0]), np.array([[9, 9]]))})
    assert (p.donor("q1", "a", np.array([4.0])) == [[9, 9]]).all()
    for i in range(R.POOL + 5):
        p.add(f"x{i}", {})
    assert len(p.items) == R.POOL


def test_keys_stable():
    assert C.sha(["a", 1]) == C.sha(["a", 1]) and C.sha(["a", 1]) != C.sha(["a", 2])


if __name__ == "__main__":
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
            n += 1
    print(f"{n} tests passed")
