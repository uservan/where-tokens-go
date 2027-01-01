"""CPU tests for Phase Q2 (lane QA): interval construction from Q1 rows (same interval for JS and gain, telescoping),
final-head algebra (g_token = dvec . (z_b - z_a)), tie-aware / matched Spearman, paired cluster bootstrap, dev
quartile classes, resume keys. Run: PYTHONPATH=src .venv/bin/python tests/test_q2.py"""
import math
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import q_common as C  # noqa: E402
import q2_stats as S  # noqa: E402
import q2_run as QR  # noqa: E402


def fake_q1(tmp, m="dory", n=24, seed=0):
    rng = np.random.default_rng(seed)
    C.OUT = tmp
    import json
    M = {}
    for P in C.DEPTHS[m]:
        with open(C.out_path("q1", "q1", m, P), "w") as fh:
            for i in range(n):
                mv = float(rng.normal())
                M[(i, P)] = mv
                top = [[j, math.log(p)] for j, p in zip(range(4), rng.dirichlet(np.ones(4)))]
                pre = dict(value=dict(lp=[mv, 0.0], ntok=2), foil=dict(lp=[0.0, 0.0], ntok=2), n_prefix=100 + i,
                           query=dict(top=top, tail=0.0, H_topk=1.0, H_exact=None), prefix_hash="h",
                           div=dict(v_lp=mv, f_lp=0.0))
                fh.write(json.dumps(dict(key=f"k{i}{P}", split="dev", qid=f"q{i}", world="A", base=f"b{i}", stratum="s",
                                         synthetic=True, value="12", pre=pre)) + "\n")
    return M


def test_native_intervals():
    with tempfile.TemporaryDirectory() as d:
        M = fake_q1(d)
        N = S.native_sites("dory", "dev")
        assert {(a, b) for (_, a, b) in N} == {(1, 2), (2, 4)}          # no interpolated Dory depth 3
        for (u, a, b), s in N.items():
            i = int(u[1:])
            assert abs(s["g"] - (M[(i, b)] - M[(i, a)])) < 1e-12
            assert abs(s["g_div"] - s["g"]) < 1e-12 and abs(s["g_rest"]) < 1e-12
            assert 0 <= s["js"] <= math.log(2)
        # telescoping over the interval chain
        for i in range(24):
            tot = sum(N[(f"q{i}", a, b)]["g"] for a, b in ((1, 2), (2, 4)))
            assert abs(tot - (M[(i, 4)] - M[(i, 1)])) < 1e-12


def test_head_algebra():
    with tempfile.TemporaryDirectory() as d:
        C.OUT = d
        S.OUT = d
        import json
        rng = np.random.default_rng(1)
        os.makedirs(f"{d}/q2/vec/dory")
        dv = rng.normal(size=16)
        rows = []
        for i in range(5):
            k = f"key{i}"
            V, pdp = {"dvec": dv}, {}
            for P in (1, 2, 4):
                zq, zd = rng.normal(size=16), rng.normal(size=16)
                V[f"zq_{P}"], V[f"zd_{P}"] = zq, zd
                pdp[str(P)] = dict(logit_gap=float(dv @ zd), lp_gap=float(dv @ zd), H_exact=1.0)
            np.savez(f"{d}/q2/vec/dory/{k}.npz", **V)
            rows.append(dict(key=k, qid=f"q{i}", world="A", split="dev", depths=[1, 2, 4], per_depth=pdp))
        with open(f"{d}/q2/state_dory.jsonl", "w") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")
        St = S.state_sites("dory")
        assert len(St) == 10
        for s in St.values():
            assert s["head_err"] < 1e-9 and -1 <= s["align"] <= 1 and 0 <= s["cosdist"] <= 2 and s["rel_l2"] >= 0
            assert abs(s["g_token_proj"] - s["g_token_gap"]) < 1e-9


def test_spearman_and_boot():
    rng = np.random.default_rng(2)
    Ssites = [dict(js=float(i), g=float(i) + .0, abs_g=1.0, base=f"b{i // 2}", stratum="s" + str(i % 2), ctype="number",
                   n_prefix=i, H_a=float(i % 5), m_a=float(i % 3)) for i in range(60)]
    pt, lo, hi, p = S.boot_spearman(Ssites, "js", "g", b=500)
    assert abs(pt - 1) < 1e-12 and abs(lo - 1) < 1e-9
    assert S.boot_spearman(Ssites, "js", "abs_g", b=50)[0] is None       # constant -> undefined, never 0
    r, n, c = S.matched_spearman(Ssites, "js", "g")
    assert r is None or -1 <= r <= 1
    x = rng.normal(size=200)
    Ssites = [dict(js=float(v), g=float(-v + rng.normal(0, .1)), base=f"b{i}", stratum="s", ctype="w", n_prefix=i, H_a=0.0, m_a=0.0)
              for i, v in enumerate(x)]
    pt, lo, hi, p = S.boot_spearman(Ssites, "js", "g", b=500)
    assert pt < -.9 and hi < 0 and p < .01


def test_classes():
    q = S.quartiles(list(range(100)))
    assert S.cls(0, q) == "low" and S.cls(99, q) == "high" and S.cls(50, q) == "middle"
    assert S.cls(None, q) == "unclassified" and S.quartiles([1, 2]) is None
    assert S.ctype("true") == "bool" and S.ctype("12.5") == "number" and S.ctype("apple") == "word"


def test_gate_and_keys():
    ok, src = QR.q2_gate("tml", 1)
    assert ok is False
    assert QR.n1_hf_ok("dory", 2) in (True, False)
    assert C.key("q2", "dory", "1/2/4", "q", "A") != C.key("q2", "dory", "1/4", "q", "A")   # depth set is in the key


if __name__ == "__main__":
    fs = [v for k, v in list(globals().items()) if k.startswith("test_")]
    for f in fs:
        f()
        print("ok", f.__name__)
    print(f"[test_q2] {len(fs)} tests passed")
