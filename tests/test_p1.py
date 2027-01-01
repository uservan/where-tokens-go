"""Lane PB P1 tests (CPU, tiny deterministic fixtures + real tokenizers / real item sets).

  PYTHONPATH=src .venv/bin/python tests/test_p1.py                                  (Dory fixture, transformers 5)
  PYTHONPATH=src OURO_DEV=cpu /scratch/pioneer/jobs/wxy320/envs/ouro/bin/python tests/test_p1.py   (Ouro fixture)
"""
import copy
import os
import sys
import tempfile
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p_fixture as PF  # noqa: E402

import torch  # noqa: E402

from p1_common import Builder, first_div, frozen_layers, key, o1_items, n3_items, p1_arms, p2_arms  # noqa: E402

M = "ouro" if PF.is_ouro_env() else "dory"
D = 4
_E = None


def engine():
    global _E
    if _E is None:
        from p1_engine import Engine
        _E = Engine(M, PF.runner(M, D))
    return _E


def toy_cut(E, n=40):
    ids = E.tok(" ".join(f"word{i} is {i * 7 % 13}." for i in range(30)), add_special_tokens=False)["input_ids"]
    ctx, probe = ids[:n], ids[n:n + 5]
    cands = {"a": ids[n + 5:n + 7], "b": ids[n + 7:n + 10]}
    return ctx, probe, cands, 12


def all_arms(E):
    return {**p1_arms(D), **{k: v for k, v in p2_arms(D, E.g.core, alt=False).items() if k != "native"}}


def test_geometry_matches_arch():
    import jkl_arch as A
    if M == "dory":
        from transformers import AutoConfig
        from p1_engine import Geom
        cfg = AutoConfig.from_pretrained("nvidia/NVIDIA-Nemotron-Labs-Dory1.0-4B-BF16", trust_remote_code=True)
        g = Geom.__new__(Geom)
        g.m, g.n_layers = "dory", cfg.num_hidden_layers
        g.core = (cfg.n_input_layers, cfg.n_input_layers + cfg.n_recurrent_layers)
        assert g.core == A.ARCH["dory"]["core"] and g.n_layers == 36
        for l_ in range(*g.core):
            for p in range(1, 5):
                assert Geom.idx(g, l_, p) == A.cache_index("dory", l_, p)
    else:
        from p1_engine import Geom
        g = Geom.__new__(Geom)
        g.m, g.n_layers, g.core = "ouro", 48, (0, 48)
        for l_ in (0, 17, 47):
            for p in range(1, 5):
                assert Geom.idx(g, l_, p) == A.cache_index("ouro", l_, p)


def test_arm_tables():
    A = p1_arms(4)
    assert list(A)[0] == "native" and A["k1"]["src"] == {2: 1, 3: 1, 4: 1}
    assert A["k3"]["src"] == {2: 2, 3: 3, 4: 3} and A["k4"]["src"] == {2: 2, 3: 3, 4: 4}
    assert A["prev"]["src"] == {2: 1, 3: 2, 4: 3}
    assert A["q_only"]["pos"] == "question" and A["r_only"]["pos"] == "reasoning"
    B = p2_arms(4, (8, 28))
    assert frozen_layers((8, 28)) == {"first": 8, "mid": 17, "last": 27}
    assert B["g_K1"]["k"] and not B["g_K1"]["v"] and B["g_V1"]["v"] and not B["g_V1"]["k"]
    assert B["llast_Q1"] == dict(kind="q", layer=27, dst=4, src=1)
    assert "g_KValt" in B and "g_KValt" not in p2_arms(4, (8, 28), alt=False)


