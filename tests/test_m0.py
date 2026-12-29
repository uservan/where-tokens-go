"""Phase M0 measurement tests (CPU): tie-aware ranks, Spearman edge cases, fractional top overlap, JS symmetry,
law-of-cosines recovery and the index-shift convention (state h_j predicts y_(j+1)).
  .venv/bin/python tests/test_m0.py
"""
import itertools
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from m0_lib import (cos_from_norms, frac_top, js_np, rankdata_avg, spearman_legacy, spearman_tie,  # noqa: E402
                    token_kind, top_overlap)


def brute_avg_rank(x):
    return np.array([1 + sum(v < xi for v in x) + (sum(v == xi for v in x) - 1) / 2 for xi in x], float)


def test_rankdata_matches_bruteforce():
    rng = np.random.default_rng(0)
    for _ in range(200):
        x = rng.integers(0, 5, size=rng.integers(1, 30)).astype(float)
        assert np.allclose(rankdata_avg(x), brute_avg_rank(list(x)))


def test_all_equal_is_missing():
    assert spearman_tie(np.ones(50), np.arange(50)) is None
    assert spearman_tie(np.arange(50), np.zeros(50)) is None


def test_short_is_missing():
    assert spearman_tie(np.arange(19), np.arange(19)) is None
    assert spearman_tie(np.arange(20), np.arange(20)) == 1.0


def test_known_monotonic():
    x = np.arange(40, dtype=float)
    assert abs(spearman_tie(x, x ** 3) - 1) < 1e-12
    assert abs(spearman_tie(x, -np.exp(x / 10)) + 1) < 1e-12


def test_tied_zeros_order_invariant():
    """many tied zeros: the tie-aware value does not depend on array order; the legacy argsort value does."""
    rng = np.random.default_rng(1)
    js = np.r_[np.zeros(60), rng.random(40)]
    mot = rng.random(100)
    base = spearman_tie(js, mot)
    leg = set()
    for s in range(20):
        p = np.random.default_rng(s).permutation(100)
        assert abs(spearman_tie(js[p], mot[p]) - base) < 1e-12
        leg.add(round(spearman_legacy(js[p], mot[p]), 9))
    assert len(leg) > 1  # legacy breaks ties by position, so it moves under permutation


def test_permutation_invariance():
    rng = np.random.default_rng(2)
    a, b = rng.random(64), rng.random(64)
    p = rng.permutation(64)
    assert abs(spearman_tie(a, b) - spearman_tie(a[p], b[p])) < 1e-12


def test_frac_top_ties():
    x = np.array([3, 2, 2, 2, 1, 0, 0, 0, 0, 0], float)
    w = frac_top(x, 0.2)  # k = 2: the 3 gets 1, the three tied 2s share 1
    assert abs(w.sum() - 2) < 1e-12 and w[0] == 1 and np.allclose(w[1:4], 1 / 3) and w[4:].sum() == 0
    assert abs(top_overlap(x, x, 0.2) - (1 + 3 / 9) / 2) < 1e-12
    # order invariance
    p = np.random.default_rng(3).permutation(10)
    assert abs(top_overlap(x[p], x[p], 0.2) - top_overlap(x, x, 0.2)) < 1e-12


def test_overlap_chance():
    rng = np.random.default_rng(4)
    v = np.mean([top_overlap(rng.random(1000), rng.random(1000), 0.1) for _ in range(200)])
    assert abs(v - 0.1) < 0.01


def test_js_symmetry_and_bounds():
    rng = np.random.default_rng(5)
    for _ in range(20):
        a, b = rng.normal(size=50), rng.normal(size=50)
        la, lb = a - np.log(np.exp(a).sum()), b - np.log(np.exp(b).sum())
        j1, j2 = js_np(la, lb), js_np(lb, la)
        assert abs(j1 - j2) < 1e-12 and 0 <= j1 <= np.log(2) + 1e-12
    assert js_np(la, la) == 0.0


def test_cos_recovery():
    rng = np.random.default_rng(6)
    a, b = rng.normal(size=(100, 64)), rng.normal(size=(100, 64))
    b = a + 0.1 * b
    true = 1 - (a * b).sum(1) / np.linalg.norm(a, axis=1) / np.linalg.norm(b, axis=1)
    rec = cos_from_norms(np.linalg.norm(a, axis=1), np.linalg.norm(b, axis=1), np.linalg.norm(b - a, axis=1))
    assert np.abs(rec - true).max() < 1e-10


def test_index_shift_convention():
    """row i of a J1 trace = state at j = n0 + i - 1 predicting ids[n0 + i]; M0 tags next = gen[i], current = gen[i-1]."""
    prompt, gen = [11, 12, 13], [21, 22, 23, 24]
    ids = prompt + gen
    n0 = len(prompt)
    pos = list(range(n0 - 1, len(ids) - 1))  # jkl_hf.score_trace
    for i, j in enumerate(pos):
        assert ids[j + 1] == gen[i]
        assert ids[j] == (gen[i - 1] if i > 0 else prompt[-1])


def test_token_kind():
    assert token_kind("The", "\n") == "step_onset"
    assert token_kind(" 42", " is") == "number"
    assert token_kind(" =", " x") == "operator"
    assert token_kind(" however", ".") == "logical_switch"
    assert token_kind(" Wait", ".") == "recheck"
    assert token_kind(" cat", " the") == "interior"


if __name__ == "__main__":
    n = 0
    for name, f in sorted(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            print("ok", name)
            n += 1
    print(f"{n} tests passed")
