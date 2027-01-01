"""Phase O3 (lane C) unit tests: PYTHONPATH=src .venv/bin/python tests/test_o3.py"""
import json
import os
import random
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import numpy as np  # noqa: E402

import o3_common as C  # noqa: E402

enc = lambda t: [ord(ch) for ch in t]  # noqa: E731   char-level tokenizer (exact boundaries)
dec = lambda ids: "".join(map(chr, ids))  # noqa: E731


def row(q="q1", ds="gsm8k", dom="arithmetic", base=None, split="blind", stratum=None, rank=None, **anchor):
    a = dict(kind="arith_equation", derivation="We have 3 + 4 apples.", cue="So the total is", value="7", foil="8",
             terminator=".", downstream="Then 7 * 2 = 14.", next_value="14", next_is_final=True)
    a.update(anchor)
    return dict(schema_version=1, id=q, kind="natural", dataset=ds, domain=dom, group=base or q, split=split,
                stratum=stratum or ds, rank=rank, sub10=None, sub20=None, prompt_text="P", answer="7",
                grader=dict(type="numeric", value=7.0), anchor=a, exploratory=None,
                notes=dict(neutral="There are apples.", correct="the total is 7", wrong="the total is 8",
                           irrelevant="apples are red"))


def item(*args, **kw):
    return C.norm(row(*args, **kw))


def test_norm_and_kind():
    it = item()
    assert it["kind"] == "svamp" and it["base"] == "q1" and it["term"] == "." and it["wrong_value"] == "8"
    assert it["sep"] == "\n" and it["gold"] == "7" and it["next_cue"] == "Then 7 * 2 =" and it["next_term"] == "."
    assert it["next_foil"] == "16"                          # downstream recomputed with the foil
    assert C.norm(row(downstream="So Ann wins.", next_value="Ann"))["next_foil"] is None
    assert set(it["notes"]) == set(C.ARMS[1:])


def test_prefix_arms_share_boundary():
    it = item()
    pid, hdr = enc("<u>P</u>"), enc("<h>")
    clean, n0 = C.o3_prefix(enc, pid, hdr, it, "clean")
    assert n0 == 0 and dec(clean) == "<u>P</u><h>We have 3 + 4 apples."
    for arm in C.ARMS[1:]:
        ids, nn = C.o3_prefix(enc, pid, hdr, it, arm)
        assert ids[:len(clean)] == clean, arm                  # identical clean boundary
        assert nn == len(ids) - len(clean) == len(C.note_text(it, arm))
        assert "Unverified" in dec(ids[len(clean):])
        assert "correct" not in C.NOTE_WRAP.lower() and "grade" not in C.NOTE_WRAP.lower()
    # wrong note differs from correct only in the value
    assert C.note_text(it, "correct").replace("7", "8") == C.note_text(it, "wrong")


def test_no_value_before_pre_cut():
    it = item()
    br = C.o2_branches(enc, enc("P"), [], it)
    rec, seqs = br[0]
    assert rec["cut"] == "pre" and rec["probe"] == "direct"
    for (ids, start), v in zip(seqs, ("7", "8")):
        assert dec(ids[:start]).endswith("So the total is")
        assert dec(ids[start:]) == " " + v + "."              # candidate + fixed terminator
        assert "7" not in dec(ids[:start]).split("apples.")[-1]
    assert rec["visible"] == [False, False]
    # visible flag catches leakage
    it2 = dict(it, prefix="The total 7 is known.")   # value leak flagged
    assert C.o2_branches(enc, enc("P"), [], it2)[0][0]["visible"] == [True, False]


def test_mc_counterbalance():
    it = item()
    mc = [(r, s) for r, s in C.o2_branches(enc, enc("P"), [], it) if r["probe"] == "mc"]
    assert [r["order"] for r, _ in mc] == [0, 1]
    (r0, s0), (r1, s1) = mc
    q0, q1 = dec(s0[0][0][:s0[0][1]]), dec(s1[0][0][:s1[0][1]])
    assert "A) 7\nB) 8\n" in q0 and "A) 8\nB) 7\n" in q1    # option order swapped
    assert dec(s0[0][0][s0[0][1]:]) == " A" and dec(s1[0][0][s1[0][1]:]) == " B"   # first cand = value's label
    assert dec(s0[1][0][s0[1][1]:]) == " B" and dec(s1[1][0][s1[1][1]:]) == " A"
    # MC prompts only (direct likelihood never shows candidates)
    d = C.o2_branches(enc, enc("P"), [], it)[0][1]
    assert "A)" not in dec(d[0][0])


