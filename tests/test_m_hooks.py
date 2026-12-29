"""Phase M lane C offline tests (CPU, tiny random models, no weights): residual reconstruction, hooked == unhooked,
causal mask on captured states, index shift (chunked / one-shot / incremental capture agree), identity and real branch
patches, projected-gap identity, norm-matched random control, resume by key, site selection.
  .venv/bin/python tests/test_m_hooks.py            (Dory; Ouro parts skip unless run with envs/ouro python)
"""
import copy
import os
import sys
import tempfile

import torch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import jkl_arch as A  # noqa: E402
from m_hooks import Capture, dory_rates  # noqa: E402


def _tiny_dory():
    try:
        from transformers import DoryConfig, DoryForCausalLM
    except Exception:
        return None
    c = DoryConfig(vocab_size=97, hidden_size=64, intermediate_size=128, num_hidden_layers=4, num_attention_heads=4,
                   num_key_value_heads=2, head_dim=16, n_input_layers=1, n_recurrent_layers=2, n_output_layers=1,
                   n_recurrent_loops=3, sliding_window=16, max_position_embeddings=256)
    if hasattr(c, "layer_types"):
        c.layer_types = ["sliding_attention", "full_attention"] * 2
    torch.manual_seed(0)
    m = DoryForCausalLM(c).eval().float()
    with torch.no_grad():  # non-trivial interpolation rates
        for L in m.model.layers:
            L.lambda_1.uniform_(0.001, 0.02)
            L.lambda_2.uniform_(0.001, 0.02)
    return m


def _fwd(m, ids, chunk, cache=None):
    hs = []
    x = torch.tensor([ids])
    for s in range(0, x.shape[1], chunk):
        out = m.model(input_ids=x[:, s:s + chunk], use_cache=True, cache=cache)
        cache = out.cache
        hs.append(out.last_hidden_state[0])
    return torch.cat(hs), cache


def _cap(m, sites):
    return Capture(m, list(m.model.layers), "dory", sites=sites, text=m.model)


def test_dory_reconstruction_and_hooked_equals_unhooked():
    m = _tiny_dory()
    if m is None:
        print("skip (no DoryConfig)")
        return
    ids = torch.randint(0, 97, (40,)).tolist()
    with torch.no_grad():
        H0, _ = _fwd(m, ids, 64)
        cap = _cap(m, [5, 20, 39])
        H1, _ = _fwd(m, ids, 64)
        assert torch.equal(H0, H1)  # read-only hooks are bit-exact
        w, n = cap.reconstruct(dory_rates(cap.layers))
        assert n == 1 + 2 * 3 + 1 and w < 1e-5, (w, n)  # pre + 2 core x 3 passes + post
        assert set(p for (_, p, _) in cap.buf) == {1, 2, 3}
        assert (cap.buf[(1, 2, "resid_in")] - cap.buf[(1, 1, "resid_in")]).abs().max() > 0  # passes differ
        cap.remove()


def test_causal_mask_and_index_shift():
    m = _tiny_dory()
    if m is None:
        return
    ids = torch.randint(0, 97, (48,)).tolist()
    sites = [3, 17, 30, 47]
    with torch.no_grad():
        cap = _cap(m, sites)
        _fwd(m, ids, 64)
        one = {k: v.clone() for k, v in cap.buf.items()}
        cap.set_sites(sites)
        _fwd(m, ids, 7)  # chunked: sites fall in different chunks
        for k, v in one.items():
            assert (cap.buf[k] - v).abs().max() < 1e-5, k
        # incremental decode of the last token after a prefix cache: same state at the last site
        _, c = _fwd(m, ids[:-1], 16)
        cap.set_sites([47])
        _fwd(m, ids[-1:], 1, cache=c)
        for k in cap.buf:
            assert (cap.buf[k][0] - one[k][3]).abs().max() < 1e-5, k
        # causal mask: perturbing tokens after 30 leaves captured states at sites <= 30 unchanged
        alt = ids[:31] + [(x + 5) % 97 for x in ids[31:]]
        cap.set_sites(sites[:3])
        _fwd(m, alt, 64)
        for k, v in cap.buf.items():
            assert torch.equal(v, one[k][:3]), k
        cap.remove()


def test_branch_patch_identity_exact_and_real_patch_causal():
    m = _tiny_dory()
    if m is None:
        return
    ids = torch.randint(0, 97, (40,)).tolist()
    j = 25
    with torch.no_grad():
        cap = _cap(m, [j])
        H, _ = _fwd(m, ids, 64)
        first = cap.buf[(1, 1, "attn_branch")][0].clone()
        cap.patches = [dict(layer=1, **{"pass": 3}, name="attn_branch", pos=j, fn=lambda o: o.clone())]
        Hi, _ = _fwd(m, ids, 64)
        assert cap.patches[0]["applied"] == 1 and torch.equal(Hi, H)
        cap.patches = [dict(layer=1, **{"pass": 3}, name="attn_branch", pos=j, vec=first)]
        Hp, _ = _fwd(m, ids, 13)
        assert cap.patches[0]["applied"] == 1
        assert torch.equal(Hp[:j], H[:j]) or (Hp[:j] - H[:j]).abs().max() < 1e-6  # earlier positions untouched
        assert (Hp[j] - H[j]).abs().max() > 1e-6  # the site itself changes
        cap.patches = []
        cap.remove()


