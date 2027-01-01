"""Phase P lane PC, P4 CPU tests: tie-aware Spearman, quartile unit selection, item statistics.
  PYTHONPATH=src .venv/bin/python tests/test_p4.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import numpy as np  # noqa: E402


def test_spearman_ties():
    import p4_stats as S
    assert S.ranks([3, 1, 1, 2]).tolist() == [3.0, 0.5, 0.5, 2.0]
    assert abs(S.spearman([1, 2, 3, 4], [10, 20, 30, 40]) - 1) < 1e-12
    assert abs(S.spearman([1, 2, 3, 4], [4, 3, 2, 1]) + 1) < 1e-12
    assert S.spearman([1, 1, 1, 1], [1, 2, 3, 4]) is None
    assert S.spearman([1, 2, 3], [1, 2, 3]) is None


def test_quartile_units():
    import p4_run as P
    rng = np.random.default_rng(0)
    n = 200
    mo, js, en = rng.random(n), rng.random(n), rng.random(n)
    U, info = P.quartile_units(mo, js, en, 20, n, "u1")
    kinds = [u["kind"] for u in U]
    assert kinds.count("hm_lj") == 2 and kinds.count("lm_hj") == 2
    for u in U:
        t = u["tok"][0]
        assert 20 <= t < n
        if u["kind"] == "hm_lj":
            assert mo[t] >= info["q75m"] and js[t] <= info["q25j"]
        if u["kind"].endswith("_ctl"):
            assert info["q25m"] < mo[t] < info["q75m"]
    assert len({u["tok"][0] for u in U}) == len(U)
    U2, _ = P.quartile_units(mo, js, en, 20, n, "u1")
    assert U2 == U   # deterministic


def test_item_values():
    import p4_stats as S

    def unit(name, kind, dm, att, mo, ctl_of=None):
        return dict(name=name, kind=kind, ctl_of=ctl_of, motion=mo, js_sd=mo / 2, attn_mean=[att, att, att, att],
                    kd1={"8": [None, .1, .2, .3]}, causal=dict(roll_all=dict(dm=dm), swap_2=dict(dm=dm / 2)))
    U = [unit("state", "parent", -2.0, .3, .5), unit("op", "parent", -1.0, .2, .4),
         unit("ctl0:state:0", "control", -0.1, .05, .1, "state"), unit("ctl0:op:3", "control", -0.2, .06, .2, "op"),
         unit("hm_lj0", "hm_lj", -0.3, .01, .9), unit("hm_lj0_ctl", "hm_lj_ctl", -0.1, .02, .5)]
    v = S.item_values(dict(units=U, D=4, readout={"4": 2.0, "1": 0.5}))
    assert abs(v["state_parent_minus_control_absdm"] - 1.9) < 1e-12
    assert abs(v["op_parent_minus_control_dm"] - (-0.8)) < 1e-12
    assert v["rho_attn_vs_absdm"] > 0.5
    assert abs(v["hm_lj_minus_ctl_absdm"] - 0.2) < 1e-12
    assert v["readout_margin_D_minus_1"] == 1.5


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
