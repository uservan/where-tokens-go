"""Unit tests for paired teacher-forced scoring (audit A5). Run: PYTHONPATH=src python tests/test_tf.py"""
import json
import os
import tempfile
import types
from unittest import mock

import teacher_force as tf
from tf_analysis import ans_pair_ok, load_rows


def rec(kind, sp, seed=42, tp=1, frac=-1, **kw):
    r = dict(kind=kind, model="tml", dataset="gpqa", qid="q1", seed=seed, trace_passes=tp, score_passes=sp, frac=frac)
    r.update(kw)
    return r


def write(rows):
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "tml_score1.jsonl"), "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return d


def test_two_seeds_do_not_collide():
    d = write([rec("trace", 1, seed=42, lp=[-1]), rec("trace", 1, seed=1042, lp=[-2]),
               rec("trace", 5, seed=42, lp=[-3])])
    rows, dup = load_rows(d, "tml")
    assert dup == 0
    assert set(rows[("trace", "gpqa", "q1", 42, 1, -1)]) == {1, 5}
    assert set(rows[("trace", "gpqa", "q1", 1042, 1, -1)]) == {1}   # missing depth stays unpaired


def test_duplicates_keep_first():
    d = write([rec("trace", 1, lp=[-1]), rec("trace", 1, lp=[-9])])
    rows, dup = load_rows(d, "tml")
    assert dup == 1 and rows[("trace", "gpqa", "q1", 42, 1, -1)][1]["lp"] == [-1]


def test_answer_pair_rules():
    good = {1: dict(k=10, ans="B", ans_lp=-0.5, n_null=0), 5: dict(k=10, ans="B", ans_lp=-0.2, n_null=0)}
    assert ans_pair_ok(good, 5)
    assert not ans_pair_ok({1: good[1]}, 5)                                     # missing depth
    assert not ans_pair_ok({1: good[1], 5: dict(good[5], ans_lp=None)}, 5)      # partial answer rejected
    assert not ans_pair_ok({1: good[1], 5: dict(good[5], n_null=1)}, 5)
    assert not ans_pair_ok({1: good[1], 5: dict(good[5], k=11)}, 5)             # different prefix


def fake_sglang(ids, start, shift=0):
    """Mimic SGLang: logprobs from logprob_start_len, first entry None."""
    def post(url, json=None, timeout=None):
        s = json["logprob_start_len"]
        toks = json["input_ids"][s:]
        if shift:
            toks = toks[shift:] + toks[:shift]
        rows = [[None if i == 0 else -0.1 * i, t, None] for i, t in enumerate(toks)]
        top = [None] + [[[-0.1 * i, t, None]] for i, t in enumerate(toks)][1:]
        return types.SimpleNamespace(json=lambda: {"meta_info": {"input_token_logprobs": rows, "input_top_logprobs": top}})
    return post


def test_sglang_alignment_and_offbyone():
    a = types.SimpleNamespace(backend="sglang")
    ids, start = [5, 6, 7, 8, 9], 3
    with mock.patch.object(tf.requests, "post", fake_sglang(ids, start)):
        lps, ents = tf.score(a, "u", None, ids, start)
    assert len(lps) == 2 and None not in lps                 # first target position now has a logprob
    with mock.patch.object(tf.requests, "post", fake_sglang(ids, start, shift=1)):
        try:
            tf.score(a, "u", None, ids, start)
            raise AssertionError("off-by-one shift not detected")
        except RuntimeError as e:
            assert "mismatch" in str(e)


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            print("ok", n)
