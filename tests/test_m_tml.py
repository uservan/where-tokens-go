"""CPU tests for the Phase M lane B TML diagnosis helpers (src/m_tml_diag.py)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import m_tml_diag as M  # noqa: E402


def test_server_margin_sorts_and_ignores_padding():
    top = np.array([[-2.0, -0.5, np.nan], [-0.1, -0.1, -3.0]], np.float16)
    m = M.server_margin(top)
    assert abs(m[0] - 1.5) < 1e-3 and m[1] == 0


def test_margin_stats_alignment_and_top1():
    hf_lp = np.array([-0.1, -1.0, -2.0], np.float32)
    hf_top1 = np.array([5, 7, 9])
    hf_gap = np.array([1.0, .01, 3.0], np.float32)
    srv_lp = np.array([-0.1, -1.2, -2.0, -9.0], np.float32)  # longer: truncated to the common length
    ids = np.array([[5, 1], [8, 7], [9, 2], [0, 0]], np.int32)
    tl = np.array([[-.1, -1.1], [-1.19, -1.2], [-.01, -5], [0, 0]], np.float16)  # row 1: id 8 is the server top-1
    st = M.margin_stats(hf_lp, hf_top1, hf_gap, srv_lp, ids, tl)
    assert st["agree"].tolist() == [True, False, True]
    assert np.allclose(st["err"], [0, .2, 0], atol=1e-6)


def test_bins_cover_range():
    assert M._bin(0.0) == 0 and M._bin(0.05) == 2 and M._bin(5.0) == len(M.BINS) - 2
    assert M.bin_label(len(M.BINS) - 2).startswith(">=")


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
    print("tml diag tests passed")
