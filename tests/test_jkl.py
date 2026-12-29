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

class _ToyLayer:
    def __init__(self, d):
        self.keys = torch.zeros(1, 1, 0, d, dtype=torch.float64)
        self.values = torch.zeros(1, 1, 0, d, dtype=torch.float64)


class _ToyCache:
    def __init__(self, P, d):
        self.layers = [_ToyLayer(d) for _ in range(P)]


def _toy_loop(P=3, V=13, d=8, seed=0):
    """tiny looped attention model with one shared layer and a per-pass KV cache laid out like Dory/TML (jkl_arch)."""
    g = torch.Generator().manual_seed(seed)
    W = {k: torch.randn(*sh, generator=g, dtype=torch.float64) * .5 for k, sh in
         dict(E=(V, d), q=(d, d), k=(d, d), v=(d, d), o=(d, d), out=(d, V)).items()}

    def fwd(chunk, cache, scores=True):
        cache = cache or _ToyCache(P, d)
        h = W["E"][torch.as_tensor(list(chunk))]
        T = h.shape[0]
        for p in range(1, P + 1):
            lay = cache.layers[A.cache_index("toy", 0, p)]
            off = lay.keys.shape[-2]
            lay.keys = torch.cat([lay.keys, (h @ W["k"])[None, None]], -2)
            lay.values = torch.cat([lay.values, (h @ W["v"])[None, None]], -2)
            sc = (h @ W["q"]) @ lay.keys[0, 0].T / math.sqrt(d)
            qpos = torch.arange(off, off + T)[:, None]
            sc = sc.masked_fill(torch.arange(off + T)[None, :] > qpos, float("-inf"))
            h = h + torch.softmax(sc, -1) @ lay.values[0, 0] @ W["o"]
        return torch.log_softmax(h @ W["out"], -1), cache
    return fwd


def _with_toy(f):
    A.ARCH["toy"] = dict(n_layers=1, core=(0, 1))
    try:
        return f()
    finally:
        A.ARCH.pop("toy", None)


def test_k3_identity_zero_and_y1_bit_identical():
    import copy as _copy
    import jkl_kv

    def body():
        P = 3
        fwd = _toy_loop(P)
        ids = [1, 5, 2, 7, 3, 3, 9, 4, 6, 0, 2, 8, 11, 12]
        j, H = 5, 6
        arms = jkl_kv.k3_arms("toy", P)
        arms = dict(list(arms.items()) + [("identity_after", arms["identity"])])  # runs after destructive arms
        lpj, out = jkl_kv.k3_site(fwd, ids, j, H, arms)
        # y_(j+1): same path without any edit is bit-identical (scored before the edit)
        _, c = fwd(ids[:j], None)
        ref, _ = fwd(ids[j:j + 1], c)
        assert torch.equal(lpj, ref[-1])
        # and matches the one-shot unedited forward
        one, _ = fwd(ids, None)
        assert torch.allclose(lpj, one[j], atol=1e-12)
        # identity (before and after destructive arms: no aliasing) is exactly zero
        assert torch.equal(out["identity"], out["base"]) and torch.equal(out["identity_after"], out["base"])
        # base continuation equals the one-shot forward rows j+1 .. j+H
        assert torch.allclose(out["base"], one[j + 1:j + 1 + H], atol=1e-12)
        # positive control: editing site j changes later predictions (y_(j+2) on)
        for a in ("late_pass1_KV", "mean_all_KV", "mean_late_K", "mean_late_V"):
            assert (out[a] - out["base"]).abs().max() > 1e-9, a
        # an edit of K/V at j cannot be seen by the query at j: recompute j after editing the copied cache of < j
        _, c2 = fwd(ids[:j + 1], None)
        c3 = _copy.deepcopy(c2)
        jkl_kv.kv_mean_ablate(c3, "toy", [0], [1, 2, 3], j, j + 1)
        assert not torch.equal(c3.layers[1].keys[..., j, :], c2.layers[1].keys[..., j, :])
        assert torch.equal(c3.layers[1].keys[..., :j, :], c2.layers[1].keys[..., :j, :])
    _with_toy(body)


def test_k2_kv_copy_k_only_v_only_and_identity():
    import copy as _copy
    import jkl_kv

    def body():
        P = 3
        fwd = _toy_loop(P)
        ids = [1, 5, 2, 7, 3, 3, 9, 4]
        _, cA = fwd(ids, None)
        _, cB = fwd([2] + ids[1:], None)
        n = len(ids)
        c = _copy.deepcopy(cA)
        jkl_kv.kv_copy(c, c, "toy", [0], [1, 2, 3], list(range(n)), n)
        for i in range(P):
            assert torch.equal(c.layers[i].keys, cA.layers[i].keys) and torch.equal(c.layers[i].values, cA.layers[i].values)
        c = _copy.deepcopy(cA)
        jkl_kv.kv_copy(c, cB, "toy", [0], [2, 3], [0, 1], n, k=True, v=False)
        L1, L2 = c.layers[0], c.layers[A.cache_index("toy", 0, 2)]
        assert torch.equal(L1.keys, cA.layers[0].keys)                          # pass 1 untouched
        assert torch.equal(L2.keys[..., :2, :], cB.layers[1].keys[..., :2, :])  # K copied at the positions
        assert torch.equal(L2.keys[..., 2:, :], cA.layers[1].keys[..., 2:, :])  # other positions untouched
        assert torch.equal(L2.values, cA.layers[1].values)                      # V untouched in K-only
        # cross-depth donor: pass-1 of a shallow (P=1) run equals pass 1 of the deep run
        fwd1 = _toy_loop(1)
        _, cS = fwd1(ids, None)
        assert torch.equal(cS.layers[0].keys, cA.layers[0].keys)
    _with_toy(body)


