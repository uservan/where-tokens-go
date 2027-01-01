"""Lane RB R6 tests: Q3 H / R reuse, per-pass slopes on irregular intervals, D_g = D_H + D_R, validated-cell filter.
  PYTHONPATH=src .venv/bin/python tests/test_r6.py
"""
import sys

import numpy as np

sys.path.insert(0, "src")
import r6_stats as R6  # noqa: E402


def grid(rng, depths, bad=()):
    cells = {}
    for r in depths:
        for k in range(1, r + 1):
            cells[f"{r},{k}"] = dict(m=float(rng.normal()), ok=(r, k) not in bad)
    return cells


def rows(n=24, m="ouro", bad=(), seed=0):
    rng = np.random.default_rng(seed)
    ds = {"ouro": (1, 2, 3, 4), "dory": (1, 2, 4)}[m]
    return [dict(key=f"k{i}", model=m, base=f"b{i // 2}", world="AB"[i % 2], stratum=f"s{i % 3}", cells=grid(rng, ds, bad))
            for i in range(n)]


def test_identity_and_per_pass():
    R = rows(m="dory")
    U = R6.unit_decomps(R, "dory")
    for u in U:
        d = u["ivs"][(2, 4)]
        assert abs(d["H"] + d["R"] - d["g"]) < 1e-12
        pp = R6.per_pass(d)
        assert abs(pp["g_pp"] - d["g"] / 2) < 1e-12           # 2->4 is one two-pass interval, slope labelled
        x = R6.early_late_unit(u, (1, 2), (2, 4))
        assert abs(x["resid"]) < 1e-12 and abs(x["D_g"] - (x["D_H"] + x["D_R"])) < 1e-12


def test_validated_filter_and_early_choice():
    # Ouro: P0 has no depth-2 intervention verdict -> M(2,1) invalid -> interval 1->2 not decomposable on validated cells
    R = rows(m="ouro", bad={(2, 1)})
    U = R6.unit_decomps(R, "ouro", validated_only=True)
    assert all((1, 2) not in u["ivs"] for u in U) and R6.choose_early(U, "ouro") == (2, 3)
    Ua = R6.unit_decomps(R, "ouro", validated_only=False)
    assert R6.choose_early(Ua, "ouro") == (1, 2)
    # Dory with M(2,1) invalid: no earlier interval at all -> early/late unavailable, reported as such
    Rd = rows(m="dory", bad={(2, 1)})
    IV, EL, ID, _ = R6.analyze("dory", "blind", Rd, 200, True)
    assert EL and EL[0]["n"] == 0 and "no earlier interval" in EL[0]["note"]


def test_analyze_bootstrap_identity():
    R = rows(m="ouro", n=40, seed=3)
    IV, EL, ID, _ = R6.analyze("ouro", "blind", R, 300, True)
    assert all(r.get("HR_identity_max_abs_resid", 0) <= 1e-9 for r in ID if "HR_identity_max_abs_resid" in r)
    ch = [r for r in EL if r["measure"].startswith("bootstrap-mean identity")]
    assert ch and abs(ch[0]["estimate"]) < 1e-5
    e = {r["measure"]: r for r in EL}
    assert abs(e["D_g_pp"]["estimate"] - e["D_H_pp"]["estimate"] - e["D_R_pp"]["estimate"]) < 1e-4
    assert any(r["measure"].startswith("share |H|") for r in IV)


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
