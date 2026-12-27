"""Phase I offline tests (CPU): clustering, option remapping, prefix equality, no future-token leakage, cut-0
invariance, natural early stops, malformed outputs, idempotent resume, I2 partition rules.
  PYTHONPATH=src .venv/bin/python tests/test_phase_i.py
"""
import json
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, "src")

from i_boot import Joint, holm  # noqa: E402
from i_common import LET, key, load_jsonl  # noqa: E402


def test_joint_clusters_and_duplicates():
    units = ["q1", "q2", "q3", "q4", "q5", "q6"]
    ds = {"q1": "a", "q2": "a", "q3": "a", "q4": "b", "q5": "b", "q6": "b"}
    cl = {"q1": "p1", "q2": "p1", "q3": "p2", "q4": "q4", "q5": "q5", "q6": "q6"}  # q1, q2 share a passage
    J = Joint(units, ds.get, cl.get, b=2000)
    assert np.all(J.W[:, 0] == J.W[:, 1]), "units sharing a passage must be resampled together"
    # per-dataset cluster counts sum to the number of clusters in each draw
    assert np.all(J.W[:, 2] + J.W[:, 0] == 2), "dataset a has 2 clusters"
    assert np.all(J.W[:, 3:].sum(1) == 3)
    # duplicate rows collapse: values are keyed by unit, so a duplicated row cannot double its weight
    v = {"q1": 1.0, "q2": 1.0, "q3": 0.0, "q4": 1.0, "q5": 0.0, "q6": 0.0}
    pt, bs, n, nds = J.stat(v)
    assert n == 6 and abs(pt - ((2 / 3 + 1 / 3) / 2)) < 1e-9, pt
    # equal weight per dataset
    pt2, _, _, _ = J.stat({"q1": 1.0, "q4": 0.0})
    assert abs(pt2 - .5) < 1e-9
    # joint resampling: two statistics from the same Joint use identical draws
    _, b1, _, _ = J.stat({u: 1.0 for u in units})
    assert np.allclose(b1, 1.0)
    assert holm([.01, .04, .03, .2]) == [.04, .09, .09, .2]


def test_i0_remap_and_averaging():
    import i0_cluster as I0
    q = {"perm": [2, 0, 3, 1]}  # balanced position j shows original option perm[j]
    assert I0.to_original("A", q) == "C" and I0.to_original("B", q) == "A" and I0.to_original("D", q) == "B"
    # seeds first, then orders: {original: [1, 1, 0], balanced: [0]} -> mean(2/3, 0) = 1/3
    assert abs(I0.avg_seeds_orders({"original": [1, 1, 0], "balanced": [0]}) - 1 / 3) < 1e-12
    assert I0.avg_seeds_orders({"original": []}) is None


def test_i8_manifest_remapping():
    p = "outputs/phase_i/manifest/i8_questions.jsonl"
    if not os.path.exists(p):
        return
    rows = [json.loads(l) for l in open(p)]
    byq = {}
    for r in rows:
        byq.setdefault(r["qid"], {})[r["order"]] = r
    for qid, v in byq.items():
        c = v["canonical"]
        assert c["perm"] == list(range(c["n_options"]))
        if "balanced" in v:
            b = v["balanced"]
            assert sorted(b["perm"]) == list(range(b["n_options"]))
            # the gold option text is identical under both orders
            opt = lambda r, L: r["prompt_text"].split(f"({L}) ", 1)[1].split("\n")[0]
            assert opt(c, c["gold"]) == opt(b, b["gold"]), qid
            assert b["perm"][LET.index(b["gold"])] == LET.index(c["gold"])
    # passage groups never straddle the dev / eval split
    g = {}
    for r in rows:
        g.setdefault(r["group"], set()).add(r["split"])
    assert all(len(s) == 1 for s in g.values())


def test_prefix_equality_leakage_cut0_and_early_stop():
    from i_read import prefix_ids
    prompt = [1, 2, 3]
    hdr = [90, 91]
    reason = list(range(100, 140))  # 40 reasoning tokens
    final = [99, 7, 8]  # end marker + final text
    w1 = dict(prompt_ids=prompt, ids=hdr + reason + final, n_header=2, n_reason=40)
    w2 = dict(prompt_ids=prompt, ids=hdr + [200 + i for i in range(10)] + final, n_header=2, n_reason=10)
    # cut 0 identical across writers (writer effect zero by construction)
    assert prefix_ids(w1, 0) == prefix_ids(w2, 0) == prompt + hdr
    # exact prefix, no token beyond the cut, never any final-text token
    for c in (1, 32, 39):
        p = prefix_ids(w1, c)
        assert p == prompt + hdr + reason[:c] and len(p) == len(prompt) + 2 + c
        assert not set(p) & set(final)
    assert prefix_ids(w1, "end") == prompt + hdr + reason
    assert 99 not in prefix_ids(w1, "end")
    # natural early stop: a cut at or beyond the reasoning length is not live (never padded)
    assert prefix_ids(w2, 10) is None and prefix_ids(w2, 32) is None and prefix_ids(w1, 40) is None
    # the prefix at a longer cut extends the shorter one (prefix equality across cuts)
    assert prefix_ids(w1, 32)[:len(prefix_ids(w1, 16))] == prefix_ids(w1, 16)


def test_malformed_outputs():
    from g_grade import extract, grade, mc_pick
    assert extract("dory", "reasoning without closing \\boxed{A}") is None  # unclosed -> no answer (incorrect)
    assert extract("dory", "x</think>\\boxed{B}") == "B"
    assert mc_pick("AB", 4) is None and mc_pick("E", 4) is None and mc_pick("(C)", 4) == "C"
    assert grade("mc", None, "A") is False
    assert extract("ouro", "think</think>The answer is \\boxed{D}.") == "D"


def test_idempotent_resume():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.jsonl")
        with open(p, "w") as fh:
            fh.write(json.dumps({"key": "a"}) + "\n" + json.dumps({"key": "b"}) + "\n" + '{"key": "c", "trunc')
        assert [r["key"] for r in load_jsonl(p)] == ["a", "b"]  # a line cut by a kill is ignored and recomputed
    k1 = key(lane="i3", model="tml", qid="q", reader=1, cut=0, arm="cue")
    k2 = key(lane="i3", model="tml", qid="q", reader=1, cut=0, arm="cue")
    assert k1 == k2 and k1 != key(lane="i3", model="tml", qid="q", reader=5, cut=0, arm="cue")
    # cut-0 key does not depend on the writer
    assert key(lane="i3", model="tml", qid="q", reader=1, cut=0, arm="cue", writer=None) == k1


def test_i2_rules():
    from i2_residual import classify, grams
    pg = grams("A register holds the number 1. The following 4 updates are applied in order")
    assert classify("Need final with \\boxed{A}.", pg) == "formatting"
    assert classify("Wait, maybe box 3 has the key?", pg) == "uncertainty"
    assert classify("Check: 37*72 = 2664, yes.", pg) == "self_check"
    assert classify("A register holds the number 1. The following 4 updates are applied", pg) == "premise"
    assert classify("97*27=2619 rem 45", pg) == "derivation"
    assert classify("Let's simulate carefully.", pg) == "plan"
    assert classify("Interesting.", pg) == "unresolved"


if __name__ == "__main__":
    n = 0
    for name, f in sorted(globals().items()):
        if name.startswith("test_") and callable(f):
            f()
            n += 1
            print("ok", name)
    print(f"{n} tests passed")
