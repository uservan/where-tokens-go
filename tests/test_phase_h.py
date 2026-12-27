"""Phase H unit tests (CPU).  PYTHONPATH=src .venv/bin/python tests/test_phase_h.py"""
import json
import os

import h1_parse as H

MOD = dict(ops=[(80, 18), (5, 30), (52, 72), (41, 67)])
MOD_A = ["10", "42", "46", "39", "17"]  # x0..x4 under the ops above
BOOL = dict(names=["alpha", "pearl", "ivory", "kestrel", "onyx"], signs=[False, True, True, False])
BOOL_A = ["false", "false", "true", "false", "false"]
PTR_A = ["do30", "fo81", "hi36", "ca82", "se74"]
PTR = dict(table={"do30": "fo81", "fo81": "hi36", "hi36": "ca82", "ca82": "se74", "se74": "ki20"})


class Tok:  # whitespace tokenizer with offsets, enough for the exact-sum assertion
    def __call__(self, text, add_special_tokens=False, return_offsets_mapping=False):
        import re
        offs = [(m.start(), m.end()) for m in re.finditer(r"\S+|\s+", text)]
        return {"input_ids": list(range(len(offs))), "offset_mapping": offs}


def ev(model, fam, inst, A, text, L):
    P = H.parse(model, fam, inst, A, text, L)
    return {(st, k) for _, st, k in P["events"]}


def test_modaff_paraphrase_and_partial_arithmetic():
    t = ("Step1: x1 = (80*10 + 18) mod 97 = (800+18=818) mod 97. 97*8=776, 818-776=42. x1=42.\n"
         "Second update: (5*42 + 30) = 240, and 240 mod 97 leaves remainder 46.\n")
    e = ev("dory", "modaff", MOD, MOD_A, t, 4)
    assert (1, "correct") in e and (2, "correct") in e
    assert not any(k == "wrong" for _, k in e), e  # 776 / 818 / 240 are partial arithmetic, not states


def test_modaff_merged_steps_one_line():
    t = "x1 = 42, x2 = 46, x3 = 39.\n"
    e = ev("dory", "modaff", MOD, MOD_A, t, 4)
    assert {(1, "correct"), (2, "correct"), (3, "correct")} <= e


def test_modaff_wrong_then_corrected():
    t = "x2 = 45.\nWait, recheck: x2 = 46.\n"
    e = ev("dory", "modaff", MOD, MOD_A, t, 4)
    assert (2, "wrong") in e and (2, "correct") in e


def test_modaff_unindexed_value_is_unknown():
    t = "So we get 39 somewhere.\n"
    e = ev("dory", "modaff", MOD, MOD_A, t, 4)
    assert not any(k == "correct" for _, k in e)


def test_bool_negation_and_conditionals():
    t = ("Rule1: if alpha true then pearl true, if alpha false then pearl false. So pearl false.\n"
         "pearl false => ivory true. kestrel is not true.\n")
    e = ev("dory", "bool", BOOL, BOOL_A, t, 4)
    assert {(1, "correct"), (2, "correct"), (3, "correct")} <= e
    assert not any(k == "wrong" for _, k in e), e


def test_bool_rule_case_listing_not_counted():
    t = "Rule 2: pearl true -> ivory false; pearl false -> ivory true.\n"
    e = ev("dory", "bool", BOOL, BOOL_A, t, 4)
    assert not e, e


def test_bool_question_not_counted():
    t = "Is onyx true or false? Need ivory true/false.\n"
    assert not ev("dory", "bool", BOOL, BOOL_A, t, 4)


def test_pointer_chain_and_offpath():
    t = "step1 do30 -> fo81\nstep2 fo81 -> hi36\nhi36 -> zz99\n"
    e = ev("dory", "pointer", PTR, PTR_A, t, 4)
    assert (1, "correct") in e and (2, "correct") in e and (3, "wrong") in e


def test_pointer_false_match_restating_previous():
    t = "Now at fo81.\n"
    e = ev("dory", "pointer", PTR, PTR_A, t, 4)
    assert not any(k == "wrong" for _, k in e)