def test_identity_exact_and_no_alias():
    E = engine()
    ctx, probe, cands, n_prompt = toy_cut(E)
    n_hist = len(ctx) - 1
    nat = E.prefill(ctx[:-1], D)
    snap = [t.clone() for l_ in range(*E.g.core) for p in range(1, D + 1) for t in E.g.kv(nat, l_, p)]
    qp = [ctx[-1]] + probe
    base = E.branch(E.edit_copy(nat, None, n_hist, n_prompt), n_hist, qp, cands, D)
    for nm in (f"k{D}", "lfirst_KVid", "llast_KVid", "lmid_Qid", "llast_Qid"):
        spec = all_arms(E)[nm]
        qs = spec if spec["kind"] in ("q", "qk") else None
        b = E.branch(E.edit_copy(nat, spec, n_hist, n_prompt), n_hist, qp, cands, D, qspec=qs)
        assert b["lp"] == base["lp"], nm
        assert torch.equal(b["lq"], base["lq"]) and torch.equal(b["le"], base["le"]), nm
    for nm, spec in all_arms(E).items():
        qs = spec if spec is not None and spec["kind"] in ("q", "qk") else None
        E.branch(E.edit_copy(nat, spec, n_hist, n_prompt), n_hist, qp, cands, D, qspec=qs)
    snap2 = [t for l_ in range(*E.g.core) for p in range(1, D + 1) for t in E.g.kv(nat, l_, p)]
    assert all(torch.equal(x, y) for x, y in zip(snap, snap2)), "native cache was modified (aliasing)"


def test_cache_path_equals_in_forward_reference():
    E = engine()
    ctx, probe, cands, n_prompt = toy_cut(E)
    n_hist = len(ctx) - 1
    nat = E.prefill(ctx[:-1], D)
    qp = [ctx[-1]] + probe
    base = None
    effects = {}
    for nm, spec in all_arms(E).items():
        qs = spec if spec is not None and spec["kind"] in ("q", "qk") else None
        b = E.branch(E.edit_copy(nat, spec, n_hist, n_prompt), n_hist, qp, cands, D, qspec=qs)
        ref = E.reference(ctx, probe, cands["b"], D, spec, n_prompt)
        err = max(abs(x - y) for x, y in zip(b["lp"]["b"], ref))
        assert err < 2e-5, (nm, err)
        base = base or b
        effects[nm] = max(abs(x - y) for x, y in zip(b["lp"]["b"], base["lp"]["b"]))
    # the edits are not vacuous on the fixture (effects well above the reference tolerance)
    assert effects["k1"] > 1e-3 and effects["g_K1"] > 1e-4 and effects["llast_Q1"] > 1e-5, effects


def test_cascading_overwrite_is_detected():
    """a naive in-place 'prev' edit processed shallow -> deep cascades (every pass ends up with pass 1); the immutable
    source implementation does not, and the reference distinguishes the two."""
    E = engine()
    ctx, probe, cands, n_prompt = toy_cut(E)
    n_hist = len(ctx) - 1
    nat = E.prefill(ctx[:-1], D)
    qp = [ctx[-1]] + probe
    spec = p1_arms(D)["prev"]
    good = E.branch(E.edit_copy(nat, spec, n_hist, n_prompt), n_hist, qp, cands, D)
    bad_c = copy.deepcopy(nat)
    for l_ in range(*E.g.core):
        for p in range(2, D + 1):
            Kd, Vd = E.g.kv(bad_c, l_, p)
            Ks, Vs = E.g.kv(bad_c, l_, p - 1)  # reads the already-overwritten copy
            Kd[...] = Ks
            Vd[...] = Vs
    bad = E.branch(bad_c, n_hist, qp, cands, D)
    k1 = E.branch(E.edit_copy(nat, p1_arms(D)["k1"], n_hist, n_prompt), n_hist, qp, cands, D)
    ref = E.reference(ctx, probe, cands["b"], D, spec, n_prompt)
    assert max(abs(x - y) for x, y in zip(good["lp"]["b"], ref)) < 2e-5
    assert max(abs(x - y) for x, y in zip(bad["lp"]["b"], ref)) > 1e-4
    assert max(abs(x - y) for x, y in zip(bad["lp"]["b"], k1["lp"]["b"])) < 2e-5  # cascade == k1


def test_position_subsets():
    E = engine()
    ctx, probe, cands, n_prompt = toy_cut(E)
    n_hist = len(ctx) - 1
    nat = E.prefill(ctx[:-1], D)
    for pos, lo, hi in (("question", 0, n_prompt), ("reasoning", n_prompt, n_hist), ("all", 0, n_hist)):
        spec = dict(kind="kv", src={p: 1 for p in range(2, D + 1)}, pos=pos, k=True, v=True)
        c = E.edit_copy(nat, spec, n_hist, n_prompt)
        for l_ in range(*E.g.core):
            K1 = E.g.kv(nat, l_, 1)[0]
            off = n_hist - K1.shape[-2]
            for p in range(1, D + 1):
                Kc, Kn = E.g.kv(c, l_, p)[0], E.g.kv(nat, l_, p)[0]
                for s in range(Kc.shape[-2]):
                    a = s + off
                    want = K1 if (p >= 2 and lo <= a < hi) else Kn
                    assert torch.equal(Kc[..., s, :], want[..., s, :]), (pos, l_, p, a)


