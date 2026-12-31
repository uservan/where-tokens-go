"""Phase N1 unit tests (CPU): prefix selection, multi-site edit hook semantics, stats helpers.
  PYTHONPATH=src .venv/bin/python -m pytest -q tests/test_n1.py
"""
import collections
import os
import sys

import torch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import n1_common as C  # noqa: E402
from n1_edit import MultiSitePatch, unit_random  # noqa: E402


class Toy(torch.nn.Module):
    """prelude -> core layer called P times (pass k = k-th call) -> head; cross-position mixing after the core so that
    a later position depends on earlier ones (causal: position t sees <= t)."""

    def __init__(self, d=8):
        super().__init__()
        torch.manual_seed(0)
        self.core = torch.nn.Linear(d, d)
        self.mix = torch.nn.Linear(d, d)
        self.P = 3

    def forward(self, x):
        h = x
        for _ in range(self.P):
            h = torch.tanh(self.core(h)) + h
        c = torch.cumsum(self.mix(h), dim=1)  # causal mixing
        return h + c


def _run(model, x, patch=None, sites=(), rows=None, offset=0):
    if patch is not None and rows is not None:
        patch.arm(set(sites), offset, model.P, rows)
    try:
        return model(x)
    finally:
        if patch is not None:
            patch.disarm()


def test_identity_exact_and_noop():
    m = Toy()
    p = MultiSitePatch(m.core)
    x = torch.randn(2, 10, 8)
    base = _run(m, x)
    ident = _run(m, x, p, range(10), [dict(kind="identity", alpha=0.0)] * 2)
    noop = _run(m, x, p, range(10), [dict(kind="native", alpha=0.0)] * 2)
    assert torch.equal(base, ident)
    assert torch.equal(base, noop)
    assert p.calls == m.P


def test_rollback_hits_only_sites_and_future():
    m = Toy()
    p = MultiSitePatch(m.core)
    x = torch.randn(1, 10, 8)
    base = _run(m, x)
    rb = _run(m, x, p, {4, 5}, [dict(kind="rollback", alpha=1.0)])
    assert torch.equal(base[:, :4], rb[:, :4])          # earlier positions untouched
    assert not torch.allclose(base[:, 4:], rb[:, 4:])  # edited and later positions change
    # log: ||delta|| == ||u|| for alpha 1
    for q, b, nu, nh, nd, nn in p.log:
        assert abs(nu - nd) < 1e-5


def test_random_norm_matched_and_fixed():
    m = Toy()
    p = MultiSitePatch(m.core)
    x = torch.randn(1, 6, 8)
    _run(m, x, p, {2, 3}, [dict(kind="random", alpha=1.0, seed=417001, item="q")])
    l1 = list(p.log)
    for q, b, nu, nh, nd, nn in l1:
        assert abs(nu - nd) < 1e-5
    r1, r2 = unit_random(8, 417001, "q", 2), unit_random(8, 417001, "q", 2)
    assert torch.equal(r1, r2) and abs(float(r1.norm()) - 1) < 1e-12
    assert not torch.equal(r1, unit_random(8, 417001, "q", 3))


def _core_loop(m, x):
    h = x
    for _ in range(m.P):
        h = torch.tanh(m.core(h)) + h
    return h


def test_offset_incremental_equals_oneshot_sites():
    """sites are absolute positions: token-by-token calls with offsets == one call over all positions."""
    m = Toy()
    p = MultiSitePatch(m.core)
    x = torch.randn(1, 6, 8)
    row = [dict(kind="rollback", alpha=1.0)]
    p.arm({3, 4}, 0, m.P, row)
    one = _core_loop(m, x)
    p.disarm()
    inc = []
    for t in range(6):
        p.arm({3, 4}, t, m.P, row)
        inc.append(_core_loop(m, x[:, t:t + 1]))
        p.disarm()
    inc = torch.cat(inc, 1)
    assert torch.allclose(one, inc, atol=1e-6)
    p.arm(set(), 0, m.P, row)
    base = _core_loop(m, x)
    p.disarm()
    assert torch.equal(base[:, :3], one[:, :3]) and not torch.allclose(base[:, 3:5], one[:, 3:5])
    assert torch.equal(base[:, 5:], one[:, 5:])  # position-wise core: site edits do not leak sideways


def test_select_prefixes():
    rows = [dict(qid=f"q{i}", n_gen=n, prompt_ids=[1] * 5, key=str(i), task="t") for i, n in enumerate(range(100, 8192, 40))]
    out, short = C.select_prefixes("dory", 1, rows)
    out2, _ = C.select_prefixes("dory", 1, list(reversed(rows)))
    assert out == out2  # order independent
    assert len(out) == 100 and not short
    assert len({r["qid"] for r in out}) == 100
    cnt = collections.Counter(r["bin"] for r in out)
    assert all(v == 20 for v in cnt.values())
    for r in out:
        lo, hi = map(int, r["bin"].split("-"))
        assert lo <= r["cut"] < min(hi, r["n_gen"])


def test_select_prefixes_shortfall_carries_down():
    rows = [dict(qid=f"q{i}", n_gen=n, prompt_ids=[1] * 5, key=str(i), task="t") for i, n in enumerate([5000] * 5 + [1500] * 200)]
    out, short = C.select_prefixes("dory", 1, rows)
    assert short["4096-8192"] == 15 and len(out) == 100


def test_gate_logic():
    import n1_stats as S
    base = dict(model="dory", n_prefixes=0, greedy_agreement=.995, lp_err_median=.002, repeat_state_maxabs=0.0, noop_state_maxabs=0.0,
                identity_all_sites_state_maxabs=0.0, edit_identity_vs_native_max=0.0, edit_noop_vs_native_max=0.0,
                reset_state_maxabs=0.0, causal_prior_state_maxabs=0.0, incr_vs_chunk_js_max=1e-8, incr_top1_min=1.0,
                batch_vs_single_lp_max=1e-3, batch_top1_min=1.0, edit_batch_identity_row_max=0.0, edit_batch_vs_single_max=1e-3,
                edit_batch_top1_min=1.0, edit_rollback_incr_vs_oneshot_js_max=1e-7, edit_random_incr_vs_oneshot_js_max=1e-7,
                edit_downstream_changed_all=True, edit_prior_positions_maxabs=0.0)
    F = S.gate(dict(base), 4)
    assert all(v for k, v in F.items() if k not in ("complete", "all"))
    assert not S.gate(dict(base, greedy_agreement=.989), 4)["reference"]
    assert not S.gate(dict(base, lp_err_median=.021), 4)["reference"]
    assert not S.gate(dict(base, edit_identity_vs_native_max=1e-9), 4)["exact_repeat_noop_identity_reset"]
    assert not S.gate(dict(base, causal_prior_state_maxabs=1e-7), 4)["causal"]
    assert not S.gate(dict(base, edit_prior_positions_maxabs=1e-7), 4)["persistence"]
    assert S.gate(dict(base), 1)["persistence"] is None


if __name__ == "__main__":
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f):
            f()
            print("ok", k)
