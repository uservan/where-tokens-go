"""Phases J-L offline tests (CPU, tiny fixtures, no weights): logit shift / offset alignment, full-vocab JS symmetry
and bounds, causal mask (future-token invariance) on a toy attention, KV slot mapping and pass-1 replacement on a mock
cache, identity edit, unsupported-KV handling, cluster resampling, duplicated seeds / orders, subject leakage rule,
failure scoring and early finishes for L1, restart deduplication.
  PYTHONPATH=src .venv/bin/python tests/test_jkl.py
"""
import json
import math
import os
import sys
import tempfile

import numpy as np
import torch

sys.path.insert(0, "src")

import jkl_arch as A  # noqa: E402
from jkl_common import append_jsonl, done_keys, key, load_jsonl  # noqa: E402


def test_js_symmetry_bounds_and_identity():
    from jkl_hf import metrics_pair
    g = torch.Generator().manual_seed(0)
    a = torch.log_softmax(torch.randn(5, 50, generator=g) * 3, 1)
    b = torch.log_softmax(torch.randn(5, 50, generator=g) * 3, 1)
    nxt = torch.randint(0, 50, (5,), generator=g)
    m1, m2, m0 = metrics_pair(a, b, nxt, [0, 1]), metrics_pair(b, a, nxt, [0, 1]), metrics_pair(a, a, nxt, [0, 1])
    assert np.allclose(m1["js"], m2["js"], atol=1e-6)
    assert (m1["js"] >= 0).all() and (m1["js"] <= math.log(2) + 1e-6).all()
    assert np.allclose(m0["js"], 0, atol=1e-6)
    # disjoint supports reach ln 2
    p = torch.full((1, 4), -1e9); p[0, 0] = 0
    q = torch.full((1, 4), -1e9); q[0, 1] = 0
    mm = metrics_pair(torch.log_softmax(p, 1), torch.log_softmax(q, 1), torch.tensor([0]), [3])
    assert abs(mm["js"][0] - math.log(2)) < 1e-5
    # emitted-token log-prob, rank and flip
    assert np.allclose(m1["lpS"], a.gather(1, nxt[:, None])[:, 0].numpy())
    assert (m0["top1S"] == m0["top1D"]).all() and (m0["rankS"] >= 0).all()
    assert np.allclose(m1["stopS"], a.exp()[:, [0, 1]].sum(1).numpy(), atol=1e-6)


def test_logit_shift_offset_alignment():
    """position j predicts token j+1: a fake runner whose state at j is one-hot(token j+1 'oracle') must score lp=0."""
    import jkl_hf

    class Fake:
        def logp(self, H):
            return torch.log_softmax(H * 50, 1)
    ids = [3, 1, 4, 1, 5, 9, 2, 6]
    n0 = 3
    V = 10
    H = torch.zeros(len(ids), V)
    for j in range(len(ids) - 1):
        H[j, ids[j + 1]] = 1.0  # state at j "knows" token j+1
    f = Fake()
    lp, am = jkl_hf.Runner.lp_tokens(f, H, ids, n0, bs=2)
    assert len(lp) == len(ids) - n0
    assert torch.all(lp > -1e-6), lp
    assert am.tolist() == ids[n0:]
    # an off-by-one (using the token's own state) would fail
    H2 = torch.zeros(len(ids), V)
    for j in range(len(ids)):
        H2[j, ids[j]] = 1.0
    lp2, _ = jkl_hf.Runner.lp_tokens(f, H2, ids, n0, bs=4)
    assert (lp2 < -1).any()


def test_causal_mask_future_invariance_toy():
    torch.manual_seed(0)
    T, d = 7, 4
    x = torch.randn(T, d)
    Wq, Wk, Wv = torch.randn(d, d), torch.randn(d, d), torch.randn(d, d)

    def attn(x):
        q, k, v = x @ Wq, x @ Wk, x @ Wv
        s = q @ k.T / 2
        s = s.masked_fill(torch.triu(torch.ones(T, T, dtype=torch.bool), 1), -1e9)
        return torch.softmax(s, 1) @ v
    y = attn(x)
    x2 = x.clone()
    x2[5:] = torch.randn(2, d)
    y2 = attn(x2)
    assert torch.allclose(y[:5], y2[:5]) and not torch.allclose(y[5:], y2[5:])


def test_cache_index_maps():
    assert A.cache_index("tml", 6, 1) == 6 and A.cache_index("tml", 6, 2) == 24 and A.cache_index("tml", 17, 5) == 24 + 3 * 12 + 11
    assert A.cache_index("dory", 8, 2) == 36 and A.cache_index("dory", 27, 4) == 36 + 2 * 20 + 19
    assert A.cache_index("ouro", 0, 3) == 96
    try:
        A.cache_index("tml", 2, 2)
        raise AssertionError("prelude layer has no pass 2")
    except ValueError:
        pass
    assert A.n_cache_layers("tml", 5) == 24 + 4 * 12 and A.n_cache_layers("dory", 4) == 36 + 3 * 20


class _Lay:
    def __init__(self, k, v):
        self.keys, self.values, self.conv_states = k, v, {}


class _Cache:
    def __init__(self, n, T):
        g = torch.Generator().manual_seed(1)
        self.layers = [_Lay(torch.randn(1, 2, T, 3, generator=g), torch.randn(1, 2, T, 3, generator=g)) for _ in range(n)]


