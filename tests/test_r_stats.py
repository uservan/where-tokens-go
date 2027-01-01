"""CPU tests for Phase R lane RA analysis layers (src/r12_stats.py, src/r78_stats.py) on synthetic fake cohorts:
tie exclusion, seed pairings, decomposition reconstruction inside analyse(), R7 outcomes, R8 standardization
(single cell => standardized == raw; empty-cell exclusion). Run: PYTHONPATH=src .venv/bin/python tests/test_r_stats.py"""
import collections
import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import r12_stats as S  # noqa: E402
import r78_stats as S7  # noqa: E402
from r_cohorts import Cohort  # noqa: E402


def fake_pre(n=60, seed=0, tie_units=()):
    rng = random.Random(seed)
    units, data = {}, {1: {}, 2: {}, 3: {}}
    for i in range(n):
        u = f"q{i}"
        units[u] = dict(stratum="s" + str(i % 3), cluster=f"g{i // 2}", split="blind", synthetic=True, family="f", length=4)
        for P in (1, 2, 3):
            reps = {}
            for w in ("A", "B"):
                m = rng.gauss(.3 * P, 1.0)
                if u in tie_units and P == 2:
                    m = 0.0
                reps[w] = dict(m=m, lc=-1.0, lf=-1.0 - m, H=1.0, top=None, top1=None, runtime="fake")
            data[P][u] = reps
    return Cohort("pre_fake", "tml", "synthetic", (1, 2, 3), "world", units, data)


def fake_gen(n=80, seed=1):
    rng = random.Random(seed)
    units, data = {}, {1: {}, 2: {}, 4: {}}
    for i in range(n):
        u = f"b{i}"
        units[u] = dict(stratum="s" + str(i % 2), cluster=u, split="dev" if i % 5 == 0 else "blind", synthetic=True,
                        family="f", length=4 * (1 + i % 2))
        for P in (1, 2, 4):
            data[P][u] = {s: dict(y=int(rng.random() < .5 + .1 * P), cat="correct", n_gen=100 + rng.randint(0, 50), t_sec=1.0,
                                  pred=rng.choice("AB")) for s in (8101, 8102)}
            for r in data[P][u].values():
                if not r["y"]:
                    r["cat"] = "wrong"
    return Cohort("gen_fake", "dory", "synthetic", (1, 2, 4), "seed", units, data, info=dict(seeds=(8101, 8102)))


def test_exclude_rule_drops_ties():
    C = fake_pre(tie_units={"q0", "q1"})
    U = sorted(C.units)
    A_s = S.pair_arrays(C, U, 1, 2, "strict")
    A_e = S.pair_arrays(C, U, 1, 2, "exclude")
    assert "q0" in A_s["CC"] and "q0" not in A_e["CC"] and "q5" in A_e["CC"]
    # half: tie at depth 2 counts 1/2
    A_h = S.pair_arrays(C, U, 1, 2, "half")
    assert abs(A_h["yb"]["q0"] - .5) < 1e-12


def test_seed_pairings():
    C = fake_gen()
    U = sorted(C.units)
    same = S.pair_arrays(C, U, 1, 2)
    cross = S.pair_arrays(C, U, 1, 2, cross=True)
    u = U[0]
    # marginal accuracies are identical under both pairings; only the joint table differs
    assert abs((same["CC"][u] + same["CW"][u]) - (cross["CC"][u] + cross["CW"][u])) < 1e-12
    assert abs((same["CC"][u] + same["WC"][u]) - (cross["CC"][u] + cross["WC"][u])) < 1e-12
    base = S.seed_baseline_arrays(C, U, 1)
    y = [C.data[1][u][s]["y"] for s in (8101, 8102)]
    assert abs(base["CW"][u] + base["WC"][u] - float(y[0] != y[1])) < 1e-12


def test_analyse_decomposition_and_identity():
    for C in (fake_pre(), fake_gen()):
        out = collections.defaultdict(list)
        sp = "blind"
        S.analyse(C, sp, 300, out)
        rec = [r for r in out["decomp"] if r["measure"] == "recon_err" and r.get("rule") == "strict"]
        assert rec and all(r["passes_check"] for r in rec), rec
        gi = [r for r in out["transitions"] if r["measure"] == "g_identity_err"]
        assert gi and all(r["passes_check"] for r in gi)
        # irregular interval flagged for 2->4
        if C.rep_kind == "seed":
            assert any(r["interval"] == "2->4" and r["irregular"] for r in out["transitions"])
            dd = {r["measure"]: r for r in out["decomp"] if r.get("contrast") == "first_vs_last" and r.get("rule") == "strict"}
            assert dd["passes_late"] if "passes_late" in dd else True
            e = [r for r in out["decomp"] if r.get("contrast") == "first_vs_last" and r["measure"] == "dacc_per_pass_late"][0]
            g = [r for r in out["transitions"] if r["interval"] == "2->4" and r["measure"] == "dacc" and r["rule"] == "strict"][0]
            assert abs(e["estimate"] - g["estimate"] / 2) < 1e-5


def test_r7_outcomes():
    C = fake_gen()
    U = sorted(C.units)
    A = S7.outcome_arrays(C, U)
    u = U[3]
    ys = {s: [C.data[P][u][s]["y"] for P in (1, 2, 4)] for s in (8101, 8102)}
    exp = np.mean([float(v[1] < 1 and v[2] >= 1) for v in ys.values()])
    assert abs(A["late_rescue"][u] - exp) < 1e-12
    tot = sum(A[f"first_stable_d{P}"][u] for P in (1, 2, 4)) + A["first_stable_never"][u]
    assert abs(tot - 1) < 1e-12


def test_r8_single_cell_equals_raw_and_empty_cells():
    C = fake_gen()
    bins = {"gen_fake|dory|synthetic": {"log_len": {"cut": [1e9, 2e9]}}}  # everything in the lowest length bin
    # one difficulty level too: make lengths equal and seed predictions agree
    for u in C.units:
        C.units[u]["length"] = 4
        for P in C.depths:
            for r in C.data[P][u].values():
                r["pred"] = "A"
    out = collections.defaultdict(list)
    S7.r8(C, "blind", 300, bins, out)
    rows = {(r.get("rate"), r.get("role"), r["measure"]): r for r in out["r8"]}
    for rate in ("c", "r"):
        for role in ("early", "late"):
            a, b = rows[(rate, role, f"{rate}_raw")], rows[(rate, role, f"{rate}_standardized")]
            assert abs(a["estimate"] - b["estimate"]) < 1e-9, (a, b)
    ov = [r for r in out["r8"] if r["measure"] == "overlap_share_pooled"]
    assert all(abs(r["estimate"] - 1) < 1e-9 for r in ov)
    # bins missing -> unavailable, never silently computed
    out2 = collections.defaultdict(list)
    S7.r8(C, "blind", 100, {}, out2)
    assert out2["r8"][0]["missing"] and "unavailable" in out2["r8"][0]["status"]


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f):
            f()
            n += 1
            print("ok", k)
    print(f"{n} tests passed")
