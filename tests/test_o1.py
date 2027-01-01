"""O1 ledger tests (anchors, leakage, label boundaries, duplicate variants, splits).
Run: PYTHONPATH=src .venv/bin/python tests/test_o1.py
Ledger-level checks run when outputs/phase_o/manifest/o1_ledger.jsonl exists (or $O1_LEDGER points to a ledger).
"""
import collections
import os
import random
import sys
from fractions import Fraction

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import o1_arith as A  # noqa: E402
import o1_audit as AU  # noqa: E402
import o1_build as B  # noqa: E402
import o1_common as C  # noqa: E402
import o1_logic as LG  # noqa: E402


def test_parser_exact():
    n = A.parse_expr("( ( 8.0 + 3.0 ) - 2.0 )")
    assert n.val == 9 and n.op == "-"
    assert A.parse_expr("(7.0*(12.0-5.0))").val == 49
    assert A.parse_expr("10/4").val == Fraction(5, 2)
    for bad in ("2^3", "x+1", "-3+4", "3+"):
        try:
            A.parse_expr(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    assert A.fmt(Fraction(5, 2)) == "2.5" and A.fmt(Fraction(56, 9)) == "56/9" and not A.terminating(Fraction(1, 3))
    assert A.text_numbers("sixty-eight apples and 1,200 pears") >= {68, 1200}


def test_tree_anchor_earliest_valid():
    q = "A painter needed to paint 12 rooms in a building. Each room takes 8 hours to paint. If he already painted 5 rooms, how much longer will he take to paint the rest?"
    root = A.parse_expr("(8.0*(12.0-5.0))")
    a, n, ch, why = A.build_anchor(q, A.tree_steps(root, q), root.val, "t", 1, "np_heuristic")
    assert why is None and a["expr"] == "12 - 5" and a["value"] == "7" and a["unit"] == "rooms", (a, why)
    assert a["cue"] == "12 - 5 =" and a["statement"] == "12 - 5 = 7 rooms." and a["downstream"] == "8 * 7 = 56 hours."
    assert a["next_value"] == "56" and a["next_is_final"] and a["foil"] not in ("7", "56")
    assert n["correct"] == "Note: 12 - 5 = 7 rooms." and n["wrong"] == f"Note: 12 - 5 = {a['foil']} rooms."
    assert all(ch[k] for k in ("syntax", "unit", "plausible", "no_leak"))
    o2 = C.o2_block(a["derivation"], a["cue"], a["statement"], a["downstream"])
    assert o2["pre"] == "12 - 5 =" and o2["post"] == a["statement"] and o2["down"].endswith(a["downstream"])


def test_value_visible_and_final_excluded():
    # 12 - 5 = 7 but 7 is visible ('7 hours') -> the only non-final step is invalid -> ineligible
    q = "A painter needed to paint 12 rooms in a building. Each room takes 7 hours to paint. If he already painted 5 rooms, how much longer will he take to paint the rest?"
    root = A.parse_expr("(7.0*(12.0-5.0))")
    a, _, _, why = A.build_anchor(q, A.tree_steps(root, q), root.val, "t", 1, "np_heuristic")
    assert a is None and "value_visible" in why, why
    # single-operation problems have no nonfinal quantity
    root = A.parse_expr("2+4")
    a, _, _, why = A.build_anchor("Allan brought 2 balloons and Jake brought 4 balloons.", A.tree_steps(root, "x"), root.val, "t", 1, "x")
    assert a is None and why == "final_step"


def test_gsm8k_annotations():
    q = "Natalia sold clips to 48 of her friends in April, and then she sold half as many clips in May. How many clips did Natalia sell altogether in April and May?"
    sol = "Natalia sold 48/2 = <<48/2=24>>24 clips in May.\nNatalia sold 48+24 = <<48+24=72>>72 clips altogether in April and May.\n#### 72"
    a, n, ch, why = A.gsm8k_anchor(q, sol, Fraction(72), 1)
    assert why is None and a["value"] == "24" and a["unit"] == "clips" and a["downstream"].startswith("48 + 24 = 72")
    bad = sol.replace("=24>>", "=25>>")
    assert A.gsm8k_anchor(q, bad, Fraction(72), 1)[3] == "annotation_mismatch"


def test_asdiv_formula_units():
    q = "Mrs. Hilt found a quarter, 1 dime, and 2 nickels. How much money did she find?"
    st = A.asdiv_steps("1 (quarter)*25 (cent/quarter) + 1 (dime)*10 (cent/dime) + 2 (nickel)*5 (cent/nickel) = 45 (cent)", q, "45")
    assert st[0]["unit"] == "cent" and st[0]["value"] == 25
    for bad in ("x:The number; x+3x=20", "LCM[3,5]=15", "47/5=9 r2; 5-2=3", "2:3=12:18"):
        try:
            A.asdiv_steps(bad, q, "1")
            raise AssertionError(bad)
        except ValueError:
            pass


def test_notes_leakage_checks():
    notes = dict(correct="Note: 12 - 5 = 7 rooms.", wrong="Note: 12 - 5 = 17 rooms.", neutral="Note: The problem gives 56 rooms.",
                 irrelevant="Note: 9 - 3 = 6 in general.")
    ch, _ = A.check_notes(notes, Fraction(7), Fraction(17), Fraction(56), "rooms", {Fraction(12), Fraction(5)})
    assert not ch["no_leak"]  # the final answer 56 is in the neutral note
    notes["neutral"] = "Note: The problem gives 12 rooms."
    ch, _ = A.check_notes(notes, Fraction(7), Fraction(17), Fraction(56), "rooms", {Fraction(12), Fraction(5)})
    assert ch["no_leak"] and ch["syntax"] and ch["unit"] and ch["plausible"]
    notes["wrong"] = "Note: 12 - 5 = 17 meters."
    assert not A.check_notes(notes, Fraction(7), Fraction(17), Fraction(56), "rooms", set())[0]["unit"]


def _ld(text_body, opts, gold):
    return ("The following paragraphs each describe a set of three objects arranged in a fixed order. The statements are "
            "logically consistent within each paragraph. " + text_body + "\nOptions:\n" +
            "\n".join(f"({C.LET[i]}) {o}" for i, o in enumerate(opts))), gold


def test_logic_anchor_solver():
    t, g = _ld("On a shelf, there are three books: a red book, a blue book, and a green book. The red book is to the left of "
               "the blue book. The green book is the rightmost.",
               ["The red book is the leftmost", "The blue book is the leftmost", "The green book is the leftmost"], "A")
    a, n, ch, ex, why = LG.ld_anchor(t, g)
    assert why is None and a["value"] == "blue book", (a, why)
    assert a["statement"] == "The book that is the second from the left is the blue book."
    assert a["relation"]["rank"] == 2 and ex["n_models"] == 1 and ex["answer_obj"] == "red book"
    assert a["foil"] != "red book" and a["next_value"] == "red book" and a["next_is_final"]
    assert LG.ld_verify2(t, g, a)[0] == "correct"
    assert "leftmost" not in a["statement"]  # not the queried position (not option text)
    # wrong gold -> rejected (label boundary)
    assert LG.ld_anchor(t, "B")[4] == "gold_mismatch"
    # two models -> not entailed
    t2, _ = _ld("On a shelf, there are three books: a red book, a blue book, and a green book. The red book is to the left "
                "of the blue book.", ["The red book is the leftmost", "The blue book is the leftmost", "The green book is the leftmost"], "A")
    assert LG.ld_anchor(t2, "A")[4].startswith("models=")


def test_logic_negation_contradiction():
    t, g = _ld("In a golf tournament, there were three golfers: Amy, Eli, and Joe. Amy finished above Eli. Joe finished first.",
               ["Amy finished last", "Eli finished last", "Joe finished last"], "B")
    P = LG.parse_ld(t)
    M = LG.models(P)
    assert len(M) == 1 and M[0] == {"Amy": 2, "Eli": 3, "Joe": 1}
    a, _, _, _, why = LG.ld_anchor(t, g)
    assert why is None and a["value"] == "Amy" and not [m for m in M if m["Amy"] != 2]


def test_dedup_variants():
    d = B.Dedup()
    d.add("Josh had 19 marbles in his collection. He lost 11 marbles and found 5 new ones. How many marbles does he have now?", "old:1")
    assert d.flag("Josh had 19 marbles in his collection.  He lost 11 marbles and found 5 new ones! How many marbles does he have now?").startswith("exact")
    assert d.flag("Josh had 21 marbles in his collection. He lost 11 marbles and found 7 new ones. How many marbles does he have now?").startswith("variant")
    assert d.flag("Josh had 21 marbles in his collection. He lost 11 marbles and found 7 new ones. How many marbles does he have right now?").startswith("near")
    assert d.flag("Completely different problem about 3 trains leaving a station at noon.") is None
    p = "x " * 60
    d.add("Q1 " + p, "old:2", passage=p)
    assert d.flag("another question", passage=p).startswith("shared_passage")


def test_split_and_subsets_deterministic():
    assert C.split_of("g1") == C.split_of("g1")
    fr = collections.Counter(C.split_of(f"g{i}") for i in range(20000))
    assert abs(fr["dev"] / 20000 - .2) < .015
    s = [C.subsets(f"i{i}") for i in range(20000)]
    assert abs(sum(x["sub10"] for x in s) / 20000 - .1) < .01 and all(x["sub25"] or not x["sub10"] for x in s)


def test_synthetic_small():
    import o1_synth as S
    rows, rej = S.build(set(), set(), 2, 1, C.split_of, C.subsets, C.item_hash)
    assert len([r for r in rows if r["split"] != "pilot"]) == 32
    for r in rows:
        a, W = r["anchor"], r["worlds"]
        assert a["value"] == W["A"]["mid"] and a["foil"] == W["B"]["mid"] != a["value"]
        assert W["A"]["answer"] != W["B"]["answer"] and r["options"] == [o for o in r["options"]]
        assert r["options"][C.LET.index(W["A"]["gold"])] == W["A"]["answer"]
        assert a["statement"] == f"{a['cue']} {a['value']}." and r["cf_anchor"]["value"] == W["B"]["mid"]
        assert r["locked"]["alternative"] not in (a["value"], a["foil"])
        assert r["notes"]["correct"].endswith(a["value"] + ".") and r["notes"]["wrong"].endswith(a["foil"] + ".")
        assert a["derivation"].count("\n") == max(0, r["length"] // 2 - 2)


def test_ledger():
    path = os.environ.get("O1_LEDGER", C.P_LEDGER)
    if not os.path.exists(path):
        print("  (ledger not frozen yet: skipped)")
        return
    rows = C.load_jsonl(path)
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids))
    gs = collections.defaultdict(set)
    for r in rows:
        gs[r["group"]].add("dev" if r["split"] == "pilot" else r["split"])
        assert r["hash"] == C.item_hash(r["id"])
        a, n = r["anchor"], r["notes"]
        assert a["statement"] == a["cue"] + " " + a["value"] + a["terminator"]
        assert a["masked"] == a["cue"] + " [MASK]" + a["terminator"]
        assert a["value"] != a["foil"] and a["verified"]
        assert r["o2"]["pre"].endswith(a["cue"]) and r["o2"]["post"].endswith(a["statement"])
        assert all(r["note_checks"][k] for k in ("syntax", "unit", "plausible", "no_leak"))
        assert n["correct"].endswith(a["statement"]) and set(n) >= {"correct", "wrong", "neutral", "irrelevant"}
        assert r["answer"] not in ("", None)
        if r["kind"] == "natural":
            assert r["audit"]["label"] in ("correct", "ambiguous")
            if r["grader"]["type"] == "numeric":
                v = A.frac(a["value"])
                assert v not in A.text_numbers(r["question"]) and A.frac(a["foil"]) not in A.text_numbers(r["question"])
                assert A.frac(r["answer"]) not in A.text_numbers(n["correct"] + " " + n["wrong"] + " " + n["neutral"])
                assert r["question"] in r["prompt_text"] and r["prompt_text"].startswith(C.INSTR_NUM)
            else:
                assert r["options"][C.LET.index(r["answer"])] == r["grader"]["text"]
                assert not any(a["statement"].rstrip(".") in o for o in r["options"])
        else:
            assert r["options"][C.LET.index(r["answer"])] == r["answer_text"] == r["worlds"]["A"]["answer"]
    assert all(len(v) == 1 for v in gs.values()), "group straddles splits"
    pil = collections.Counter(r["stratum"] for r in rows if r["split"] == "pilot")
    assert all(v <= C.NPILOT for v in pil.values())
    ranks = collections.defaultdict(list)
    for r in rows:
        ranks[(r["stratum"], r["split"])].append((r["hash"], r["rank"]))
    for v in ranks.values():
        assert [k for _, k in sorted(v)] == list(range(len(v)))
    print(f"  ledger ok: {len(rows)} rows")


if __name__ == "__main__":
    random.seed(0)
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns:
        f()
        print("ok", f.__name__)
    print(f"{len(fns)} tests passed")
