"""Phase G fixtures (run: PYTHONPATH=src python tests/test_phase_g.py)."""
import json
import sys

sys.path.insert(0, "src")
from g_grade import extract, grade, mc_pick, to_frac  # noqa: E402
from fractions import Fraction  # noqa: E402


def test_mc():
    for p, g in [("C", "C"), ("(C)", "C"), ("\\text{C}", "C"), ("C) the sun", "C"), ("\\textbf{(J)}", "J")]:
        assert grade("mc", p, g), p
    for p in ["C, D", "CD", "the answer is C", "", "K", "3"]:
        assert mc_pick(p) is None, p
    assert mc_pick("E", n=4) is None


def test_svamp():
    assert grade("svamp", "145", "145") and grade("svamp", "145.0", "145")
    assert grade("svamp", "\\frac{1}{3}", "0.3333333333") is False  # exact rationals: no float tolerance
    assert to_frac("\\frac{3}{4}") == Fraction(3, 4) and to_frac("-\\frac{3}{4}") == Fraction(-3, 4)
    assert grade("svamp", "1,200", "1200") and grade("svamp", "\\$12", "12") and grade("svamp", "12 apples", "12")
    assert not grade("svamp", "144", "145") and not grade("svamp", None, "1")


def test_minerva():
    assert grade("minerva", "\\frac{1}{2}", "0.5") and not grade("minerva", "2", "3")


def test_extract():
    assert extract("dory", "think \\boxed{1}</think> so \\boxed{2}") == "2"
    assert extract("dory", "no close \\boxed{3}") is None
    assert extract("dory", "no close \\boxed{3}", sensitivity=True) == "3"
    assert extract("tml", "a<|end_message|><|message_model|><|content_text|>\\boxed{B}") == "B"


def test_g2_solver_and_options():
    from g2_tasks import solve
    rows = [json.loads(l) for l in open("outputs/phase_g/g2/instances.jsonl")][::37]
    for r in rows:
        for w, W in r["worlds"].items():
            assert solve(r["family"], W["prompt_text"]) == W["answer"]
            opts = [l[4:] for l in W["prompt_text"].split("\n") if l[:1] == "(" and l[2:4] == ") "]
            assert len(opts) == 4 and opts["ABCD".index(W["gold"])] == W["answer"]
        a, b = r["worlds"]["A"], r["worlds"]["B"]
        assert a["gold"] != b["gold"] and r["cf_label"]["A"] == b["gold"]
        assert a["hints"]["counterfactual"] == b["hints"]["correct"]
        assert a["prompt_text"].rsplit("\n\n", 1)[1] == b["prompt_text"].rsplit("\n\n", 1)[1]  # same options


def test_g1_manifest():
    rows = [json.loads(l) for l in open("outputs/phase_g/manifest/g1_questions.jsonl")]
    assert len({r["qid"] for r in rows}) == len(rows)
    assert len({r["prompt_hash"] for r in rows}) == len(rows)
    groups = {}
    for r in rows:
        groups.setdefault(r["group"], set()).add(r["split"])
    assert all(len(v) == 1 for v in groups.values())  # related variants share a split



def test_g4_boundaries():
    import os
    from g4_run import variants
    fn = "outputs/phase_g/g3/pairs_g0.jsonl"
    if not os.path.exists(fn):
        return
    for r in map(json.loads, open(fn)):
        if not r["g4"]:
            continue
        v = variants(r)
        g = r["g4"]
        assert v["D_restored"].startswith(v["D_intact"]) and v["D_neutral"].startswith(v["D_intact"])
        assert v["D_corrupt"].startswith(v["D_intact"]) and v["S_intact"].startswith(v["S_deleted"])
        assert v["D_restored"][len(v["D_intact"]):].strip() == g["step_text"].strip()
        assert g["value"] in g["step_text"] and g["corrupted_text"] != g["step_text"]
        assert len(v["D_restored"]) - len(v["D_corrupt"]) in (-1, 0, 1)


def test_bootstrap_clustering():
    import numpy as np
    from g2_stats import strat_boot
    v = [1.0] * 50 + [0.0] * 50
    pt, lo, hi, p = strat_boot(v, [("a",)] * 50 + [("b",)] * 50, b=500)
    assert abs(pt - 0.5) < 1e-9 and lo == hi == 0.5  # within-stratum constant -> no resampling variance
    pt, lo, hi, p = strat_boot(list(np.random.default_rng(0).normal(0, 1, 200)), [("a",)] * 200, b=500)
    assert lo < pt < hi


def test_decompose_sums_to_gap():
    from g_baseline import decompose
    rows = []
    import random
    rng = random.Random(0)
    for q in range(30):
        for s in range(3):
            for P in (1, 5):
                rows.append(dict(model="tml", dataset="x", qid=f"q{q}", seed=s, P=P, correct=rng.random() < .6,
                                 natural=rng.random() < .9, capped=rng.random() < .1, n_gen=rng.randint(100, 9000),
                                 n_reason=rng.randint(50, 8000), n_final=rng.randint(0, 99)))
    from g_baseline import pair_rows
    summ, strat = decompose(pair_rows(rows, 1, 5), dict(model="tml", dataset="x"))
    for meas in ("n_gen", "n_reason", "n_final"):
        s = [r for r in strat if r["measure"] == meas]
        assert abs(sum(r["contribution"] for r in s) - s[0]["gap"]) < 1.0  # rounded terms


def test_g2_cap_and_resume_keys():
    from c_run import sha
    assert sha(["tml", 5, "q", 1701, 32768]) == sha(["tml", 5, "q", 1701, 32768])
    from g5_run import WINDOWS, CAP, PREFIX
    assert all(PREFIX + W < CAP for W in WINDOWS)


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