def test_replace_with_pass1_identity_and_restore():
    c = _Cache(A.n_cache_layers("dory", 2), 6)
    snap = A.snapshot(c, "dory", 2)
    K1, V1 = A.pass_kv(c, "dory", 10, 1)
    Kp0 = A.pass_kv(c, "dory", 10, 2)[0].clone()
    A.replace_with_pass1(c, "dory", 10, 2, [0, 2], k=True, v=False)
    Kp, Vp = A.pass_kv(c, "dory", 10, 2)
    assert torch.equal(Kp[..., [0, 2], :], K1[..., [0, 2], :])
    assert torch.equal(Kp[..., [1, 3, 4, 5], :], Kp0[..., [1, 3, 4, 5], :])  # untouched slots incl. the current one
    assert not torch.equal(Vp[..., [0], :], V1[..., [0], :])  # V not touched in a K-only edit
    A.replace_with_pass1(c, "dory", 10, 2, [], k=True, v=True)  # zero selected indices = no-op
    A.restore(c, "dory", snap)
    assert torch.equal(A.pass_kv(c, "dory", 10, 2)[0], Kp0)
    # pass-1 onto pass-1 is an identity edit
    before = A.pass_kv(c, "dory", 10, 1)[0].clone()
    A.replace_with_pass1(c, "dory", 10, 1, [0, 1, 2])
    assert torch.equal(A.pass_kv(c, "dory", 10, 1)[0], before)


def test_unsupported_kv_reported():
    try:
        A.pass_kv(_Cache(36, 4), "dory", 3, 2)  # input layer, no pass 2
        raise AssertionError
    except ValueError:
        pass


def test_cluster_resampling_keeps_clusters_together():
    from i_boot import Joint
    units = [f"q{i}" for i in range(8)]
    J = Joint(units, lambda u: "a" if int(u[1:]) < 4 else "b", lambda u: ("c", int(u[1:]) // 2), b=200, seed=417)
    W = J.W
    for i in range(0, 8, 2):
        assert np.array_equal(W[:, i], W[:, i + 1])  # the two members of a cluster always co-occur
    pt, bs, n, nds = J.stat({u: 1.0 for u in units})
    assert pt == 1.0 and np.allclose(bs, 1.0)


def test_keys_distinguish_seed_order_and_dedup_on_restart():
    k1 = key(lane="l1c", model="tml", qid="x", writer=1, reader=5, seed=12102, cut=512, arm="clean")
    assert k1 != key(lane="l1c", model="tml", qid="x", writer=1, reader=5, seed=12103, cut=512, arm="clean")
    assert k1 != key(lane="l1c", model="tml", qid="x", writer=1, reader=5, seed=12102, cut=512, arm="clean", order="balanced")
    assert k1 == key(lane="l1c", model="tml", qid="x", writer=1, reader=5, seed=12102, cut=512, arm="clean")
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.jsonl")
        append_jsonl(p, [dict(key="a"), dict(key="b")])
        open(p, "a").write('{"key": "c", "cut')  # line cut by a walltime kill
        assert done_keys(p) == {"a", "b"} and len(load_jsonl(p)) == 2


def test_leak_rule():
    from jkl_irepair import leak
    assert leak("so the answer is (C) because")
    assert leak("Thus \\boxed{B}") and not leak("final should include letter in \\boxed{} only")
    assert leak("Option D is correct here")
    assert leak("I'll go with B.")
    assert not leak("Let us examine option C and its premise about cats.")
    assert not leak("The question asks which statement is supported.")


def test_l1_failure_scoring_and_early_finish():
    from jkl_stats_l1 import outcome_at_budget
    gold = "B"
    # correct completion within budget: success; same continuation counted unfinished at a smaller budget
    r = dict(cut=512, n_header=0, ids=list(range(300)), closed=True, n_reason=250, pred="B", finish="stop", n_gen=300)
    assert outcome_at_budget(r, gold, 1024, pred_at=lambda r, n: "B" if n >= 300 else None)[0] == "correct"
    assert outcome_at_budget(r, gold, 640, pred_at=lambda r, n: "B" if n >= 300 else None)[0] == "unfinished"
    # wrong answer earns no success; a shorter wrong response is charged the cap in the token endpoint
    o, tok = outcome_at_budget(r, gold, 1024, pred_at=lambda r, n: "C" if n >= 300 else None)
    assert o == "wrong" and tok == 4608
    # writer finished before the cut: natural answer at actual cost
    o, tok = outcome_at_budget(dict(natural=True, pred="B", n_total=400), gold, 1024)
    assert o == "correct" and tok == 400
    o, tok = outcome_at_budget(dict(natural=True, pred="B", n_total=1400), gold, 1024)
    assert o == "unfinished"


def test_l2_stop_excludes_end_of_reasoning():
    import jkl_kv
    from jkl_common import END

    class T:
        eos_token_id = 11
        def __call__(self, s, add_special_tokens=False):
            return {"input_ids": [99 if s in END.values() else 5]}
    assert jkl_kv.l2_stop_ids(T()) == {11}


def test_adjacent_edit_uses_original_previous_pass():
    import torch
    import jkl_arch as A
    import jkl_kv
    kv = {p: (torch.full((1, 1, 4, 2), float(p)), torch.full((1, 1, 4, 2), float(p))) for p in range(1, 5)}
    old_pk, old_arch = A.pass_kv, A.ARCH.get("dory")
    try:
        A.pass_kv = lambda cache, m, lay, p: kv[p]
        A.ARCH["dory"] = dict(old_arch, core=(0, 1))
        jkl_kv.edit(None, "dory", 4, [0, 1], 4, mode="adjacent")
    finally:
        A.pass_kv, A.ARCH["dory"] = old_pk, old_arch
    assert [float(kv[p][0][0, 0, 0, 0]) for p in range(1, 5)] == [1.0, 1.0, 2.0, 3.0]
    assert float(kv[4][0][0, 0, 3, 0]) == 4.0  # untouched slot


if __name__ == "__main__":
    n = 0
    for name, f in sorted(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            n += 1
            print("ok", name)
    print(f"{n} tests passed")

