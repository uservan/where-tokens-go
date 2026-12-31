"""Phase N lane D, N3 unit tests (CPU): canonical pieces reproduce the solver trace, candidate construction and ties,
counterfactual symmetry, item selection matches N4, stats helpers (first stable readout, tracking, false confidence).
  PYTHONPATH=src .venv/bin/python tests/test_n3.py
"""
import collections

import numpy as np

import n3_run as R
import n4_panel as P


def _items():
    return R.items()


def test_items_balanced_and_shared_with_n4():
    it = _items()
    c = collections.Counter((r["family"], r["length"]) for r in it)
    assert len(c) == 16 and set(c.values()) == {R.N_PER_CELL}
    syn = [x for x in P.src_phase_n("syn")]
    assert {x["qid"] for x in syn} == {r["qid"] for r in it}


def test_pieces_reproduce_solver_trace():
    from h_gen import step_line
    for r in _items()[::37]:
        for w in ("A", "B"):
            st = r["worlds"][w]["states"]
            pcs = R.pieces(r, w)
            assert len(pcs) == r["length"]
            for i, (mp, v, tl) in enumerate(pcs, 1):
                assert mp + v + tl == step_line(r, i, st[i], st[i - 1]) + "\n"
                assert v == " " + st[i]


def test_candidates_and_counterfactual():
    for r in _items()[::23]:
        mid = r["counterfactual"]["mid_step"]
        a, b = R.state_cands(r, "A", mid), R.state_cands(r, "B", mid)
        assert a["next"] == b["wrong"] and b["next"] == a["wrong"] and a["next"] != a["wrong"]
        assert " " + r["worlds"]["A"]["answer"] in R.answers(r) and " " + r["worlds"]["B"]["answer"] in R.answers(r)
        if r["family"] == "bool":
            assert a["wrong"] in (" true", " false")


def test_stats_helpers():
    import n3_stats as T
    assert T.first_stable([0, 1, 0, 1, 1]) == 3 and T.first_stable([1, 1]) == 0 and T.first_stable([1, 0]) is None
    assert T.softmax_pref([0.0, -10.0, -10.0])[0] > .99
    # tracking: A text prefers A's value, B text prefers B's value -> +; same preference in both -> 0
    assert T.track(2.0, -2.0) > 0 and T.track(2.0, 2.0) == 0


if __name__ == "__main__":
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
            n += 1
    print(f"{n} tests passed")
