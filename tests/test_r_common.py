"""CPU tests for Phase R lane RA (src/r_common.py): transitions, Daccuracy = P(WC) - P(CW), ties, zero denominators ->
missing, irregular intervals, decomposition sums, exact prefix matching, duplicate-shard prevention, ratio bootstrap.
Run: PYTHONPATH=src .venv/bin/python tests/test_r_common.py"""
import itertools
import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import r_common as R  # noqa: E402


def test_transitions_dacc():
    rng = random.Random(1)
    for _ in range(200):
        n = rng.randint(1, 40)
        ya = [rng.random() < .6 for _ in range(n)]
        yb = [rng.random() < .7 for _ in range(n)]
        T = [R.unit_transitions(float(a), float(b)) for a, b in zip(ya, yb)]
        P = {k: np.mean([t[k] for t in T]) for k in ("CC", "CW", "WC", "WW")}
        assert abs(sum(P.values()) - 1) < 1e-12
        x = R.rates(P)
        dacc = np.mean(yb) - np.mean(ya)
        assert abs(x["dacc"] - dacc) < 1e-12
        assert abs(x["dacc"] - (P["WC"] - P["CW"])) < 1e-12
        assert abs(x["p_wc_minus_cw"] - dacc) < 1e-12
        assert abs(x["g"] - dacc) < 1e-12, (x, dacc)
        assert abs(x["churn"] - (P["WC"] + P["CW"])) < 1e-12


def test_fractional_and_seed_pairings():
    # seeds averaged within unit: g identity still exact with fractional indicators
    t = R.avg_transitions([(1, 0), (0, 0), (1, 1)])
    assert abs(sum(t.values()) - 1) < 1e-12
    x = R.rates(t)
    assert abs(x["g"] - x["dacc"]) < 1e-12
    assert abs(x["dacc"] - (1 / 3 - 2 / 3)) < 1e-12
    assert R.avg_transitions([(None, 1)]) is None


def test_zero_denominators_missing():
    all_correct = dict(CC=1.0, CW=0.0, WC=0.0, WW=0.0)
    x = R.rates(all_correct)
    assert np.isnan(x["c"]) and x["e"] == 0 and x["r"] == 0 and x["g"] == 0
    all_wrong = dict(CC=0.0, CW=0.0, WC=0.0, WW=1.0)
    x = R.rates(all_wrong)
    assert np.isnan(x["r"]) and x["c"] == 0 and x["g"] == 0
    arr = R.rates(dict(CC=np.array([1.0, .5]), CW=np.array([0, .1]), WC=np.array([0, .2]), WW=np.array([0, .2])))
    assert np.isnan(arr["c"][0]) and np.isfinite(arr["c"][1])
    assert R.safe_div(1, 0) != R.safe_div(1, 0)  # NaN
    # missing rows in the summary
    row = R.brow(dict(a=1), float("nan"), np.full(100, np.nan), 0)
    assert row["missing"] and row["estimate"] is None and row["p"] is None


def test_ties():
    assert R.classify(0.0) == 0.0 and R.is_tie(0.0) and R.is_tie(5e-9)
    assert R.classify(5e-9, "strict") == 0.0 and R.classify(5e-9, "q1") == 1.0
    assert R.classify(0.0, "half") == .5 and R.classify(-1, "half") == 0.0 and R.classify(2, "half") == 1.0
    assert R.classify(None) is None
    assert not R.pair_ok(0.0, 1.0, "exclude") and R.pair_ok(0.0, 1.0, "strict") and R.pair_ok(.1, 1.0, "exclude")
    # half convention keeps the Daccuracy identity
    t = R.avg_transitions([(R.classify(0.0, "half"), R.classify(1.0, "half"))])
    x = R.rates(t)
    assert abs(x["dacc"] - .5) < 1e-12 and abs(x["g"] - .5) < 1e-12