def test_swap_before_after_and_partial_tracking():
    inst = dict(ops=[(1, 3), (4, 1)], query=1, objs=["candle", "hammer", "glove", "needle", "kettle"])
    A = ["box 1: candle, box 2: hammer, box 3: glove, box 4: needle, box 5: kettle",
         "box 1: candle, box 2: needle, box 3: glove, box 4: hammer, box 5: kettle",
         "box 1: candle, box 2: kettle, box 3: glove, box 4: hammer, box 5: needle"]
    t = "Step1: swap box2 and box4. Before: box2 hammer, box4 needle -> now box2 needle, box4 hammer.\n"
    e = ev("dory", "swap", inst, A, t, 2)
    assert (1, "correct") in e and not any(k == "wrong" for _, k in e), e


def test_exact_token_partition():
    t = ("We need x.\n\nStep1: x1 = 42. Step2: x2 = 45. x2 = 46. Recheck x1 = 42. Some words."
         "<|end_message|><|message_model|><|content_text|>\\boxed{A}<|end_message|>")
    a = H.account("tml", Tok(), "modaff", MOD, MOD_A, "<|message_model|><|content_thinking|>" + t, [1, 2, 3, 9, 7, 7], 9, 4)
    b = a["buckets"]
    assert sum(v for k, v in b.items() if k != "final") == a["n_reason_tok"]
    assert b["final"] == 3 and b["first_update"] > 0 and b["wrong"] > 0 and b["restatement"] > 0
    assert a["steps"][1]["repeats"] == 1 and a["steps"][2]["corrected"]


def test_argument_metrics():
    t = ("Option A says X, which is wrong. (B) seems plausible. Option C is irrelevant. Back to A: actually A is not the answer. "
         "So the answer is B. Hmm, no, the answer is C. Final answer is B.</think>\\boxed{B}")
    m = H.argument_metrics("dory", Tok(), t)
    assert m["options_considered"] == 3 and m["returns_to_rejected"] >= 1 and m["answer_revisions"] == 2


def test_manifest_disjoint_and_balanced():
    p = "outputs/phase_h/manifest/h2_instances.jsonl"
    if not os.path.exists(p):
        return
    import collections
    import h_tasks
    rows = [json.loads(l) for l in open(p)]
    main = [r for r in rows if not r["pilot"]]
    assert len(main) == 4800 and len({r["base"] for r in rows}) == len(rows)
    g2 = {h_tasks.norm_problem(json.loads(l)["worlds"]["A"]["prompt_text"]) for l in open("outputs/phase_g/g2/instances.jsonl")}
    assert not any(h_tasks.norm_problem(r["worlds"]["A"]["prompt_text"]) in g2 for r in rows)
    for (f, L), v in collections.Counter((r["family"], r["length"]) for r in main).items():
        assert v == 300
        gp = collections.Counter(r["worlds"]["A"]["gold"] for r in main if r["family"] == f and r["length"] == L)
        assert max(gp.values()) - min(gp.values()) <= 1, (f, L, gp)
    sp = collections.defaultdict(set)
    for r in rows:
        sp[r["base"]].add(r["split"])
    assert all(len(v) == 1 for v in sp.values())


def test_h4_variants_and_keys():
    p = "outputs/phase_h/manifest/h2_instances.jsonl"
    if not os.path.exists(p):
        return
    import h_gen
    rows = [json.loads(l) for l in open(p)][:40]
    for r in rows:
        v, meta = h_gen.h4_variants(r, Tok())
        assert set(v) == {"intact", "deleted", "neutral", "incorrect", "superseded"}
        req = {x.rsplit("\n", 1)[1] for x in v.values()}
        assert len(req) == 1  # identical downstream request
        assert meta["wrong_changes_answer"] and not meta["leak"]  # leak: final answer equals a prefix state (non-bool)
    k = {h_gen.sha([h_gen.CFG, "tml", r["base"], s, P, "h2", "natural", 8192]) for r in rows for s in (8101, 8102) for P in (1, 5)}
    assert len(k) == len(rows) * 4


if __name__ == "__main__":
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
            n += 1
    print(f"{n} tests passed")
