import sys

sys.path.insert(0, "src")

from f1_decomp import category  # noqa: E402
from f2_sites import opportunities  # noqa: E402
from f3_run import W, onset, window_fracs  # noqa: E402


def test_opportunity_strictly_before_t():
    R = [1, 2, 3, 4, 5, 6, 7, 9, 1, 2, 3, 4, 5, 6, 7, 8]
    opp, rep = opportunities(R)
    # at t = 15 the suffix R[8:15] = 1..7 occurred at 0..6 followed by 9 (position 7 < 15)
    assert opp[15][8] == [9]
    assert rep[15] == 0  # observed 8 differs from the earlier follower 9
    assert 7 not in opp or 8 not in opp[7]  # no earlier occurrence at t = 7


def test_opportunity_candidates_unique():
    R = [5] * 20
    opp, rep = opportunities(R)
    assert opp[19][8] == [5] and rep[19] == 1


def test_onset_two_windows():
    R = list(range(2 * W)) + [1, 2, 3, 4, 5, 6, 7, 8] * (W // 4)  # two fully repeated windows after two fresh ones
    f = window_fracs(R)
    assert f[0] == 0 and f[1] == 0 and f[2] > .8 and f[3] > .9
    assert onset(R) == 4 * W
    assert onset(list(range(10 * W))) is None


def test_category():
    base = dict(capped=False, rep8=0.0, cat="correct")
    assert category(base, .25) == "normal_correct"
    assert category(dict(base, cat="no_answer"), .25) == "malformed"
    assert category(dict(base, capped=True, rep8=.3), .25) == "cap_repetitive"
    assert category(dict(base, capped=True, rep8=.3), .5) == "cap_nonrep"
