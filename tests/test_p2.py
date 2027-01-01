"""Lane PB P2 tests (CPU fixtures). Same invocation as tests/test_p1.py (Dory in .venv, Ouro in envs/ouro)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p_fixture as PF  # noqa: E402
import torch  # noqa: E402

from test_p1 import D, M, engine, toy_cut  # noqa: E402
from p1_common import p1_arms, p2_arms  # noqa: E402


def test_kv_decomposition_consistency():
    """g_KV1 == P1 k1, g_KVadj == P1 prev; K-only and V-only differ from both and from native."""
    E = engine()
    ctx, probe, cands, n_prompt = toy_cut(E)
    n_hist = len(ctx) - 1
    nat = E.prefill(ctx[:-1], D)
    qp = [ctx[-1]] + probe
    A1, A2 = p1_arms(D), p2_arms(D, E.g.core, alt=False)
    run = lambda s: E.branch(E.edit_copy(nat, s, n_hist, n_prompt), n_hist, qp, cands, D)["lp"]  # noqa: E731
    assert run(A2["g_KV1"]) == run(A1["k1"]) and run(A2["g_KVadj"]) == run(A1["prev"])
    n, k, v = run(None), run(A2["g_K1"]), run(A2["g_V1"])
    assert k != n and v != n and k != v


def test_alt_world_donor():
    """alt donor = the recipient's own native cache -> identical to native; a different donor changes the output."""
    E = engine()
    ctx, probe, cands, n_prompt = toy_cut(E)
    n_hist = len(ctx) - 1
    nat = E.prefill(ctx[:-1], D)
    ctx2 = list(ctx)
    ctx2[5] = ctx[6]
    nat2 = E.prefill(ctx2[:-1], D)
    qp = [ctx[-1]] + probe
    A2 = p2_arms(D, E.g.core, alt=True)
    same = E.branch(E.edit_copy(nat, A2["g_KValt"], n_hist, n_prompt, alt=nat), n_hist, qp, cands, D)["lp"]
    base = E.branch(E.edit_copy(nat, None, n_hist, n_prompt), n_hist, qp, cands, D)["lp"]
    assert same == base
    other = E.branch(E.edit_copy(nat, A2["g_KValt"], n_hist, n_prompt, alt=nat2), n_hist, qp, cands, D)["lp"]
    assert other != base
    bad = E.prefill(ctx[:-3], D)
    try:
        E.edit_copy(nat, A2["g_KValt"], n_hist, n_prompt, alt=bad)
        raise AssertionError("slot mismatch not caught")
    except ValueError:
        pass


def test_attention_mass_vs_eager_weights():
    """recorded attention mass (wrapper, sdpa) equals the mass from the model's own eager attention weights."""
    E = engine()
    ctx, probe, cands, n_prompt = toy_cut(E)
    n_hist = len(ctx) - 1
    nat = E.prefill(ctx[:-1], D)
    qp = [ctx[-1]] + probe
    spans = {"dep": [3, 4, 20, 21], "hist": list(range(n_hist)), "question": list(range(n_prompt))}
    b = E.branch(E.edit_copy(nat, None, n_hist, n_prompt), n_hist, qp, cands, D, rec=spans)
    att = b["att"]
    s, e = E.g.core
    for (l_, p), rows in att.items():
        for r in rows.values():
            assert 0 <= r["dep"] <= r["hist"] <= 1 + 1e-6 and r["question"] <= r["hist"] + 1e-6
    # eager reference
    cfgs = {id(m.config): m.config for m in E.R.model.modules() if hasattr(m, "config")}
    old = {k: c._attn_implementation for k, c in cfgs.items()}
    W = {}
    calls = {}
    hooks = []

    def mk(li):
        def h(mod, inp, out):
            calls[li] = calls.get(li, 0) + 1
            W[(li, calls[li])] = out[1].detach()
        return h
    for li, lay in enumerate(E.R.loc["layers"]):
        hooks.append(lay.self_attn.register_forward_hook(mk(li)))
    try:
        for c in cfgs.values():
            c._attn_implementation = "eager"
        import copy
        E.R.set_depth(D)
        E.R.model(input_ids=torch.as_tensor(qp)[None], use_cache=True,
                  **({"cache": copy.deepcopy(nat)} if M == "dory" else {"past_key_values": copy.deepcopy(nat)}))
    finally:
        for k, c in cfgs.items():
            c._attn_implementation = old[k]
        for h in hooks:
            h.remove()
    n_chk = 0
    for (l_, p), rows in att.items():
        w = W[(l_, p)][0]  # [H, q, Lk]
        Lk = w.shape[-1]
        off = n_hist + len(qp) - Lk
        for name, row in (("q", 0), ("e", len(qp) - 1)):
            sl = [a - off for a in spans["dep"] if 0 <= a - off < Lk]
            ref = float(w[:, row, sl].sum(-1).mean()) if sl else 0.0
            assert abs(ref - rows[name]["dep"]) < 1e-4, (l_, p, name, ref, rows[name]["dep"])
            n_chk += 1
    assert n_chk >= 2 * (e - s) * D


def test_q_swap_positional_check_and_locality():
    """Q swap at (last core layer, pass D): pe_ok; the swap leaves pass < D untouched (the query row of a depth-(D-1)
    read is unaffected is not testable in one forward, so check the recorded pass-(D-1) attention is unchanged)."""
    E = engine()
    ctx, probe, cands, n_prompt = toy_cut(E)
    n_hist = len(ctx) - 1
    nat = E.prefill(ctx[:-1], D)
    qp = [ctx[-1]] + probe
    spans = {"hist": list(range(n_hist))}
    A2 = p2_arms(D, E.g.core, alt=False)
    b0 = E.branch(E.edit_copy(nat, None, n_hist, n_prompt), n_hist, qp, cands, D, rec=spans)
    spec = A2["llast_Q1"]
    b1 = E.branch(E.edit_copy(nat, spec, n_hist, n_prompt), n_hist, qp, cands, D, qspec=spec, rec=spans)
    assert b1["pe_ok"] is True
    for (l_, p) in b0["att"]:
        if p < D:
            assert b0["att"][(l_, p)] == b1["att"][(l_, p)], (l_, p)
    L = spec["layer"]
    assert b0["att"][(L, D)] != b1["att"][(L, D)]


if __name__ == "__main__":
    import inspect
    fns = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and inspect.isfunction(f)
           and f.__module__ == "__main__"]
    for n, f in fns:
        f()
        print("ok", n, flush=True)
    print(f"all {len(fns)} tests passed ({M})")