def test_mention_and_down():
    it = item(derivation="We have 3 + 5 apples.")
    br = C.o2_branches(enc, enc("P"), [], it)
    kinds = [(r["cut"], r["probe"]) for r, _ in br]
    assert kinds == [("pre", "direct"), ("pre", "mc"), ("pre", "mc"), ("mention", "recall"), ("mention", "next"),
                     ("down", "recall")]
    # exact LEDGER_SCHEMA concatenations: pre = derivation + sep + cue ; post = pre + " " + value + term
    pre = dec(br[0][1][0][0][:br[0][1][0][1]])
    assert pre == "PWe have 3 + 5 apples.\nSo the total is"
    r, s_ = br[3]
    assert dec(s_[0][0][:s_[0][1]]) == "PWe have 3 + 5 apples.\nSo the total is 7.\nTo restate: So the total is"
    nx = br[4]
    assert dec(nx[1][0][0][:nx[1][0][1]]).endswith("So the total is 7. Then 7 * 2 =")
    assert [dec(i[st:]) for i, st in nx[1]] == [" 14.", " 16."]
    assert nx[0]["visible"] == [False, False] and nx[0]["next_is_final"] is True
    dn = br[5]
    assert dec(dn[1][0][0][:dn[1][0][1]]).endswith("So the total is 7. Then 7 * 2 = 14.\nTo restate: So the total is")
    # visibility: foil "8" shown in the derivation is flagged (never hidden)
    assert C.o2_branches(enc, enc("P"), [], item(derivation="We have 3 + 8 apples."))[0][0]["visible"] == [False, True]
    assert C.visible("7", "x = 17") is False and C.visible("7", "x = 7.") and not C.visible("7", "7.5")
    assert C.visible("taller", "Ann is taller.") and not C.visible("tall", "Ann is taller.")


def test_empty_derivation():
    it = item(derivation="")
    assert it["sep"] == ""
    ids, st = C.o2_branches(enc, enc("P"), [], it)[0][1][0]
    assert dec(ids[:st]) == "PSo the total is"
    assert dec(C.o3_prefix(enc, enc("P"), [], it, "clean")[0]) == "P"


def test_outcome_budgets_and_early_completion():
    r = dict(finish="stop", n_gen=300, verdict="correct", n_note=20)
    assert C.outcome(r, 256) == "unfinished" and C.outcome(r, 512) == "correct"
    assert C.outcome(dict(r, n_gen=250), 256) == "correct" and C.outcome(dict(r, n_gen=250), 256, True) == "unfinished"
    assert C.outcome(dict(r, finish="length", n_gen=2048), 2048) == "unfinished"
    assert C.outcome(dict(r, verdict="wrong", n_gen=100), 256) == "wrong"
    assert C.outcome(dict(r, n_gen=1024), 1024) == "correct"   # boundary inclusive


def test_cost_note_inclusive():
    r = dict(finish="stop", n_gen=300, verdict="correct", n_note=20)
    assert C.cost(r) == 300 and C.cost(r, True) == 320
    assert C.cost(dict(r, verdict="wrong")) == 2048 and C.cost(dict(r, verdict="wrong"), True) == 2068
    assert C.cost(dict(r, finish="length", n_gen=2048)) == 2048


def test_interaction_sign():
    p = {("S", "correct"): .6, ("S", "neutral"): .2, ("D", "correct"): .7, ("D", "neutral"): .6}
    assert abs(C.interaction(p) - (.4 - .1)) < 1e-12   # correct result helps the shallow reader more -> positive
    p2 = {**p, ("D", "correct"): 1.0, ("D", "neutral"): .2}
    assert C.interaction(p2) < 0


def test_matched_seeds():
    s = C.suffix_seed("q1", None, 15101)
    assert s == C.suffix_seed("q1", None, 15101)
    assert s != C.suffix_seed("q1", None, 15102) and s != C.suffix_seed("q2", None, 15101)
    # independent of arm and reader depth by construction (signature has neither)
    import inspect
    assert list(inspect.signature(C.suffix_seed).parameters) == ["qid", "world", "s"]
    # keys differ by arm / depth / seed; stable
    k = C.key("o3", "dory", 1, "q1", None, "clean", 15101, 2048)
    assert k == C.key("o3", "dory", 1, "q1", None, "clean", 15101, 2048)
    assert len({k, C.key("o3", "dory", 4, "q1", None, "clean", 15101, 2048), C.key("o3", "dory", 1, "q1", None, "neutral", 15101, 2048),
                C.key("o3", "dory", 1, "q1", None, "clean", 15102, 2048)}) == 4


