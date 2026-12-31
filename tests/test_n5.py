"""Phase N5 offline tests (CPU, tiny randomly initialised HF Dory with real cache classes, sliding + full layers,
4 loops; no weights): identity exactly 0, cache mutation persistence across decode, no future leakage, upstream
layers / earlier positions untouched, timing of the 32-site window, stop on finish, random norm and independence from
outcomes, packed (left-padded) == unpacked decode, fixed-first-token control, failure cost, resume dedup.
  PYTHONPATH=src .venv/bin/python tests/test_n5.py
"""
import os
import sys
import tempfile

import torch

sys.path.insert(0, "src")
torch.set_grad_enabled(False)

import jkl_arch as A  # noqa: E402
import n5_engine as NE  # noqa: E402
from n5_common import append_jsonl, done_keys, key  # noqa: E402

NL, S_, E_, D = 6, 2, 4, 4


class FakeTok:
    eos_token_id = 3

    def convert_tokens_to_ids(self, x):
        return 3


class FakeRunner:
    def __init__(self):
        from transformers import DoryConfig, DoryForCausalLM
        torch.manual_seed(0)
        cfg = DoryConfig(vocab_size=97, hidden_size=32, intermediate_size=64, num_hidden_layers=NL, num_attention_heads=2,
                         num_key_value_heads=1, head_dim=16, sliding_window=8, n_input_layers=2, n_output_layers=2,
                         n_recurrent_loops=D, max_position_embeddings=256)
        cfg._attn_implementation = "sdpa"
        self.model = DoryForCausalLM(cfg).float().eval()
        for p in self.model.parameters():  # random init is near-degenerate; widen so the logits differ
            p.data.add_(torch.randn_like(p) * 0.05)
        self.m = "dory"
        self.tok = FakeTok()
        self.loc = A.locate(self.model, "dory")
        self._h = None
        self.loc["final_norm"].register_forward_hook(self._hk)

    def _hk(self, mod, inp, out):
        self._h = out

    def set_depth(self, P):
        self.loc["text"].config.n_recurrent_loops = P


_ARCH0 = dict(A.ARCH["dory"])
A.ARCH["dory"].update(core=(S_, E_), n_layers=NL)
R = FakeRunner()
E = NE.Engine(R)
E.eos = {3}
assert E.mid == S_ + (E_ - S_ - 1) // 2


def ids_of(n, s):
    g = torch.Generator().manual_seed(s)
    return torch.randint(4, 97, (n,), generator=g).tolist()


def row(kind, sites=range(32), **k):
    return dict(kind=kind, seed=0, sites=frozenset(sites) if kind != "native" else frozenset(), alpha=k.pop("alpha", 1.0),
                dir=k.pop("dir", "u"), **k)


def gens(n, s=1):
    return [torch.Generator().manual_seed(s) for _ in range(n)]


def run_tf(ids, rows, text, cap, track=None, kc=None, packed=False):
    c1 = E.prefill(ids[:-1])
    return E.run([dict(cache1=c1, last=ids[-1], rows=rows, gens=gens(len(rows)), force={j: text for j in range(len(rows))})],
                 cap, prune=False, track=track, keep_cache=kc, packed=packed)[0]


IDS = ids_of(13, 5)
TEXT = [t if t != 3 else 4 for t in ids_of(40, 6)]


def test_identity_exact_zero_and_cache():
    L = {}
    kc = {}
    run_tf(IDS, [row("native"), row("edit", alpha=0.0)], TEXT, 40, track=lambda t, a, lg: L.__setitem__(t, lg.clone()), kc=kc)
    assert all(torch.equal(L[t][0], L[t][1]) for t in L)
    c = kc["cache"]
    for i in range(NE.n_slots(c)):
        K, V = NE.cache_kv(c, i)
        assert torch.equal(K[0], K[1]) and torch.equal(V[0], V[1])


def _slot_kind(i):
    if i < NL:
        lay, p = i, 1
    else:
        lay, p = S_ + (i - NL) % (E_ - S_), 2 + (i - NL) // (E_ - S_)
    return (p == D and lay > E.mid and S_ <= lay < E_) or lay >= E_


def test_edit_persists_upstream_untouched_prior_identical():
    """teacher-forced identical text: rollback at steps 0..31 changes downstream cache entries of exactly those
    positions (and later ones), keeps every upstream slot / earlier position bit-identical, and the entries written at
    the edited positions survive later decode steps unchanged."""
    Lp = len(IDS) - 1
    kcs = {}
    for cap in (34, 40):
        kc = {}
        run_tf(IDS, [row("native"), row("edit")], TEXT, cap, kc=kc)
        kcs[cap] = kc["cache"]
    c = kcs[40]
    changed = 0
    for i in range(NE.n_slots(c)):
        K, V = NE.cache_kv(c, i)
        T = K.shape[-2]
        first_abs = Lp + 40 - T
        pre = max(0, Lp - first_abs)
        assert torch.equal(K[0, :, :pre], K[1, :, :pre]) and torch.equal(V[0, :, :pre], V[1, :, :pre])
        same = torch.equal(K[0, :, pre:], K[1, :, pre:]) and torch.equal(V[0, :, pre:], V[1, :, pre:])
        if _slot_kind(i):
            changed += not same
        else:
            assert same, i
        if NE.cache_kv(kcs[34], i)[0].shape[-2] == Lp + 34 and T == Lp + 40:  # full layers: positions written by step 33
            assert torch.equal(NE.cache_kv(kcs[34], i)[0], K[:, :, :Lp + 34])  # persisted, never rewritten
    assert changed > 0