def test_query_row_and_future_invariance():
    """query row = the state at ctx[-1] (predicts the actual next token), identical to a one-shot forward of ctx and
    independent of what follows it."""
    E = engine()
    ctx, probe, cands, n_prompt = toy_cut(E)
    n_hist = len(ctx) - 1
    nat = E.prefill(ctx[:-1], D)
    b1 = E.branch(E.edit_copy(nat, None, n_hist, n_prompt), n_hist, [ctx[-1]] + probe, cands, D)
    b2 = E.branch(E.edit_copy(nat, None, n_hist, n_prompt), n_hist, [ctx[-1]] + probe[::-1], cands, D)
    assert torch.allclose(b1["lq"], b2["lq"], atol=0, rtol=0)
    H, _ = E.fwd(ctx, D, cache=None, chunk=len(ctx) + 1)
    lq = E.logp(H[-1:])[0]
    assert float((lq - b1["lq"]).abs().max()) < 1e-4


def test_js_identity_exact():
    from p1_engine import js
    x = torch.log_softmax(torch.randn(50000), 0)
    y = x.clone()
    assert js(x, y) == 0.0
    z = torch.log_softmax(torch.randn(50000), 0)
    assert js(x, z) > 0 and abs(js(x, z) - js(z, x)) < 1e-12 and js(x, z) <= 0.6932


def test_first_div_and_keys():
    assert first_div([1, 2, 3], [1, 2, 4]) == 2 and first_div([1, 2], [1, 2, 3]) == 2 and first_div([5], [6]) == 0
    assert key("p1", "dory", 4, "n3", "q", "A", 1) != key("p1", "dory", 4, "n3", "q", "B", 1)
    assert key("p1", "dory", 4, "n3", "q", "A", 1) == key("p1", "dory", 4, "n3", "q", "A", 1)


def test_builder_n3_matches_n3_pieces():
    from n3_run import INTRO, pieces, probe
    E = engine()
    B = Builder(M, E.tok)
    rs = n3_items()
    assert len(rs) == 400
    for r in rs[::50]:
        for w in ("A", "B"):
            T = B.n3_text(r, w)
            W = r["worlds"][w]
            head = B.enc(B.template(W["prompt_text"]) + {"dory": "", "ouro": "<think>\n"}[M])
            for i in range(1, r["length"] + 1):
                c = B.n3_cut(r, w, i, T)
                ctx = head + B.enc(INTRO)
                for mp, v, tl in pieces(r, w)[:i - 1]:
                    ctx += B.enc(mp) + B.enc(v) + B.enc(tl)
                assert c["ctx"] == ctx and c["probe"] == B.enc(probe(r, i))
                assert E.tok.decode(c["cands"]["next"]) == " " + W["states"][i] + "."
                assert c["next_actual"] == B.enc(pieces(r, w)[i - 1][0])[0]
                if i >= 2:
                    assert E.tok.decode([ctx[j] for j in c["dep_prev"]]).strip() == W["states"][i - 1]
                rule = E.tok.decode([ctx[j] for j in c["dep_rule"]])
                assert ("Step %d:" % i in rule) or ("Rule %d:" % i in rule) or ("->" in rule), rule
                assert all(j < len(ctx) - 1 for j in c["dep"]), "dependency must lie in the cached history"


def test_builder_o1_matches_o2():
    from o3_common import o2_branches
    E = engine()
    B = Builder(M, E.tok)
    its = o1_items(split="pilot")
    assert its
    for it in its[::9]:
        c = B.o1_cut(it)
        pid = B.o1_prompt(it["prompt_text"])[0]
        ref = B.enc(B.template(it["prompt_text"])) + (B.enc("<think>\n") if M == "ouro" else [])
        assert pid == ref
        rec, seqs = o2_branches(B.enc, ref, [], it, with_mc=False)[0]
        assert rec["cut"] == "pre" and rec["probe"] == "direct"
        (sv, st), (sf, _) = seqs
        assert c["ctx"] + c["probe"] == sv[:st] and c["cands"]["value"] == sv[st:] and c["cands"]["foil"] == sf[st:]