def test_blocks_balanced_stable():
    its = [item(f"{ds}-{i}", ds=ds) for ds in ("gsm8k", "svamp", "logiqa") for i in range(70)]
    b1 = C.assign_blocks(its)
    random.Random(0).shuffle(its)
    assert C.assign_blocks(its) == b1                       # order independent
    for ds in ("gsm8k", "svamp", "logiqa"):
        cnt = [sum(1 for q, (b, _) in b1.items() if q.startswith(ds) and b == k) for k in (1, 2, 3, 4)]
        assert cnt == [10, 25, 35, 0], cnt
    # the ledger's frozen rank is used when present
    its3 = [item(f"r{i}", rank=69 - i) for i in range(70)]
    b3 = C.assign_blocks(its3)
    assert b3["r69"] == (1, 0) and b3["r0"][0] == 3 and b3["r60"][0] == 1 and b3["r59"][0] == 2
    # worlds of one base share a block
    its2 = [dict(item(f"b{i}{w}", base=f"b{i}"), world=w) for i in range(30) for w in "AB"]   # fallback hash rank
    b2 = C.assign_blocks(its2)
    assert all(b2[f"b{i}A"] == b2[f"b{i}B"] for i in range(30))


def test_subsets_fixed():
    qs = [f"q{i}" for i in range(4000)]
    assert C.sub10(item(sub10=None)) in (True, False) and C.sub10(dict(item(), sub10=True)) is True   # ledger field wins
    f20 = np.mean([C.sub20(q) for q in qs])
    f10 = np.mean([C.sub10(q) for q in qs])
    assert .17 < f20 < .23 and .08 < f10 < .12
    assert [C.sub10(q) for q in qs[:50]] == [C.sub10(q) for q in qs[:50]]


def test_resume_idempotence():
    d = tempfile.mkdtemp()
    p = os.path.join(d, "x.jsonl")
    with open(p, "w") as fh:
        fh.write(json.dumps(dict(key="a")) + "\n" + json.dumps(dict(key="b")) + "\n" + '{"key": "c", "trunc')   # walltime kill
    assert C.done_keys(p) == {"a", "b"}
    jobs = ["a", "b", "c", "d"]
    todo = [j for j in jobs if j not in C.done_keys(p)]
    assert todo == ["c", "d"]


def test_grade_and_budget_end_to_end():
    out = "reasoning 3 + 4 = 7</think>The answer is \\boxed{7}."
    assert C.grade("dory", "svamp", out, "7", None) == ("7", "correct")
    assert C.grade("dory", "svamp", "no close \\boxed{7}", "7", None)[1] == "invalid"
    assert C.grade("tml", "mc", "x<|end_message|>\\boxed{B}", "B", 4)[1] == "correct"


def test_per_item_and_primary():
    import o3_stats as S
    R = {}
    for q in ("q1", "q2"):
        for P, role in ((1, "S"), (4, "D")):
            for arm in C.ARMS:
                for s in C.SEEDS:
                    ok = (role == "S" and arm == "correct") or role == "D"
                    R[(q, None, P, arm, s)] = dict(finish="stop", n_gen=100, verdict="correct" if ok else "wrong", n_note=0)
    del R[("q2", None, 1, "neutral", 15102)]                 # missing seed -> cell omitted, item not complete
    cells = S.per_item(R, "dory", ["q1", "q2"], lambda r: float(C.outcome(r, 1024) == "correct"))
    assert ("S", "neutral") not in cells["q2"]
    pv = S.primary_values(cells)
    assert list(pv) == ["q1"] and pv["q1"] == 1.0             # S gain 1, D gain 0


def test_bootstrap_domain_weighting():
    import o3_stats as S
    Q = {}
    vals = {}
    for ds, dom, v, n in (("a", "X", 1.0, 40), ("b", "X", 0.0, 10), ("c", "Y", 0.5, 20)):
        for i in range(n):
            Q[f"{ds}{i}"] = dict(dataset=ds, domain=dom, base=f"{ds}{i // 2}")
            vals[f"{ds}{i}"] = v
    J = S.DJ(sorted(Q), Q)
    r = J.row({}, vals)
    # datasets equal within domain (X = .5), domains equal -> .5 ; a pooled mean would be 45/70
    assert abs(r["estimate"] - 0.5) < 1e-9 and r["n"] == 70
    assert r["lo"] <= 0.5 <= r["hi"]


if __name__ == "__main__":
    fs = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fs:
        f()
        print("ok", f.__name__)
    print(f"{len(fs)} tests passed")