def test_no_future_leakage():
    L1, L2 = {}, {}
    t2 = TEXT[:10] + [t if t != 3 else 5 for t in ids_of(30, 9)]
    run_tf(IDS, [row("native"), row("edit")], TEXT, 40, track=lambda t, a, lg: L1.__setitem__(t, lg.clone()))
    run_tf(IDS, [row("native"), row("edit")], t2, 40, track=lambda t, a, lg: L2.__setitem__(t, lg.clone()))
    for t in range(11):  # step t predicts token t+1 from text[:t]: identical through step 10
        assert torch.equal(L1[t], L2[t]), t
    assert not torch.equal(L1[12][1], L2[12][1])


def test_timing_and_full_rollback():
    o = run_tf(IDS, [row("native"), row("edit"), row("edit", sites=range(0, 128, 4))], TEXT, 40)
    assert o[0]["actual"] == 0
    assert [e["t"] for e in o[1]["edits"]] == list(range(32)) and o[1]["intended"] == 32
    assert [e["t"] for e in o[2]["edits"]] == list(range(0, 40, 4))
    for e in o[1]["edits"]:
        assert abs(e["norm_delta"] - e["norm_u"]) < 1e-5 * max(1, e["norm_u"])


def test_stop_on_finish():
    text = TEXT[:5] + [3]
    c1 = E.prefill(IDS[:-1])
    o = E.run([dict(cache1=c1, last=IDS[-1], rows=[row("native"), row("edit")], gens=gens(2), force={0: text, 1: text})], 40)[0]
    assert o[1]["fin"] and len(o[1]["seq"]) == 6 and o[1]["actual"] == 6 < o[1]["intended"]


def test_random_norm_and_independence():
    hD, h1 = torch.randn(32, dtype=torch.float64), torch.randn(32, dtype=torch.float64)
    rv = lambda t: NE.unit_random(32, "dory", "q", 14102, t)
    for t in range(5):
        d = NE.edit_delta(hD, h1, dict(kind="edit", alpha=1.0, dir="random", sites={t}, rvec=rv), t)
        assert abs(float(d.norm()) - float((hD - h1).norm())) < 1e-9
    assert torch.equal(rv(3), NE.unit_random(32, "dory", "q", 14102, 3))
    assert not torch.equal(rv(3), rv(4))
    d = NE.edit_delta(hD, h1, dict(kind="edit", alpha=1.0, dir="u", sites={0}, normpres=True), 0)
    assert abs(float((hD + d).norm()) - float(hD.norm())) < 1e-9
    assert NE.edit_delta(hD, h1, dict(kind="edit", alpha=1.0, dir="u", sites={0}), 1) is None


def test_packed_equals_unpacked():
    """left-padded packing (different prefix lengths, sliding window 8 exceeded and not) == unpacked per item."""
    ids_b = ids_of(5, 11)
    ids_c = ids_of(21, 12)
    Lu, Lpk = {}, {}
    nat = [row("native"), row("edit")]
    for name, ids in (("b", ids_b), ("c", ids_c), ("a", IDS)):
        L = {}
        run_tf(ids, nat, TEXT, 30, track=lambda t, a, lg, L=L: L.__setitem__(t, lg.clone()))
        Lu[name] = L
    units = []
    for ids in (ids_b, ids_c, IDS):
        units.append(dict(cache1=E.prefill(ids[:-1]), last=ids[-1], rows=nat, gens=gens(2), force={0: TEXT, 1: TEXT}))
    E.run(units, 30, prune=False, packed=True, track=lambda t, a, lg: Lpk.__setitem__(t, lg.clone()))
    for k, name in enumerate(("b", "c", "a")):
        for t in range(30):
            for j in range(2):
                assert (Lu[name][t][j] - Lpk[t][2 * k + j]).abs().max() < 1e-4, (name, t, j)


def test_packed_prune_rows():
    """sampled packed decode with pruning == the same rows without pruning (cache, mask and positions pruned)."""
    st = {5, 7, 9}
    outs = []
    for pr in (True, False):
        units = [dict(cache1=E.prefill(ids[:-1]), last=ids[-1], rows=[row("native"), row("edit")], gens=gens(2, 3))
                 for ids in (IDS, ids_of(7, 2))]
        outs.append([[o["seq"] for o in u] for u in E.run(units, 30, packed=True, prune=pr, stop=st)])
    assert outs[0] == outs[1]


def test_fixed_first():
    c1 = E.prefill(IDS[:-1])
    o = E.run([dict(cache1=c1, last=IDS[-1], rows=[row("native"), row("edit", fixed="first")], gens=gens(2, 4))], 5)[0]
    assert o[0]["seq"][0] == o[1]["seq"][0]


def test_failure_cost_and_resume():
    from n5_stats import fp_cost, success
    r = dict(correct=True, finished=True, n_suffix=700)
    assert fp_cost(r, 2048) == 700 and fp_cost(r, 512) == 512 and success(r, 1024) == 1.0
    assert fp_cost(dict(correct=False, finished=True, n_suffix=300), 2048) == 2048
    assert fp_cost(dict(correct=False, finished=False, n_suffix=2048), 2048) == 2048
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.jsonl")
        k = key(lane="n5", block="core", model="dory", qid="q1", cap=2048, panel="n")
        assert k == key(panel="n", cap=2048, qid="q1", model="dory", block="core", lane="n5")
        append_jsonl(p, [dict(key=k, v=1)])
        with open(p, "a") as f:
            f.write('{"key": "partial')  # truncated line from a walltime kill
        assert done_keys(p) == {k}


if __name__ == "__main__":
    fs = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fs:
        f()
        print("ok", f.__name__)
    A.ARCH["dory"].clear()
    A.ARCH["dory"].update(_ARCH0)
    print(f"all {len(fs)} N5 tests pass")
