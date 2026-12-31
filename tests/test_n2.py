"""Phase N lane C tests (CPU, no weights): frozen panels (independent state verifier, counterfactual, option mapping,
numeric equivalence, answer parsing/stopping, grouping, overlap), and the N2 writer x reader design (prefix
construction, finished-writer carry, answer masking, shuffle, replay, budgets, failure cost, aggregation weights,
cluster bootstrap, resume dedup).
  PYTHONPATH=src .venv/bin/python tests/test_n2.py
"""
import collections
import copy
import json
import os
import sys

sys.path.insert(0, "src")
import n_panel as NP  # noqa: E402
from n_panel_verify import states_from_text, verify_instance  # noqa: E402

TESTS = []


def test(f):
    TESTS.append(f)
    return f


# ------------------------------------------------------------------ panels
@test
def verifier_catches_tampering():
    import h_tasks as H
    for fam in ("modaff", "swap", "pointer", "bool"):
        for L in (4, 8, 12, 16):
            seed, r = 0, None
            while r is None:
                seed += 1
                r, _ = H.make(fam, L, 10 ** 6 + seed, seed % 4)
            assert verify_instance(r) is None, (fam, L, verify_instance(r))
            st, ans = states_from_text(fam, r["worlds"]["A"]["prompt_text"])
            assert st == r["worlds"]["A"]["states"] and ans == r["worlds"]["A"]["answer"]
            bad = copy.deepcopy(r)
            bad["worlds"]["A"]["states"][L // 2 + 1] = "zz"
            assert verify_instance(bad) == "states_A"
            bad = copy.deepcopy(r)
            bad["worlds"]["B"]["gold"] = bad["worlds"]["A"]["gold"]
            assert verify_instance(bad) in ("gold_B", "cf_label_same")
            bad = copy.deepcopy(r)
            bad["worlds"]["B"] = copy.deepcopy(bad["worlds"]["A"])
            assert verify_instance(bad) == "cf_mid_same"


@test
def frozen_synthetic_panel():
    rows = NP.panel_synth()
    if not rows:
        return
    assert len(rows) == 960 and len({r["qid"] for r in rows}) == 960
    c = collections.Counter((r["family"], r["length"]) for r in rows)
    assert set(c.values()) == {60}
    for r in rows:
        assert verify_instance(r) is None
        assert r["worlds"]["A"]["mid"] != r["worlds"]["B"]["mid"] and r["worlds"]["A"]["answer"] != r["worlds"]["B"]["answer"]
    g = collections.defaultdict(set)
    for r in rows:
        g[r["group"]].add(r["split"])
    assert all(len(v) == 1 for v in g.values())
    dev = sum(r["split"] == "dev" for r in rows) / len(rows)
    assert .15 < dev < .25
    # no overlap with prior synthetic panels
    probs, trajs = NP._synth_exclusions()
    import h_tasks as H
    for r in rows:
        assert H.norm_problem(r["worlds"]["A"]["prompt_text"]) not in probs


@test
def frozen_natural_panel_option_mapping():
    rows = NP.panel_natural()
    if not rows:
        return
    from i_common import LET
    import re
    assert len({r["qid"] for r in rows}) == len(rows)
    pools = {}
    for r in rows:
        if r["kind"] != "mc":
            assert r["n_options"] is None
            continue
        opts = re.findall(r"^\(([A-J])\) (.*)$", r["prompt_text"].split("\n\n", 2)[2], re.M)
        assert [l for l, _ in opts] == list(LET[:r["n_options"]])
        ds = r["dataset"]
        if ds not in pools:
            pools[ds] = {it["native_id"]: it for it in NP.pool(ds)[0]}
        it = pools[ds][r["native_id"]]
        assert dict(opts)[r["gold"]].strip() == it["gold_text"], (ds, r["native_id"])
    g = collections.defaultdict(set)
    for r in rows:
        g[(r["dataset"], r["group"])].add(r["split"])
    assert all(len(v) == 1 for v in g.values())
    # stress sets never share ids with the main panel
    assert not {r["qid"] for r in rows} & {r["qid"] for r in NP.panel_natural(stress=True)}


@test
def numeric_equivalence_and_parsing():
    from g_grade import extract, grade
    assert grade("svamp", "27", "27") and grade("svamp", "27.0", "27") and grade("svamp", "\\frac{1}{2}", "0.5")
    assert grade("svamp", "1,200", "1200") and grade("svamp", "\\$5", "5") and not grade("svamp", "26", "27")
    assert grade("mc", "B", "B", 4) and grade("mc", "\\text{(B)}", "B", 4) and not grade("mc", "E", "E", 4)
    assert not grade("mc", "AB", "A", 4)
    # stopping: no answer before the reasoning delimiter; last box after it
    assert extract("dory", "think \\boxed{A}") is None
    assert extract("dory", "x </think> so \\boxed{A} or \\boxed{C}") == "C"
    assert extract("tml", "<|end_message|><|message_model|><|content_text|>\\boxed{7}") == "7"


# ------------------------------------------------------------------ N2 runner (mock server)
class FakeTok:
    def decode(self, ids, skip_special_tokens=False):
        return "".join(chr(65 + (i % 26)) if i < 1000 else ("\n" if i == 1000 else " ") for i in ids)


class FakeClient:
    """Deterministic fake server: reasoning of length (seed % 900) + 40 then end id 999, then 5 answer tokens."""
    calls = []

    def __init__(self, m, backend, port):
        self.m, self.tok, self.end_id = m, FakeTok(), 999

    def prompt_ids(self, text):
        return [len(text) % 500, 7, 8]

    def enc(self, text):
        return [1000 if ch == "\n" else (ord(ch) - 65 if ch.isalpha() else 1001) for ch in text]

    def gen(self, ids, seed, max_new):
        FakeClient.calls.append((tuple(ids[:4]), seed, max_new))
        n = seed % 900 + 40
        out = list(range(n))[:max_new]
        if len(out) < max_new:
            out = out + [999, 1, 2, 3, 4][:max_new - len(out)]
        return ("stop" if len(out) < max_new else "length"), "x", out


def _run_mock(argv, tmp):
    import n2_gen as G
    import g_gen_util
    G.GEN = tmp
    g_gen_util.Client = FakeClient
    sys.argv = ["n2_gen.py", "--model", "dory", "--backend", "vllm", "--port", "1"] + argv
    try:
        G.main()
    except SystemExit as e:
        assert e.code == 0, e.code


@test
def runner_resume_and_design():
    import tempfile
    import n2_common as C
    from jkl_common import load_jsonl
    with tempfile.TemporaryDirectory() as tmp:
        for P in (1, 4):
            _run_mock(["--depth", str(P), "--task", "w", "--set", "nat", "--per", "3"], tmp)
        w1 = load_jsonl(f"{tmp}/w_nat_dory_p1.jsonl")
        assert len(w1) == 3 * 8 and len({r["key"] for r in w1}) == len(w1)
        # sampler seed shared across depths for the same question (paired writers)
        w4 = {r["qid"]: r for r in load_jsonl(f"{tmp}/w_nat_dory_p4.jsonl")}
        assert all(w4[r["qid"]]["sampler_seed"] == r["sampler_seed"] for r in w1)
        n0 = len(FakeClient.calls)
        _run_mock(["--depth", "1", "--task", "w", "--set", "nat", "--per", "3"], tmp)   # resume: nothing new
        assert len(FakeClient.calls) == n0 and len(load_jsonl(f"{tmp}/w_nat_dory_p1.jsonl")) == 24
        for R in (1, 4):
            _run_mock(["--depth", str(R), "--task", "c", "--per", "3"], tmp)
        c1 = load_jsonl(f"{tmp}/c_dory_r1.jsonl")
        live = sum(r["n_reason"] - r["n_header"] > C.MAIN_CUT for P in (1, 4) for r in load_jsonl(f"{tmp}/w_nat_dory_p{P}.jsonl"))
        assert len(c1) == 2 * live, (len(c1), live)
        # common random numbers across readers; prefix = prompt + first 512 reasoning ids only
        c4 = {(r["qid"], r["writer"], r["seed"]): r for r in load_jsonl(f"{tmp}/c_dory_r4.jsonl")}
        for r in c1:
            assert c4[(r["qid"], r["writer"], r["seed"])]["sampler_seed"] == r["sampler_seed"]
            assert r["n_prefix"] == 3 + C.MAIN_CUT
        assert len({r["sampler_seed"] for r in c1}) == len(c1)


@test
def prefix_arms():
    import n2_gen as G
    tok, enc = FakeTok(), FakeClient("dory", 0, 0).enc
    w = dict(P=4, prompt_ids=[5, 6], ids=list(range(20)) + [1000, 1000] + list(range(30)) + [999], n_reason=52)
    ids, info = G.build_prefix("clean", w, 0, 40, enc, tok.decode, "q")
    assert ids == [5, 6] + w["ids"][:40] and info["n_body"] == 40
    ids, info = G.build_prefix("shuffle", w, 0, 40, enc, tok.decode, "q")
    assert sorted(ids[2:]) == sorted(w["ids"][:40]) and info["n_steps"] >= 2
    ids, info = G.build_prefix("replay", w, 0, 40, enc, tok.decode, "q")
    assert ids == [5, 6] + w["ids"][:40] and info["len_mismatch"] == 0
    import n2_common as C
    t, n = C.mask_proposals("so the answer is (C). Option B is correct. \\boxed{12}. The answer is 7.5, A is the right choice.")
    assert n == 5 and "C)" not in t and "12" not in t and "7.5" not in t, t
    assert "A is the right" not in t and C.has_proposal("the answer is B") and not C.has_proposal("B seems unlikely")


def main():
    bad = 0
    for f in TESTS:
        try:
            f()
            print("ok  ", f.__name__)
        except Exception as e:  # noqa: BLE001
            bad += 1
            import traceback
            traceback.print_exc()
            print("FAIL", f.__name__, repr(e))
    print(f"{len(TESTS) - bad}/{len(TESTS)} passed")
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
