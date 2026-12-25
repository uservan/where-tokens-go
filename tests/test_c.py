"""Unit tests for Phase C helpers. Run: PYTHONPATH=src python tests/test_c.py"""
import math

from c_run import candidates_tail, sha
from c_stats import lse


def fake_enc(s):
    # toy tokenizer that merges '{' with a following letter, like Dory's '{A'
    out, i = [], 0
    while i < len(s):
        if s[i] == "{" and i + 1 < len(s) and s[i + 1].isalpha():
            out.append(s[i:i + 2]); i += 2
        else:
            out.append(s[i]); i += 1
    return out


def test_candidates_tail_handles_merge():
    common, tails = candidates_tail(fake_enc, "x{", list("ABCD"))
    assert common == ["x"] and tails == [["{A"], ["{B"], ["{C"], ["{D"]]


def test_candidates_tail_no_merge():
    common, tails = candidates_tail(fake_enc, "x{ ", list("AB"))
    assert common == ["x", "{", " "] and tails == [["A"], ["B"]]


def test_margin_math():
    lp = {"A": math.log(0.5), "B": math.log(0.3), "C": math.log(0.1), "D": math.log(0.1)}
    margin = lp["A"] - lse([lp[c] for c in "BCD"])
    assert abs(margin - math.log(0.5 / 0.5)) < 1e-9
    p4 = math.exp(lp["A"] - lse(list(lp.values())))
    assert abs(p4 - 0.5) < 1e-9


def test_keys_unique_by_condition():
    ks = {sha(["site", d, kind, c]) for d in (1, 5) for kind in ("stop", "ans", "greedy") for c in "AB"}
    assert len(ks) == 2 * 3 * 2


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)


def test_candidates_tail_single_candidate():
    enc = lambda s: [ord(c) for c in s]
    common, tails = candidates_tail(enc, "x{", ["12"])
    assert common == enc("x{") and tails == [enc("12")]