def pa_runner():
    """p1_run.Runner on lane PA's Backend over the fixture (jkl_arch.ARCH patched to the fixture geometry, as
    tests/test_p0.py does; restored by the caller)."""
    import jkl_arch as A
    import p0_backend as PB
    import p1_run
    E = engine()
    old = dict(A.ARCH[M])
    A.ARCH[M].update(core=E.g.core, n_layers=E.g.n_layers)
    be = object.__new__(PB.Backend)
    be.m, be.R, be.tok, be.loc = M, E.R, E.tok, E.R.loc
    R = object.__new__(p1_run.Runner)
    R.m, R.D, R.S, R.PB, R.be, R.E, R.qs = M, D, 1, PB, be, E, {}
    return R, old


def test_runner_resume_rows_and_gate():
    import jkl_arch as A
    import p1_run
    from p1_common import load_jsonl
    R, old = pa_runner()
    try:
        with tempfile.TemporaryDirectory() as d:
            op, OUT0 = p1_run.out_path_, p1_run.OUT
            p1_run.out_path_ = lambda task, m, D_, a: f"{d}/{task}_{m}_{a.set}.jsonl"
            p1_run.OUT = d
            try:
                a = types.SimpleNamespace(model=M, depth=D, set="o1", split="pilot", kind="synthetic", shard=None, limit=1)
                p1_run.run_units(R, a, "p1", lambda D_, core, alt_ok: p1_arms(D_), rec_spans=False, with_S=True)
                rows = load_jsonl(f"{d}/p1_{M}_o1.jsonl")
                assert len(rows) == 2 and {r["world"] for r in rows} == {"A", "B"}
                for r in rows:
                    assert set(r["arms"]) == set(p1_arms(D)) and r["native_S"] is not None
                    assert r["arms"][f"k{D}"]["margin"] == r["arms"]["native"]["margin"]
                    assert r["arms"][f"k{D}"]["js_q"] == 0.0 and r["arms"][f"k{D}"]["js_next"] == 0.0
                    assert "margin_firstdiv" in r["arms"]["k1"] and "lp_next_actual" in r["arms"]["k1"]
                    assert r["arms"]["k1"]["margin"] != r["arms"]["native"]["margin"]
                p1_run.run_units(R, a, "p1", lambda D_, core, alt_ok: p1_arms(D_), rec_spans=False, with_S=True)
                assert len(load_jsonl(f"{d}/p1_{M}_o1.jsonl")) == 2  # resume: nothing redone
                a2 = types.SimpleNamespace(model=M, depth=D, set="n3", split="dev", kind=None, shard=None, limit=1)
                p1_run.run_units(R, a2, "p2", lambda D_, core, alt_ok: p2_arms(D_, core, alt=alt_ok), rec_spans=True,
                                 with_S=False)
                rows = load_jsonl(f"{d}/p2_{M}_n3.jsonl")
                assert len(rows) == 2
                for r in rows:
                    assert r["dep_ok"] and r["arms"]["native"]["att"]["1"]["q"]["dep"] > 0
                    assert all(r["arms"][x]["pe_ok"] for x in r["arms"] if "_Q" in x)
                    assert r["arms"]["lmid_Qid"]["margin"] == r["arms"]["native"]["margin"]
                    if r["alt_ok"]:
                        assert "g_KValt" in r["arms"]
                g = types.SimpleNamespace(model=M, depth=D, n_n3=1, limit=2)
                p1_run.gate(R, g)
                import json
                o = json.load(open(f"{d}/gate/{M}_d{D}.json"))
                assert o["identity_max"] == 0 and o["repeat_max"] == 0 and o["alias_max"] == 0
                assert o["passthrough_max"] == 0 and o["pe_all_equal"] and o["cross_max"] < 2e-5, o
                assert o["ref_err_max"] < 2e-5, o
            finally:
                p1_run.out_path_, p1_run.OUT = op, OUT0
    finally:
        A.ARCH[M].clear()
        A.ARCH[M].update(old)


if __name__ == "__main__":
    import inspect
    fns = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and inspect.isfunction(f)]
    for n, f in fns:
        f()
        print("ok", n, flush=True)
    print(f"all {len(fns)} tests passed ({M})")
