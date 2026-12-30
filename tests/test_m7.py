"""Phase M7 offline tests (CPU, toy looped model, no weights): per-pass hook capture, identity exactness, rollback
arithmetic, random-direction norm equality, norm preservation, reverse injection, cache integrity after the patched
forward (prior positions / upstream layers unchanged, downstream changed), no future-text dependence, common random
numbers in sampling, failure-penalized scoring, resume by key.
  PYTHONPATH=src .venv/bin/python tests/test_m7.py
"""
import math
import os
import sys
import tempfile

import torch

sys.path.insert(0, "src")

torch.set_grad_enabled(False)
import m7_run as M  # noqa: E402
from m7_common import append_jsonl, done_keys, key  # noqa: E402


class _Lay:
    def __init__(self):
        self.keys = self.values = None


class ToyCache:
    def __init__(self, n):
        self.layers = [_Lay() for _ in range(n)]

    def batch_select_indices(self, ix):
        for l in self.layers:
            if l.keys is not None:
                l.keys, l.values = l.keys[ix], l.values[ix]

    def batch_repeat_interleave(self, B):
        for l in self.layers:
            if l.keys is not None:
                l.keys = l.keys.repeat_interleave(B, 0)
                l.values = l.values.repeat_interleave(B, 0)


class Block(torch.nn.Module):
    def __init__(self, d, g):
        super().__init__()
        self.q, self.k, self.v, self.o = (torch.nn.Parameter(torch.randn(d, d, generator=g, dtype=torch.float64) * .4)
                                          for _ in range(4))

    def forward(self, h, lay):
        k, v = h @ self.k, h @ self.v
        lay.keys = k if lay.keys is None else torch.cat([lay.keys, k], 1)
        lay.values = v if lay.values is None else torch.cat([lay.values, v], 1)
        T, off = h.shape[1], lay.keys.shape[1] - h.shape[1]
        sc = (h @ self.q) @ lay.keys.transpose(1, 2) / math.sqrt(h.shape[-1])
        mask = torch.arange(off + T)[None, :] > torch.arange(off, off + T)[:, None]
        sc = sc.masked_fill(mask[None], float("-inf"))
        return h + torch.tanh(torch.softmax(sc, -1) @ lay.values @ self.o)


class Toy(torch.nn.Module):
    """3 physical layers all looped P times (per-pass KV like Dory's layout: index (p-1)*3 + l), head after the loop."""

    def __init__(self, P=4, V=11, d=6, seed=0):
        super().__init__()
        g = torch.Generator().manual_seed(seed)
        self.P, self.n = P, 3
        self.E = torch.nn.Parameter(torch.randn(V, d, generator=g, dtype=torch.float64))
        self.layers = torch.nn.ModuleList([Block(d, g) for _ in range(3)])
        self.W = torch.nn.Parameter(torch.randn(d, V, generator=g, dtype=torch.float64))

    def forward(self, ids, cache=None):
        cache = cache or ToyCache(self.n * self.P)
        h = self.E[ids]
        for p in range(1, self.P + 1):
            for l, blk in enumerate(self.layers):
                h = blk(h, cache.layers[(p - 1) * self.n + l])
        return torch.log_softmax(h @ self.W, -1), cache


def _patched_last(model, ids, rows, mid=1):
    """prefix[:-1] at B=1, repeat cache, last token for all rows with the hook on layer `mid`."""
    patch = M.SitePatch(model.layers[mid])
    _, c1 = model(torch.as_tensor([ids[:-1]]))
    c = M.repeat_cache(c1, len(rows))
    patch.arm(M.rollback_spec(rows, model.P))
    lp, c = model(torch.full((len(rows), 1), ids[-1]), c)
    patch.disarm()
    return lp[:, -1], c, patch


