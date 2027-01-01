"""Phase O lane D, O5 unit tests (no GPU). PYTHONPATH=src .venv/bin/python tests/test_o5.py"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

import o5_common as C  # noqa: E402
import o5_gen as G  # noqa: E402
import od_ledger as L  # noqa: E402

NAT = dict(id="o1-svamp-1", kind="natural", dataset="svamp", domain="arithmetic", stratum="svamp", group="g1",
           split="blind", rank=0, sub25=True, prompt_text="Solve. Tom has 12 rooms and paints 5.", question="Tom has 12 rooms and paints 5. Then 2 more.",
           answer="5", grader={"type": "numeric", "value": 5.0},
           notes={"correct": "Note: 12 - 5 = 7 rooms.", "neutral": "Note: Tom has 12 rooms."},
           anchor=dict(kind="arith_equation", derivation="Tom starts with 12 rooms.\nHe paints 5 of them.", cue="12 - 5 =",
                       value="7", foil="8", terminator=" rooms.", statement="12 - 5 = 7 rooms.", masked="12 - 5 = [MASK] rooms.",
                       expr="12 - 5"))
SYN = dict(id="o1s-modaff-8-3", kind="synthetic", dataset="h2_modaff_8", domain="synthetic", stratum="modaff_8", group="p3",
           split="blind", rank=0, sub25=True, prompt_text="P", answer="B", grader={"type": "mc", "letter": "B", "n_options": 4},
           notes={}, family="modaff", length=8,
           anchor=dict(kind="synthetic_midpoint", derivation="After step 1, x = 11.\nAfter step 2, x = 40.\nAfter step 3, x = 5.",
                       cue="After step 4, x =", value="46", foil="71", terminator=".", statement="After step 4, x = 46.",
                       masked="After step 4, x = [MASK]."),
           worlds={"A": {"gold": "B"}, "B": {"gold": "D"}}, locked={"alternative": "33", "distractor": "71"},
           cf_anchor={"value": "71", "foil": "46"})


def test_canon_arms():
    q = L.norm(NAT)
    t = {a: C.canon_text(q, a) for a in C.NAT_ARMS}
    d = NAT["anchor"]["derivation"]
    assert t["intact"][0] == d + "\n12 - 5 = 7 rooms." + C.BRIDGE
    assert t["deleted"][0] == d + C.BRIDGE and "7" not in t["deleted"][0]
    assert t["placeholder"][0] == d + "\n12 - 5 = [MASK] rooms." + C.BRIDGE
    assert t["incorrect"][0] == d + "\n12 - 5 = 8 rooms." + C.BRIDGE and t["incorrect"][1]["slot_value"] == "8"
    sup, info = t["superseded"]
    assert sup.endswith("12 - 5 = 7 rooms." + C.BRIDGE) and info["deleted_chars"] == len("He paints 5 of them.")
    assert "He paints 5 of them." not in sup and "Tom starts with 12 rooms." in sup
    assert C.canon_text(q, "swap") == (None, "swap_synthetic_only")
    # every arm keeps the same question and no arm shows any later solution text
    for a, (txt, _) in t.items():
        assert txt.startswith("Tom starts") or a == "superseded"
        assert "then 2 more" not in txt.lower()


def test_canon_synthetic():
    q = L.norm(SYN)
    assert C.canon_text(q, "incorrect")[0].endswith("After step 4, x = 33." + C.BRIDGE)    # alternative: neither world
    t, info = C.canon_text(q, "swap")
    assert t.endswith("After step 4, x = 71." + C.BRIDGE) and info["consequence_gold"] == "D"
    sup, inf = C.canon_text(q, "superseded")
    assert sup.count("After step") == 3 and "After step 4, x = 46." in sup
    # no derivation -> superseded ineligible, others still defined
    q2 = L.norm(dict(SYN, anchor=dict(SYN["anchor"], derivation="")))
    assert C.canon_text(q2, "superseded") == (None, "no_derivation")
    assert C.canon_text(q2, "intact")[0] == "After step 4, x = 46." + C.BRIDGE
    assert C.canon_text(q2, "deleted")[0] == C.BRIDGE


def test_superseded_length_rule():
    assert C.superseded_edit("a\nbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", "cccccccccc") == (None, "no_length_matched_line")
    d2, dl = C.superseded_edit("xxxxxxxxxx\nyyyyyyyyyyyy\nzzzzzzzzzz", "cccccccccc")
    assert dl == "xxxxxxxxxx" and d2 == "yyyyyyyyyyyy\nzzzzzzzzzz"   # tie -> earliest


def test_localize_and_edit():
    q = L.norm(dict(NAT, question="Tom has 12 rooms and paints 5."))
    r = "Let me see.\nTom had 12 rooms, painted 5, so 12 - 5 = 7 left.\nThen 7 - 2 = 5.\nSo answer 5."
    loc, why = C.localize(q, r)
    assert why is None and loc["line"].endswith("7 left.") and r[loc["start"]:loc["end"]] == loc["line"]
    assert C.trace_text(q, r, loc, "intact") == "Let me see.\n" + loc["line"] + "\n"
    assert C.trace_text(q, r, loc, "deleted") == "Let me see.\n"
    inc = C.trace_text(q, r, loc, "incorrect")
    assert "= 8 left." in inc and "12" in inc and "= 7" not in inc
    # value in the question, no operands, proposal before, missing value, non-numeric
    assert C.localize(L.norm(dict(NAT, question="Tom has 7 rooms")), r) == (None, "value_in_question")
    assert C.localize(q, "Hmm.\nMaybe 7.\nmore") == (None, "first_mention_without_operands")
    assert C.localize(q, "The answer is 3.\n12 - 5 = 7\nx") == (None, "answer_proposal_before_anchor")
    assert C.localize(q, "nothing here") == (None, "value_not_in_trace")
    assert C.localize(q, "so 12 - 5 = 7") == (None, "anchor_at_reasoning_end")
    assert C.localize(L.norm(dict(NAT, anchor=dict(NAT["anchor"], value="the red book"))), r) == (None, "non_numeric_anchor")


def test_jobs_seeds_resume():
    enc = lambda t: [ord(c) for c in t]
    rows = [NAT, dict(NAT, id="o1-svamp-2", rank=1, sub25=False), SYN]
    with tempfile.TemporaryDirectory() as td:
        p = f"{td}/o1_ledger.jsonl"
        with open(p, "w") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")
        real_load = L.load
        L.load = lambda paths=None: real_load([p])
        C_out = C.out_path
        G.out_path = lambda m, R, s, w: f"{td}/{m}_{R}_{s}.jsonl"
        try:
            f = {}
            path, jobs = G.build_jobs("dory", 1, "nat", "blind", 0, enc, lambda t: [1, 2], [9], funnel=f)
            assert len(jobs) == 5 * 2 and f[("superseded", "eligible")] == 1     # sub25 only: item 2 excluded
            assert all(j["prompt"][:3] == [1, 2, 9] for j in jobs)
            _, jD = G.build_jobs("dory", 4, "nat", "blind", 0, enc, lambda t: [1, 2], [9])
            assert [j["seed"] for j in jD] == [j["seed"] for j in jobs]           # shared across readers
            assert len({j["seed"] for j in jobs}) == 2                           # shared across arms, differ by seed
            assert len({j["k"] for j in jobs + jD}) == 20
            with open(path, "w") as fh:
                fh.write(json.dumps(dict(key=jobs[0]["k"])) + "\n" + '{"key": "tr')
            _, j2 = G.build_jobs("dory", 1, "nat", "blind", 0, enc, lambda t: [1, 2], [9])
            assert [j["k"] for j in j2] == [j["k"] for j in jobs[1:]]
            _, js = G.build_jobs("dory", 1, "syn", "blind", 0, enc, lambda t: [1, 2], [9])
            assert len(js) == 6 * 2 and {j["arm"] for j in js} == set(C.SYN_ARMS)
        finally:
            L.load = real_load
            G.out_path = C_out


def test_stats_end_to_end():
    import csv
    import o5_stats as T
    rows = []
    for i in range(30):
        rows.append(dict(NAT, id=f"o1-svamp-{i}", dataset=("svamp", "asdiv")[i % 2], stratum=("svamp", "asdiv")[i % 2], group=f"g{i}", rank=i))
        rows.append(dict(SYN, id=f"o1s-modaff-8-{i}", group=f"p{i}", rank=i))
    with tempfile.TemporaryDirectory() as td:
        p = f"{td}/o1_ledger.jsonl"
        with open(p, "w") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")
        real_load = L.load
        L.load = lambda paths=None: real_load([p])
        T.out_path = lambda m, R, s, w: f"{td}/{m}_{R}_{s}_{w}.jsonl"
        T.RES, T.VERDICT, T.MODELS = f"{td}/res", f"{td}/o5.md", ("dory",)
        try:
            enc = lambda t: [ord(c) for c in t]
            for R in C.SD["dory"]:
                for set_ in ("nat", "syn"):
                    _, jobs = G.build_jobs("dory", R, set_, "blind", 0, enc, lambda t: [1], [])
                    with open(T.out_path("dory", R, set_, "blind"), "w") as fh:
                        for j in jobs:
                            q = j["q"]
                            if set_ == "syn":
                                ans = "D" if j["arm"] == "swap" else ("B" if j["arm"] != "deleted" else "A")
                            else:
                                ans = "5" if j["arm"] in ("intact", "superseded") else "4"
                            out = ("so 7 then" if j["arm"] == "intact" else "") + "</think>\\boxed{%s}" % ans
                            fh.write(json.dumps(G.rec("dory", R, "blind", j, "stop", out, [0] * 50, -1, 0)) + "\n")
            T.main()
            res = list(csv.DictReader(open(f"{td}/res/contrasts.csv")))
            get = lambda **kw: [r for r in res if all(r[k] == str(v) for k, v in kw.items())]
            r = get(model="dory", split="blind", set="nat", budget=1024, contrast="deleted_minus_intact_readers")[0]
            assert float(r["estimate"]) == -1.0 and r["n"] == "30"
            r = get(model="dory", split="blind", set="nat", budget=1024, contrast="deleted_minus_superseded_readers")[0]
            assert float(r["estimate"]) == -1.0
            r = get(model="dory", split="blind", set="syn", budget=1024, contrast="swap_follow_r4")[0]
            assert float(r["estimate"]) == 1.0
            r = get(model="dory", split="blind", set="nat", budget=1024, contrast="regen_r1_intact")[0]
            assert float(r["estimate"]) == 1.0
        finally:
            L.load = real_load


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
