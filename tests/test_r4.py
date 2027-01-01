"""Lane RB R4 tests: exact pre-softcap gap identity, post-softcap separation, noise floor, ratios of sums, small late.
  PYTHONPATH=src .venv/bin/python tests/test_r4.py
"""
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, "src")
import rb_common as RB  # noqa: E402
import r4_stats as R4  # noqa: E402


def logsm(x):
    return x - np.log(np.exp(x - x.max()).sum()) - x.max()


def head_scalars(W, z, v, f, softcap=None):
    """a linear head W (vocab x d): logit gap (pre-softcap) and log-softmax gap (post-softcap if a cap is given)."""
    lg = W @ z
    pre = lg[v] - lg[f]
    post_l = softcap * np.tanh(lg / softcap) if softcap else lg
    lp = logsm(post_l)
    return dict(logit_gap=float(pre), lp_gap=float(lp[v] - lp[f]))


def test_identity_no_softcap():
    rng = np.random.default_rng(1)
    W = rng.normal(size=(50, 16))
    za, zb = rng.normal(size=16), rng.normal(size=16)
    v, f = 3, 7
    pa, pb = head_scalars(W, za, v, f), head_scalars(W, zb, v, f)
    x = R4.pair_measures(za, zb, W[v] - W[f], pa, pb, 2, 4)
    assert x["id_err"] < 1e-10 and x["id_err"] <= x["id_tol"]
    # without a softcap the log-softmax normalizer cancels: post == pre
    assert x["post_minus_pre"] < 1e-10
    # norm x norm x cos reconstructs the projection; per-pass slope labelled by interval length
    assert abs(x["w"] * x["dz"] * x["cos"] - x["proj"]) < 1e-10 and abs(x["dz_pp"] - x["dz"] / 2) < 1e-12


def test_softcap_reported_separately():
    rng = np.random.default_rng(2)
    W = rng.normal(size=(50, 16)) * 3
    za, zb = rng.normal(size=16), rng.normal(size=16)
    pa, pb = head_scalars(W, za, 3, 7, softcap=5.0), head_scalars(W, zb, 3, 7, softcap=5.0)
    x = R4.pair_measures(za, zb, W[3] - W[7], pa, pb, 1, 2)
    assert x["id_err"] < 1e-10           # identity holds on the PRE-softcap gap
    assert x["post_minus_pre"] > 1e-6    # post-softcap differs and is reported separately


def test_repeat_noise():
    pre = dict(div_pos=1, value=dict(lp=[-1.0, -2.0, -.5]), foil=dict(lp=[-1.0, -3.0]),
               repeat=dict(value=[-1.0, -2.01, -.5], foil=[-1.0, -3.0]))
    assert abs(R4.tok_repeat_noise(pre) - 0.01) < 1e-12
    assert R4.tok_repeat_noise(dict(div_pos=None)) is None and R4.tok_repeat_noise(dict(div_pos=0, value={})) is None


def fake_units(n=30, seed=3):
    rng = np.random.default_rng(seed)
    U = []
    for i in range(n):
        for (a, b, scale) in ((1, 2, 1.0), (2, 4, 0.3)):
            w = rng.normal(size=8)
            za = rng.normal(size=8)
            zb = za + scale * rng.normal(size=8)
            pa = dict(logit_gap=float(w @ za), lp_gap=float(w @ za))
            pb = dict(logit_gap=float(w @ zb), lp_gap=float(w @ zb))
            x = R4.pair_measures(za, zb, w, pa, pb, a, b)
            for s in ("dev", "blind"):
                y = dict(x, uid=f"u{i}", base=f"b{i}", stratum=f"s{i % 2}", split=s, synthetic=True,
                         g_seq=x["dgap_pre"] * 1.1)
                U.append(y)
    return U


def test_summary_ratios_small_late():
    d = tempfile.mkdtemp()
    RB.FROZEN = os.path.join(d, "frozen.json")
    U = fake_units()
    tau = 0.05
    S, E, SM, ID = R4.summarize_model("fake", U, tau, 300)
    # identity rows: all within tolerance
    assert ID and all(r["id_within_tol"] == r["units"] for r in ID)
    # alignment ratio of sums equals sum(proj)/sum(|w||dz|) over kept units (per-base means, equal strata)
    bl = [x for x in U if x["split"] == "blind" and (x["a"], x["b"]) == (1, 2)]
    keep = [x for x in bl if abs(x["dgap_pre"]) >= tau]
    al = [r for r in S if r["split"] == "blind" and r["a"] == 1 and r["measure"] == "align_ratio_of_sums"][0]
    num = np.mean([np.mean([x["proj"] for x in keep if x["stratum"] == s]) for s in ("s0", "s1")])
    den = np.mean([np.mean([x["wdz"] for x in keep if x["stratum"] == s]) for s in ("s0", "s1")])
    assert abs(al["estimate"] - num / den) < 1e-5
    exc = [x for x in bl if abs(x["dgap_pre"]) < tau]
    assert al["excluded_units"] == len(exc)
    # early/late rows (late has smaller per-pass displacement by construction)
    dz = [r for r in E if r["split"] == "blind" and r["measure"] == "late-early dz_pp"][0]
    assert dz["estimate"] < 0
    # small-late rows use a dev-frozen threshold
    assert SM and all(r["threshold_source"] in ("frozen", "frozen_now") for r in SM)
    import json
    assert any(k.startswith("r4_reldz_q25|fake") for k in json.load(open(RB.FROZEN)))


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