def _tiny_ouro():
    """tiny random Ouro (official remote code from the local HF cache) or None when unavailable (main env)."""
    try:
        from transformers import AutoConfig, AutoModelForCausalLM
        from ouro_hf import REPO, REVISION
        cfg = AutoConfig.from_pretrained(REPO, revision=REVISION, trust_remote_code=True)
    except Exception:
        return None
    cfg.update(dict(num_hidden_layers=2, hidden_size=64, intermediate_size=128, num_attention_heads=4,
                    num_key_value_heads=4, head_dim=16, vocab_size=97, total_ut_steps=3))
    if hasattr(cfg, "layer_types"):
        cfg.layer_types = ["full_attention"] * 2
    torch.manual_seed(0)
    try:
        m = AutoModelForCausalLM.from_config(cfg, trust_remote_code=True, dtype=torch.float32).eval()
    except Exception:
        return None
    with torch.no_grad():  # random gates so early exit actually varies across positions
        m.model.early_exit_gate.weight.normal_(0, 2.0)
        m.model.early_exit_gate.bias.fill_(3.0)
    m.early_exit_threshold = 0.9
    try:  # the remote code needs the transformers pinned in envs/ouro (mask API); skip elsewhere
        with torch.no_grad():
            m(input_ids=torch.zeros(1, 3, dtype=torch.long), use_cache=False)
    except Exception:
        return None
    return m


def test_ouro_runner_readout_cache_and_identity():
    """Ouro Runner (envs/ouro only): exit-rule readout == official logits; chunked cache == one-shot; native shallow
    == early tap of the deep run; identity late-pass KV edit exact; pass-1 replacement changes the output."""
    import copy
    m = _tiny_ouro()
    if m is None:
        print("skip test_ouro_runner_readout_cache_and_identity (no Ouro remote code in this env)")
        return
    from jkl_hf import Runner
    from jkl_kv import edit
    R = Runner.__new__(Runner)
    R.m, R.model, R.tok = "ouro", m, None
    R.loc = A.locate(m, "ouro")
    R.text = R.loc["text"]
    R._h, R._loop, R._steps, R._gates, R.exit_hist, R.capture_loop = None, [], [], [], {}, False
    R.loc["final_norm"].register_forward_hook(R._hook_step)
    R.loc["extra"]["early_exit_gate"].register_forward_hook(R._hook_gate)
    A.ARCH["ouro"] = dict(A.ARCH["ouro"], n_layers=2, core=(0, 2))
    try:
        ids = torch.randint(0, 97, (40,)).tolist()
        with torch.no_grad():
            for P in (1, 3):
                H, cache, loops = R.forward(ids, P, chunk=len(ids), loop=True)
                off = m(input_ids=torch.tensor([ids]), use_cache=False).logits[0]
                assert (A.readout(m, "ouro", H) - off.float()).abs().max() < 1e-4
                Hc, _, _ = R.forward(ids, P, chunk=7)
                assert (Hc - H).abs().max() < 1e-4
            assert len({e for (P, e) in R.exit_hist if P == 3}) > 1, R.exit_hist  # exits vary: the rule is exercised
            H1, _, l1 = R.forward(ids, 1, loop=True)
            H3, c3, l3 = R.forward(ids[:-1], 3, loop=True)
            _, _, l3f = R.forward(ids, 3, loop=True)
            assert (l1[0] - l3f[0]).abs().max() < 1e-6  # native depth 1 == step 1 of the depth-3 run
            base, _, _ = R.forward(ids[-1:], 3, cache=copy.deepcopy(c3))
            c = copy.deepcopy(c3)
            edit(c, "ouro", 3, list(range(len(ids) - 1)), len(ids) - 1, mode="identity")
            same, _, _ = R.forward(ids[-1:], 3, cache=c)
            assert (same - base).abs().max() == 0
            m.early_exit_threshold = None  # read the last step so a late-pass edit must be visible
            base, _, _ = R.forward(ids[-1:], 3, cache=copy.deepcopy(c3))
            c = copy.deepcopy(c3)
            edit(c, "ouro", 3, list(range(len(ids) - 1)), len(ids) - 1)
            diff, _, _ = R.forward(ids[-1:], 3, cache=c)
            assert (diff - base).abs().max() > 1e-6
            K1, _ = A.pass_kv(c, "ouro", 1, 1)
            K3, _ = A.pass_kv(c, "ouro", 1, 3)
            n = len(ids) - 1
            assert torch.equal(K1[..., :n, :], K3[..., :n, :])  # pass-3 history holds pass-1 entries (current slot recomputed)
            assert not torch.equal(K1[..., n:, :], K3[..., n:, :])
    finally:
        A.ARCH["ouro"] = dict(A.ARCH["ouro"], n_layers=48, core=(0, 48))


if __name__ == "__main__":
    n = 0
    for name, f in sorted(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            n += 1
            print("ok", name)
    print(f"{n} tests passed")