def test_identity_exact_and_rollback_arithmetic():
    torch.manual_seed(0)
    m = Toy()
    ids = [1, 4, 2, 7, 3, 9, 5]
    d = m.E.shape[1]
    rows = [dict(kind="native", alpha=0.), dict(kind="identity", alpha=0.), dict(kind="rollback", alpha=1.),
            dict(kind="random", alpha=1., rvec=M.unit_random(d, 417001, "q")),
            dict(kind="rollback", alpha=1., normpres=True), dict(kind="rollback", alpha=.5)]
    lp, c, patch = _patched_last(m, ids, rows)
    # the hook fired once per pass
    assert sorted(k for k in patch.cap if isinstance(k, int)) == [1, 2, 3, 4]
    assert torch.equal(lp[1], lp[0])  # identity == native exactly
    one, _ = m(torch.as_tensor([ids]))
    assert torch.allclose(lp[0], one[0, -1], atol=1e-12)  # chunked + repeated cache == one-shot
    h1, hD, new = patch.cap[1], patch.cap[4], patch.new[4]
    assert torch.allclose(new[2], h1[2], atol=1e-12)  # alpha 1 rollback lands on the pass-1 state
    u = hD[0] - h1[0]
    assert abs(float((new[3] - hD[3]).norm()) - float(u.norm())) < 1e-10  # random: identical displacement norm
    assert abs(float(new[4].norm()) - float(hD[4].norm())) < 1e-10  # norm preserving
    assert torch.allclose(new[5], hD[5] - .5 * u, atol=1e-12)  # dose
    assert (lp[2] - lp[0]).abs().max() > 1e-6  # the patch reaches the output


def test_cache_integrity_after_patch():
    m = Toy()
    ids = [3, 1, 4, 1, 5, 9, 2, 6]
    mid = 1
    rows = [dict(kind="native", alpha=0.), dict(kind="rollback", alpha=1.)]
    _, c, _ = _patched_last(m, ids, rows, mid)
    for i, lay in enumerate(c.layers):
        p, l = i // 3 + 1, i % 3
        K = lay.keys
        assert torch.equal(K[0, :-1], K[1, :-1]), i  # earlier positions untouched in every layer
        downstream = p == m.P and l > mid
        same = torch.equal(K[0, -1], K[1, -1])
        assert same != downstream, (i, same, downstream)  # only layers after the site (pass D) rewrite this slot


def test_no_future_text_dependence_and_reverse_injection():
    m = Toy()
    ids = [2, 2, 7, 1, 8]
    rows = [dict(kind="native", alpha=0.), dict(kind="rollback", alpha=1.)]
    a, _, _ = _patched_last(m, ids, rows)
    b, _, _ = _patched_last(m, ids, rows)
    assert torch.equal(a, b)  # deterministic, depends only on the prefix
    # reverse: S run (P=1 model sharing weights) + alpha (h_D - h_S) at pass 1; alpha 1 reaches h_D exactly
    mD = Toy(P=4)
    patch = M.SitePatch(mD.layers[1])
    patch.arm(M.rollback_spec([dict(kind="native", alpha=0.)], 4))
    mD(torch.as_tensor([ids]))
    patch.disarm()
    hD = patch.cap[4][0]
    mS = Toy(P=1)
    pS = M.SitePatch(mS.layers[1])
    rows = [dict(kind="native", alpha=0.), dict(kind="inject", alpha=1., hD=hD), dict(kind="inject", alpha=.5, hD=hD),
            dict(kind="rand_inject", alpha=1., hD=hD, rvec=M.unit_random(6, 417002, "q"))]
    _, c1 = mS(torch.as_tensor([ids[:-1]]))
    pS.arm(M.inject_spec(rows))
    mS(torch.full((4, 1), ids[-1]), M.repeat_cache(c1, 4))
    pS.disarm()
    hS = pS.cap[1][0]
    assert torch.allclose(pS.new[1][1], hD, atol=1e-12)
    assert torch.allclose(pS.new[1][2], hS + .5 * (hD - hS), atol=1e-12)
    assert abs(float((pS.new[1][3] - hS).norm()) - float((hD - hS).norm())) < 1e-10


def test_common_random_numbers_sampling():
    lg = torch.randn(3, 50, generator=torch.Generator().manual_seed(1)) * 3
    lg[2] = lg[0]
    g = [torch.Generator().manual_seed(7) for _ in range(3)]
    out = [M.top_p_sample(lg, g) for _ in range(20)]
    assert all(o[0] == o[2] for o in out)  # same logits + same seed -> same draws (CRN across arms)
    full = torch.softmax(lg[0] / .6, -1).sort(descending=True)
    nucleus = set(full.indices[(full.values.cumsum(0) - full.values) < .95].tolist())
    assert all(o[0] in nucleus for o in out)


