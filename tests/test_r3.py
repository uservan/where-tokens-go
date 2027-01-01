"""Lane RB R3 tests: frozen transitions / ties, trajectory and start-state classes, state motion, grouped bootstrap.
  PYTHONPATH=src .venv/bin/python tests/test_r3.py
"""
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, "src")
import rb_common as RB  # noqa: E402
import r3_stats as R3  # noqa: E402


def test_labels_ties():
    assert RB.label(0.3) == "C" and RB.label(-0.3) == "W"
    assert RB.label(0.0) == "T" and RB.label(5e-9) == "T" and RB.label(-5e-9) == "T"
    assert RB.label(0.0, "ge0") == "C" and RB.label(0.0, "q1") == "W" and RB.label(5e-9, "q1") == "C"
    assert RB.label(None) is None and RB.label(float("nan")) is None
    assert RB.transition(-1, 2) == "WC" and RB.transition(1, -2) == "CW" and RB.transition(1, 1) == "CC"
    assert RB.transition(-1, -1) == "WW" and RB.transition(0.0, 1) == "TC" and RB.transition(None, 1) is None
    # agrees with lane RA's frozen classify on strict (ties not correct)
    import r_common
    for m in (-1, -1e-9, 0.0, 1e-9, 2e-8, 3):
        assert (RB.label(m) == "C") == (r_common.classify(m, "strict") == 1.0)
        assert RB.label(m) == "T" or not r_common.is_tie(m)


def test_traj_position():
    assert RB.trajectory_class([1, 2, 3]) == "persistent_correct"
    assert RB.trajectory_class([-1, -2, -0.5]) == "persistent_wrong"
    assert RB.trajectory_class([-1, 2, 3]) == "mixed" and RB.trajectory_class([1, 0.0, 2]) == "mixed"
    assert RB.position_class(-1, 0.1, 0.5) == "confident_wrong"
    assert RB.position_class(1, 0.1, 0.5) == "low_entropy_correct"
    assert RB.position_class(1, 0.9, 0.5) == "correct_other" and RB.position_class(-1, 0.9, 0.5) == "wrong_other"
    assert RB.position_class(0.0, 0.1, 0.5) == "tie" and RB.position_class(1, 0.1, None) is None


def test_state_pair():
    za = np.array([3.0, 4.0])
    zb = np.array([3.0, 4.0])
    s = R3.state_pair(za, zb, 2, 4)
    assert abs(s["motion"]) < 1e-12 and s["upd"] == 0
    zb = np.array([6.0, 8.0])
    s = R3.state_pair(za, zb, 2, 4)
    assert abs(s["motion"]) < 1e-12 and abs(s["rel_l2"] - 1) < 1e-12 and abs(s["upd_pp"] - 2.5) < 1e-12
    s = R3.state_pair(np.array([1.0, 0]), np.array([0, 1.0]), 1, 2)
    assert abs(s["motion"] - 1) < 1e-12


def fake_sites(n=40, seed=0):
    rng = np.random.default_rng(seed)
    S = []
    for i in range(n):
        base, st = f"b{i // 2}", f"s{i % 4}"
        m1 = rng.normal()
        m2 = m1 + rng.normal()
        m3 = m2 + rng.normal(scale=.5)
        for (a, b, ma, mb) in ((1, 2, m1, m2), (2, 4, m2, m3)):
            S.append(dict(uid=f"u{i}", a=a, b=b, m_a=ma, g=mb - ma, m_b=mb, js=abs(mb - ma) / 10, tail=0.0,
                          H_a=float(rng.uniform(0, 3)), base=base, stratum=st, synthetic=True, split="blind",
                          motion=float(rng.uniform(0, .1)), rel_l2=.1, upd=1.0, upd_pp=1.0 / (b - a)))
    return S


def test_analyze_groups():
    d = tempfile.mkdtemp()
    RB.FROZEN = os.path.join(d, "frozen.json")
    S = fake_sites()
    R3._NATIVE_CACHE[("fake", "dev")] = [dict(s, split="dev") for s in S]
    R3.attach(S, {})
    T, G, C, TR, P, lab = R3.analyze("fake", "blind", "synthetic", S, 200)
    # transition counts add up (no ties in continuous fakes)
    for t in T:
        assert sum(t[k] for k in R3.TRANS_ALL) + t["ties"] == t["units"]
    # frozen entropy threshold written once and reused
    import json
    fr = json.load(open(RB.FROZEN))
    assert any(k.startswith("r3_Hq25|fake|synthetic|1->2") for k in fr)
    # contrast WC - WW equals the difference of the two group means
    def g(iv, grp, mt):
        return [r for r in G if r["interval"] == iv and r["group"] == grp and r["metric"] == mt][0]["estimate"]
    iv = RB.interval_label(1, 2)
    c = [r for r in C if r["interval"] == iv and r["contrast"] == "WC-WW" and r["metric"] == "js"]
    if c:
        assert abs(c[0]["estimate"] - (g(iv, "WC", "js") - g(iv, "WW", "js"))) < 1e-5
    # update-norm ratio: per-pass norms 0.5 (2->4) over 1.0 (1->2) = 0.5 as a ratio of sums
    ur = [r for r in G if r["interval"] == RB.interval_label(2, 4) and r["metric"] == "upd_ratio_sum"]
    assert ur and all(abs(r["estimate"] - 0.5) < 1e-9 for r in ur)
    # late-early rows exist and irregular interval labelled
    assert any(r["contrast"].startswith("late-early") for r in C)
    assert "2-pass interval" in RB.interval_label(2, 4)
    # trajectory classes only on units with every interval
    assert all(s["traj"] in ("persistent_correct", "persistent_wrong", "mixed") for s in lab)


def test_boot_helpers():
    bs = {f"b{i}": f"s{i % 2}" for i in range(20)}
    B = RB.Boot(bs, b=300)
    v1 = {f"b{i}": float(i) for i in range(20)}
    v2 = {f"b{i}": float(i) + 1 for i in range(20)}
    d = B.diff(v2, v1)
    assert abs(d["estimate"] - 1) < 1e-9 and d["p"] is not None
    r = B.ratio(v2, v1)
    assert abs(r["estimate"] - np.mean(list(v2.values())) / np.mean(list(v1.values()))) < 1e-6
    assert RB.Boot({}, b=10).mean({})["n"] == 0


def test_empty_csv_note():
    d = tempfile.mkdtemp()
    p = os.path.join(d, "x.csv")
    RB.wcsv(p, [], "why")
    assert open(p).read().splitlines() == ["note", "why"]


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
