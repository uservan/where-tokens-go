"""Tests for src/n6_link.py (no pytest): PYTHONPATH=src .venv/bin/python tests/test_n6.py"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import n6_link as L  # noqa: E402


def test_slope_matches_lstsq():
    rng = np.random.default_rng(0)
    n = 60
    x = rng.normal(size=n)
    c = rng.normal(size=n)
    y = 2.0 * x - 0.5 * c + rng.normal(size=n) * .1
    Xd = np.column_stack([np.ones(n), L.zscore(x), L.zscore(c)])
    W = rng.integers(0, 3, size=(50, n)).astype(float)
    pt, bs = L.slope_draws(Xd, y, W)
    assert abs(pt - np.linalg.lstsq(Xd, y, rcond=None)[0][1]) < 1e-10
    for b in range(5):     # each draw equals weighted least squares with those counts
        w = W[b]
        ref = np.linalg.lstsq(Xd * np.sqrt(w)[:, None], y * np.sqrt(w), rcond=None)[0][1]
        assert abs(bs[b] - ref) < 1e-5, (bs[b], ref)
    # unit weights reproduce the point estimate
    _, b1 = L.slope_draws(Xd, y, np.ones((3, n)))
    assert np.allclose(b1, pt, atol=1e-6)


def test_degenerate_draw_nan():
    x = np.array([-2.5, -1.5, -.5, .5, 1.5, 2.5])
    Xd = np.column_stack([np.ones(6), x])
    W = np.array([[6, 0, 0, 0, 0, 0], [1, 1, 1, 1, 1, 1], [3, 3, 0, 0, 0, 0], [2, 0, 1, 1, 1, 1]], float)
    _, bs = L.slope_draws(Xd, 3.0 * x, W)
    assert np.isnan(bs[0]) and abs(bs[1] - 3.0) < 1e-6   # one unit: no predictor variance
    assert np.isnan(bs[2])                                 # two distinct units < p + 3
    assert abs(bs[3] - 3.0) < 1e-6


def test_zscore_constant():
    assert L.zscore([1, 1, 1]) is None
    z = L.zscore([1, 2, 3])
    assert abs(z.mean()) < 1e-12 and abs(z.std() - 1) < 1e-12


def test_combine_domain_weighting():
    per = {"a": (1.0, np.array([1.0, 1.0])), "b": (3.0, np.array([3.0, 3.0])), "c": (10.0, np.array([10.0, 10.0]))}
    dom = {"a": "x", "b": "x", "c": "y"}.get
    pt, bs = L.combine(per, dom, "domain")
    assert pt == (2.0 + 10.0) / 2 and np.allclose(bs, 6.0)
    pt, _ = L.combine(per, dom, "cell")
    assert abs(pt - 14 / 3) < 1e-12
    assert L.combine({}, dom, "cell") == (None, None)


def test_median_split_and_ties():
    assert L.median_split([1, 1, 1, 1]) is None
    m = L.median_split([1, 2, 3, 4])
    assert m.tolist() == [False, False, True, True]
    m = L.median_split([1, 1, 1, 5])          # ties at the median go low
    assert m.tolist() == [False, False, False, True]


def test_wmean_and_corr():
    v = np.array([1., 2., 3.])
    pt, bs = L.wmean_draws(v, np.array([[1, 1, 1], [0, 0, 2], [0, 0, 0]], float))
    assert pt == 2 and bs[0] == 2 and bs[1] == 3 and np.isnan(bs[2])
    pt, bs = L.corr_draws([1, 2, 3, 4], [2, 4, 6, 8.5], np.ones((2, 4)))
    assert pt > .99 and np.allclose(bs, pt)
    pt, _ = L.corr_draws([1, 1, 1], [1, 2, 3], np.ones((1, 3)))
    assert np.isnan(pt)


def test_status_combination():
    assert L.combine_status(["available", "available"]) == "available"
    s = L.combine_status(["available", "interim (x not completed)"])
    assert s.startswith("interim") and "x not completed" in s
    s = L.combine_status(["interim (a)", "diagnostic (TML)"])
    assert s.startswith("diagnostic") and "a" in s and "TML" in s
    assert L.combine_status([]) == "unavailable"
    assert L.combine_status(["available", "unavailable"]).startswith("unavailable")


def test_bh_all_skips_none():
    rows = [dict(p=.01), dict(p=None), dict(p=.04), dict(p=.5)]
    L.bh_all(rows)
    assert "q_bh" not in rows[1] and abs(rows[0]["q_bh"] - .03) < 1e-9 and rows[3]["q_bh"] == .5


def test_stat_row_floor_and_degenerate():
    r = L.stat_row(0.0, np.zeros(1000), 10)
    assert r["p"] is None and r["note"] == "degenerate bootstrap"
    r = L.stat_row(1e-12, np.random.default_rng(1).normal(size=1000) * 1e-3, 10)
    assert r["p"] == 1.0           # i_boot NUM_FLOOR


def _fake_ledger():
    led = {}
    for ds, dom in (("d1", "logic"), ("d2", "logic"), ("d3", "science"), ("d4", "arithmetic")):
        for i in range(30):
            q = f"n-{ds}-{i}"
            led[q] = dict(id=q, kind="natural", dataset=ds, domain=dom, group=f"g{i // 2}", split="blind", stress=False)
    led["n-dev-0"] = dict(id="n-dev-0", kind="natural", dataset="d1", domain="logic", group="x", split="dev", stress=False)
    led["n-st-0"] = dict(id="n-st-0", kind="natural", dataset="s", domain="logic", group="x", split="blind", stress=True)
    return led


def test_panel_excludes_dev_and_stress_and_clusters_jointly():
    P = L.Panel("natural", _fake_ledger())
    assert "n-dev-0" not in P.units and "n-st-0" not in P.units and len(P.units) == 120
    W = P.J.W
    assert W.shape == (L.NDRAW, 120)
    a, b = P.J.ix["n-d1-0"], P.J.ix["n-d1-1"]          # same passage cluster -> identical weights in every draw
    assert np.array_equal(W[:, a], W[:, b])
    assert np.allclose(W[:, [P.J.ix[u] for u in P.units if P.ds[u] == "d1"]].sum(1), 30)


def test_build_links_and_seed_independence():
    led = _fake_ledger()
    rng = np.random.default_rng(3)
    qs = [q for q, v in led.items() if v["split"] == "blind" and not v["stress"]]
    n5 = {"dory": {}}
    n2 = {"dory": {}}
    for q in qs:
        u0 = rng.normal()
        n5["dory"][q] = {"n5_u0": u0, "n5_cap0": 0.0, "n5_rr_cost": 10 * u0 + rng.normal(), "n5_rr_cost@s14103": 5 * u0,
                         "n5_rr_succ": rng.normal() * .01}
        n2["dory"][q] = {"n2_acc": .1 * u0 + rng.normal() * .01, "n2_s_wrong": float(rng.random() < .3),
                         "n2_s_capped": float(rng.random() < .2)}
    plen = {q: float(rng.normal()) for q in qs}
    st = {"dory": dict(status="available", runtime="x")}
    st_i = {"dory": dict(status="interim (lane running)", runtime="y")}
    data, sst = L.build(led, n2=(n2, st), n5n=(n5, st_i), plen=plen)
    specs = L.link_specs(data)
    s = [x for x in specs if x["predictor"] == "n5_u0" and x["outcome"].startswith("n5_rr_cost")]
    assert len(s) == 1 and s[0]["outcome"] == "n5_rr_cost@s14103", s     # independent seed enforced
    assert any(x["predictor"] == "n5_u0" and x["outcome"] == "n2_acc" for x in specs)
    assert all(not (L.VARS[x["predictor"]][0] == L.VARS[x["outcome"].split("@")[0]][0] != "n5") for x in specs)
    panels = {"natural": L.Panel("natural", led), "synthetic": L.Panel("synthetic", led)}
    rows, lodo = L.run_links(panels, data, sst, [x for x in s])
    adj = [r for r in rows if r["spec"] == "adjusted"][0]
    sd = {d: np.std([n5["dory"][q]["n5_u0"] for q in qs if led[q]["dataset"] == d]) for d in ("d1", "d2", "d3", "d4")}
    want = np.mean([5 * (sd["d1"] + sd["d2"]) / 2, 5 * sd["d3"], 5 * sd["d4"]])   # datasets within domain, then domains
    assert abs(adj["estimate"] - round(want, 5)) < 2e-5, (adj["estimate"], want)
    assert adj["status"].startswith("interim") and adj["n"] == 120 and adj["n_datasets"] == 4
    assert "cov_cap" in adj["covariates"] and "cov_shallow" in adj["covariates"]
    assert adj["lodo_stable"] and adj["n_domains"] == 3
    assert {r["view"] for r in lodo} == {"domain_only", "leave_out"}
    subs = L.run_subgroups(panels, data, sst, specs)
    assert all(L.VARS[r["subgroup_by"]][1] == "pred" for r in subs) and subs
    e = [r for r in L.run_links(panels, data, sst, [x for x in specs if x["kind"] == "effect_effect"])[0]]
    assert all(r["kind"] == "effect_effect" for r in e)


def test_no_text_fields_in_outputs():
    forbidden = ("prompt_text", "reasoning", "out", "ids", "suffix_ids", "text")
    for k in L.VARS:
        assert not any(k == f for f in forbidden)


if __name__ == "__main__":
    fs = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fs:
        f()
        print("ok", f.__name__)
    print(f"{len(fs)} tests passed")