def test_projected_gap_identity_and_random_norm():
    torch.manual_seed(1)
    W = torch.randn(50, 16)
    s = torch.rand(50) + .5
    E = W * s[:, None]
    zS, zD = torch.randn(16), torch.randn(16)
    a, b = 3, 7
    gap = lambda z: (E @ z)[a] - (E @ z)[b]
    assert abs(float(gap(zD) - gap(zS) - (E[a] - E[b]) @ (zD - zS))) < 1e-4
    # projected + complement = whole displacement; energies sum to 1
    rows = E[:10] - E[:10].mean(0)
    _, Sv, Vh = torch.linalg.svd(rows, full_matrices=False)
    r = int((Sv > Sv.max() * 1e-6 * 16).sum())
    Q = Vh[:r].T
    dz = zD - zS
    xp = Q @ (Q.T @ dz)
    assert r == 9  # centering removes one dimension from 10 rows
    assert abs(float(xp.norm() ** 2 + (dz - xp).norm() ** 2 - dz.norm() ** 2)) < 1e-4
    # norm-matched random replacement has exactly the displacement norm of the real one
    late, first = torch.randn(16), torch.randn(16)
    rv = torch.randn(16)
    rnd = late + rv / rv.norm() * (first - late).norm()
    assert abs(float((rnd - late).norm() - (first - late).norm())) < 1e-5


def test_site_selection_and_resume():
    import m1_capture as C

    class Tok:
        def decode(self, t, skip_special_tokens=False):
            return {0: "\n", 1: "7", 2: "wait", 3: "so", 4: " the"}[t[0] % 5]
    ids = [4] * 10 + [i % 5 for i in range(300)]
    s1 = C.select_sites(Tok(), ids, 10, "q", 4)
    s2 = C.select_sites(Tok(), ids, 10, "q", 4)
    assert s1 == s2 and 0 < len(s1) <= 32
    assert all(0 < s["p_incl"] <= 1 and 10 <= s["pos"] < len(ids) - 1 for s in s1)
    assert any(s["event"] for s in s1) and any(s["uniform"] for s in s1)
    with tempfile.TemporaryDirectory() as d:
        p = f"{d}/index.jsonl"
        C.append(p, dict(key="a"))
        with open(p, "a") as fh:
            fh.write('{"key": "b"')  # partial line from a walltime kill is ignored
        assert C.done_keys(p) == {"a"}
    k1 = C.mkey(task="m1", model="dory", dataset="x", qid="q", writer=1, seed=5)
    assert k1 != C.mkey(task="m1", model="dory", dataset="x", qid="q", writer=4, seed=5)


def _tiny_ouro():
    try:
        from transformers import AutoConfig, AutoModelForCausalLM
        from ouro_hf import REPO, REVISION
        cfg = AutoConfig.from_pretrained(REPO, revision=REVISION, trust_remote_code=True)
        cfg.update(dict(num_hidden_layers=2, hidden_size=64, intermediate_size=128, num_attention_heads=4,
                        num_key_value_heads=4, head_dim=16, vocab_size=97, total_ut_steps=3))
        if hasattr(cfg, "layer_types"):
            cfg.layer_types = ["full_attention"] * 2
        torch.manual_seed(0)
        m = AutoModelForCausalLM.from_config(cfg, trust_remote_code=True, dtype=torch.float32).eval()
        with torch.no_grad():
            m(input_ids=torch.zeros(1, 3, dtype=torch.long), use_cache=False)
        return m
    except Exception:
        return None


def test_ouro_additive_reconstruction_and_causality():
    m = _tiny_ouro()
    if m is None:
        print("skip test_ouro_additive_reconstruction_and_causality (no Ouro remote code in this env)")
        return
    ids = torch.randint(0, 97, (30,)).tolist()
    with torch.no_grad():
        base = m(input_ids=torch.tensor([ids]), use_cache=False).logits
        cap = Capture(m, list(m.model.layers), "ouro", sites=[4, 29], text=m.model)
        out = m(input_ids=torch.tensor([ids]), use_cache=False).logits
        assert torch.equal(base, out)
        w, n = cap.reconstruct()
        assert n == 2 * 3 and w < 1e-5, (w, n)
        one = {k: v.clone() for k, v in cap.buf.items()}
        cap.set_sites([4])
        m(input_ids=torch.tensor([ids[:10] + [(x + 3) % 97 for x in ids[10:]]]), use_cache=False)
        for k, v in cap.buf.items():
            assert torch.equal(v[0], one[k][0]), k
        cap.remove()


if __name__ == "__main__":
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
            n += 1
    print(f"{n} tests passed")
