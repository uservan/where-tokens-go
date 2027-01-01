"""Phase P lane PC, P5 CPU tests: outcome scoring, recalculation marker, common random numbers, stats contrasts.
  PYTHONPATH=src .venv/bin/python tests/test_p5.py
"""
import os
import sys
import types

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))


class Tok:
    def decode(self, ids, skip_special_tokens=False):
        return "".join(chr(i) for i in ids)


def test_outcome():
    import p5_run as P
    K = types.SimpleNamespace(m="dory", tok=Tok())
    it = dict(kind="mc", gold="B", n_options=4)
    txt = "Wait, let me recheck. </think> The answer is \\boxed{B}."
    o = P.outcome(K, it, [ord(c) for c in txt], True)
    assert o["recalc"] and o["label"] == "correct" and o["correct_512"] and o["correct_2048"] and o["cost_2048"] == len(txt)
    o2 = P.outcome(K, it, [ord("a")] * 2048, False)
    assert o2["capped_2048"] and not o2["correct_2048"] and o2["cost_2048"] == 2048 and not o2["wrong_exit_2048"]
    long = "x" * 600 + " </think> \\boxed{B}"
    o3 = P.outcome(K, it, [ord(c) for c in long], True)
    assert not o3["correct_512"] and o3["correct_1024"]
    o4 = P.outcome(K, it, [ord(c) for c in " </think> \\boxed{C}"], True)
    assert o4["wrong_exit_2048"] and not o4["correct_2048"]
    o5 = P.outcome(K, it, [ord(c) for c in "y" * 3000 + "</think>\\boxed{B}"], True, cap=4096)
    assert o5["correct_4096"] and not o5["correct_2048"] and o5["capped_2048"]


def test_seed_crn():
    import p5_run as P
    assert P.gseed("q1", 16101) == P.gseed("q1", 16101) != P.gseed("q1", 16102)


def test_stats_contrasts():
    import p5_stats as S
    recs = []
    for b in range(10):
        for arm, c in (("native", 1.0), ("dep", 0.0), ("ctl", 1.0), ("global_k1", 0.0)):
            for s in (16101, 16102):
                recs.append(dict(model="dory", base=f"b{b}", kind="synthetic", stratum="bool_4", arm=arm, seed=s,
                                 correct_2048=c, cost_2048=100 if c else 2048, js0=0.0))
    I, meta = S.per_item(recs)
    assert I[("dory", "b0")]["dep"]["correct_2048"] == 0.0 and I[("dory", "b0")]["ctl"]["cost_2048"] == 100


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