def test_midpoint_decomposition():
    rng = np.random.default_rng(3)
    for _ in range(500):
        e1, c1, r1, e2, c2, r2 = rng.random(6)
        d = R.midpoint(e1, c1, r1, e2, c2, r2)
        assert d["recon_err"] < 1e-14
        assert abs(d["g1"] - (e1 * c1 - (1 - e1) * r1)) < 1e-15
        assert abs(d["dg"] - (d["term_error_mix"] + d["term_correction"] + d["term_regression"])) < 1e-14
    # vectorized
    d = R.midpoint(*(rng.random((6, 50))))
    assert np.max(d["recon_err"]) < 1e-14
    # from tables: g from rates reproduces dacc, so Dg = Dacc1 - Dacc2
    P1 = dict(CC=.5, CW=.1, WC=.2, WW=.2)
    P2 = dict(CC=.6, CW=.1, WC=.05, WW=.25)
    a, b = R.rates(P1), R.rates(P2)
    d = R.midpoint(a["e"], a["c"], a["r"], b["e"], b["c"], b["r"])
    assert abs(d["dg"] - (b["dacc"] - a["dacc"])) < 1e-14


def test_irregular_intervals():
    assert R.passes(2, 4) == 2 and R.irregular(2, 4) and not R.irregular(1, 2)
    assert R.per_pass(.1, 2, 4) == .05 and R.per_pass(.1, 1, 2) == .1
    assert R.intervals((1, 2, 4)) == [(1, 2), (2, 4)]
    assert R.intervals((1, 3, 5)) == [(1, 3), (3, 5)]


def test_first_stable():
    assert R.first_stable([0, 1, 1]) == 1
    assert R.first_stable([1, 0, 1]) == 2
    assert R.first_stable([1, 1, 0]) is None
    assert R.first_stable([1, 1, 1]) == 0
    assert R.first_stable([0, 0, 0]) is None


def test_prefix_and_dedup_and_shards():
    assert R.prefix_consistent(["a", "a", None]) and not R.prefix_consistent(["a", "b"])
    rows = [dict(key="k1", v=1), dict(key="k2", v=2), dict(key="k1", v=3)]
    out, dup = R.dedup(rows)
    assert dup == 1 and [r["v"] for r in out] == [1, 2]
    w = [dict(item="q1", depth=1, seed=0), dict(item="q1", depth=2, seed=0)]
    have = {R.rkey(item="q1", depth=1, seed=0)}
    miss = R.anti_join(w, have)
    assert miss == [w[1]]
    assert R.rkey(item="q1", depth=1) != R.rkey(item="q1", depth=1, world="B")
    ok = [dict(tag="a", out="x", shard="0/2"), dict(tag="b", out="x", shard="1/2"), dict(tag="c", out="y", shard="0/2")]
    assert R.shard_conflicts(ok) == []
    bad = ok + [dict(tag="d", out="x", shard="1/2")]
    assert ("b", "d") in R.shard_conflicts(bad)
    mixed = ok + [dict(tag="e", out="x", shard="0/3")]
    assert R.shard_conflicts(mixed)


def test_ratio_bootstrap_identity():
    # ratio of stratum-equal means keeps g == dacc exactly in every draw
    rng = random.Random(5)
    units = [f"u{i}" for i in range(60)]
    strat = {u: ("s1" if i < 20 else "s2") for i, u in enumerate(units)}
    ya = {u: float(rng.random() < .5) for u in units}
    yb = {u: float(rng.random() < .6) for u in units}
    Bt = R.RBoot(units, lambda u: strat[u], lambda u: u, b=500)
    arr = {k: {u: R.unit_transitions(ya[u], yb[u])[k] for u in units} for k in ("CC", "CW", "WC", "WW")}
    arr["ya"], arr["yb"] = ya, yb
    P, D, N = Bt.means(arr)
    x = R.rates(D)
    assert np.nanmax(np.abs(x["g"] - x["dacc"])) < 1e-6
    assert np.nanmax(np.abs(x["dacc"] - (D["yb"] - D["ya"]))) < 1e-6
    # point: equal stratum weights
    s1 = [u for u in units if strat[u] == "s1"]
    s2 = [u for u in units if strat[u] == "s2"]
    exp = (np.mean([yb[u] for u in s1]) + np.mean([yb[u] for u in s2])) / 2
    assert abs(P["yb"] - exp) < 1e-9
    row = R.brow(dict(m="x"), P["yb"], D["yb"], N["yb"])
    assert row["lo"] <= row["estimate"] <= row["hi"]


def test_dev_split_frozen():
    a = [R.dev_split("x", i) for i in range(1000)]
    assert a == [R.dev_split("x", i) for i in range(1000)]
    assert 150 < a.count("dev") < 250


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f):
            f()
            n += 1
            print("ok", k)
    print(f"{n} tests passed")
    _ = itertools