def test_failure_penalized_scoring_and_resume():
    import m7_stats as S
    rows = [dict(correct=True, finished=True, n_suffix=300), dict(correct=False, finished=True, n_suffix=100),
            dict(correct=True, finished=False, n_suffix=2048)]
    assert [S.fp_cost(r, 2048) for r in rows] == [300, 2048, 2048]
    assert S.fp_cost(dict(correct=True, finished=True, n_suffix=1500), 1024) == 1024  # success by a smaller cap
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.jsonl")
        k = key(lane="m7", block="B", model="dory", qid="q1", cap=2048)
        append_jsonl(p, [dict(key=k)])
        with open(p, "a") as fh:
            fh.write('{"key": "trunc')  # walltime-killed partial line is ignored
        assert done_keys(p) == {k}
        assert key(lane="m7", block="B", model="dory", qid="q1", cap=4096) != k


class _Out:
    def __init__(self, cache):
        self.cache = cache


class _HFish(torch.nn.Module):
    """wrap Toy with the HF call convention used by m7_run.Engine (input_ids / cache kwargs, final state via R._h)."""

    def __init__(self, toy, R):
        super().__init__()
        self.toy, self.R = toy, R
        self.lm_head = torch.nn.Linear(toy.W.shape[0], toy.W.shape[1], bias=False, dtype=torch.float64)
        self.lm_head.weight.data = toy.W.data.T.clone()
        self.device = torch.device("cpu")

    def forward(self, input_ids, cache=None, use_cache=True, logits_to_keep=1):
        cache = cache or ToyCache(self.toy.n * self.toy.P)
        h = self.toy.E[input_ids]
        for p in range(1, self.toy.P + 1):
            for l, blk in enumerate(self.toy.layers):
                h = blk(h, cache.layers[(p - 1) * self.toy.n + l])
        self.R._h = h
        return _Out(cache)


class _R:
    def __init__(self, toy):
        self.m, self._h = "toy", None
        self.model = _HFish(toy, self)
        self.loc = dict(layers=list(toy.layers), lm_head=self.model.lm_head)

    def set_depth(self, P):
        pass


def test_decode_pruning_matches_full_batch():
    toy = Toy(P=3, V=11)
    R = _R(toy)
    E = M.Engine.__new__(M.Engine)
    E.R, E.m, E.S, E.D, E.mid, E.eos = R, "toy", 1, 3, 1, 10
    E.patch = M.SitePatch(toy.layers[1])
    ids = [1, 4, 2, 7, 3]
    rows = [dict(kind="native", alpha=0.), dict(kind="identity", alpha=0.), dict(kind="rollback", alpha=1.),
            dict(kind="rollback", alpha=.5)]
    outs = []
    for prune in (True, False):
        g = [torch.Generator().manual_seed(b) for b in range(4)]
        lg, c, _, _ = E.last(E.prefill(ids[:-1], 3), ids[-1], 3, 4, M.rollback_spec(rows, 3))
        outs.append(E.decode(c, M.top_p_sample(lg, g), g, 40, 3, prune=prune, stop={3, 5})[0])
    assert outs[0] == outs[1]
    assert len({len(x) for x in outs[0]}) > 1  # rows really left the batch at different steps


def test_select_cache_prunes_linear_attention_states():
    """HF linear-attention cache layers (TML) inherit DynamicLayer.batch_select_indices, which prunes keys/values only;
    select_cache must also prune conv/recurrent states so every row keeps its own state."""
    from transformers.cache_utils import DynamicCache, LinearAttentionAndFullAttentionLayer
    c = DynamicCache()
    lay = LinearAttentionAndFullAttentionLayer()
    lay.keys = torch.arange(4.0).view(4, 1, 1, 1).repeat(1, 2, 3, 2)
    lay.values = lay.keys.clone()
    lay.is_initialized = True
    lay.conv_states[0] = torch.arange(4.0).view(4, 1, 1).repeat(1, 5, 3)
    lay.is_conv_states_initialized[0] = True
    c.layers = [lay]
    idx = torch.tensor([0, 2, 3])
    M.select_cache(c, idx)
    assert lay.keys.shape[0] == 3 and lay.conv_states[0].shape[0] == 3
    assert torch.equal(lay.conv_states[0][:, 0, 0], torch.tensor([0.0, 2.0, 3.0]))
    assert torch.equal(lay.keys[:, 0, 0, 0], torch.tensor([0.0, 2.0, 3.0]))
    M.select_cache(c, torch.tensor([1]))
    assert float(lay.conv_states[0][0, 0, 0]) == 2.0 and float(lay.keys[0, 0, 0, 0]) == 2.0


if __name__ == "__main__":
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
            n += 1
    print(f"{n} tests passed")
