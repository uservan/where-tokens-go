"""CPU tests for the Phase D expansion analysis code.  PYTHONPATH=src .venv/bin/python tests/test_dv2.py"""
import json
import math
import os
import tempfile

import d2_reanalysis as R
from d2v2_run import sites_for, v2key

count = lambda s: len(s.split())


def test_zero_denominator():
    assert math.isnan(R.ratio([0, 0], [0, 0]))
    assert math.isnan(R.ratio([], []))
    assert abs(R.ratio([10, 10], [5, 5]) - 0.5) < 1e-9


def test_censored_and_missing_delimiter():
    o = R.outcome("tml", "math500", "2", "a b c d", 4, "length", count)
    assert o["rem"] == 4 and not o["ended"] and o["capped"] and o["cat"] == "cap"
    o = R.outcome("dory", "math500", "2", "x y", 2, "stop", count)  # stopped without </think>: no answer, not cap
    assert o["cat"] == "no_answer" and not o["natural"]
    o = R.outcome("dory", "math500", "2", "x y </think> so \\boxed{2}", 9, "stop", count)
    assert o["rem"] == 2 and o["natural"] and o["correct"]


def test_dataset_grading():
    tml = lambda ans: "r r<|end_message|><|message_model|><|content_text|>" + ans + "<|end_message|>"
    assert R.outcome("tml", "gpqa", "C", tml("\\boxed{C}"), 5, "stop", count)["correct"]
    assert R.outcome("tml", "gpqa", "C", tml("\\boxed{B}"), 5, "stop", count)["cat"] == "wrong"
    assert R.outcome("tml", "mmlupro", "J", tml("\\boxed{J}"), 5, "stop", count)["correct"]
    assert R.outcome("tml", "math500", "\\frac{1}{2}", tml("\\boxed{\\frac12}"), 5, "stop", count)["cat"] in ("correct", "wrong")
    assert R.outcome("tml", "gpqa", "C", tml("\\boxed{}"), 5, "stop", count)["cat"] in ("parse_error", "wrong")
    assert R.outcome("tml", "math500", "4", tml("no box"), 5, "stop", count)["cat"] == "no_answer"


def _row(m, P, q, rep, seed, out, finish="stop", key=None, site="frac_25"):
    return dict(model=m, dataset="math500", qid=q, src_passes=1, cont_passes=P, site=site, k=10, replicate=rep,
                prefix_hash="h" + q + site, gold="2", out=out, n_cont=len(out.split()), finish=finish, budget=100,
                src_trunc=False, sampling_seed=seed, n_src_reason=40, key=key or f"{m}{P}{q}{rep}{site}")


def test_unmatched_seed_and_dedup():
    d = tempfile.mkdtemp()
    good = "a </think> \\boxed{2}"
    rows4 = [_row("dory", 4, "q1", 0, 7, good), _row("dory", 4, "q1", 0, 7, good),  # duplicate row (same key)
             _row("dory", 4, "q2", 0, 9, good)]
    rows1 = [_row("dory", 1, "q1", 0, 7, good), _row("dory", 1, "q2", 0, 8, good),  # q2 seeds differ
             _row("dory", 1, "q3", 0, 5, good)]  # q3 has no deep partner
    for name, rows in (("dory_cont4.jsonl", rows4), ("dory_cont1.jsonl", rows1)):
        with open(os.path.join(d, name), "w") as fh:
            fh.writelines(json.dumps(r) + "\n" for r in rows)
    pairs, excl = R.load([d], lambda m: count)
    P = R.paired(pairs, excl)
    assert [r["qid"] for r in P] == ["q1"]
    assert excl["duplicate_row"] == 1 and excl["unmatched_seed"] == 1 and excl["unmatched_depth"] == 1


def test_common_question_set():
    P = []
    for q, sites in (("a", ["frac_25", "frac_75"]), ("b", ["frac_25"])):
        for st in sites:
            o = dict(rem=10, correct=True)
            P.append(dict(qid=q, site=st, s=o, d=dict(rem=5, correct=True)))
    tab, qs = R.site_table(P, ["frac_25", "frac_75"])
    assert qs == ["a"]


def test_site_dedup_in_d2v2():
    # tiny traces make several fractional sites collide on the same k; each (source, k) prefix appears once
    sites, nrep = sites_for(dict(d2_prio=0, d2_w1=True), 2, 2, 5)
    assert len({(s, k) for s, _, k in sites}) == len(sites) and nrep == 3
    big, _ = sites_for(dict(d2_prio=99, d2_w1=True), 4000, 5000, 5)
    assert [st for _, st, _ in big] == ["frac_0", "frac_25", "frac_75", "frac_25", "frac_75"]
    assert v2key("tml", "r", "gpqa", "q", "h", 1, 5, 3, 100, "sglang") != v2key("tml", "r", "gpqa", "q", "h", 1, 1, 3, 100, "sglang")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
