"""Phase O lane D, O4 unit tests (no GPU). PYTHONPATH=src .venv/bin/python tests/test_o4.py"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("HF_HOME", "/scratch/pioneer/jobs/wxy320/huggingface")

import numpy as np  # noqa: E402

import od_ledger as L  # noqa: E402
import o4_common as C  # noqa: E402
import o4_gen as G  # noqa: E402


def item(i, ds="gsm8k", dom="arithmetic", sub20=False):
    return dict(qid=f"q{i}", dataset=ds, domain=dom, group=f"g{i}", split="blind", kind="svamp", gold="7", n_options=None,
                prompt_text="p", note_correct=" x = 12 ", note_neutral="there are 3 boxes", anchor_value="12", rank=i,
                sub20=sub20, sub25=False)


def writer(P, n_reason, nh=0, n_gen=None, finish="stop", verdict="correct"):
    ids = list(range(1000, 1000 + (n_gen or n_reason + 10)))
    return dict(key=f"w{P}", P=P, prompt_ids=[1, 2, 3], ids=ids, n_header=nh, n_reason=n_reason, n_gen=len(ids),
                finish=finish, verdict=verdict)


def enc(t):
    return [ord(ch) for ch in t]


def test_prefix_exact():
    q = item(0)
    w = writer(4, 500, nh=2)
    ids, info = C.build_prefix(q, "correct", w, 128, enc)
    note = enc(C.NOTE_WRAP % "x = 12")  # note text is stripped before wrapping
    assert ids == [1, 2, 3] + w["ids"][:2] + w["ids"][2:130] + note
    assert info == dict(n_body=128, n_note=len(note), n_head=5)
    sh, inf2 = C.build_prefix(q, "sham", w, 128, enc)
    assert sh == [1, 2, 3] + w["ids"][:130] and inf2["n_note"] == 0
    nn, _ = C.build_prefix(q, "neutral", w, 128, enc)
    assert nn[:133] == ids[:133] and nn[133:] == enc(C.NOTE_WRAP % "there are 3 boxes")
    # a prefix may never reach the writer's reasoning end
    try:
        C.build_prefix(q, "correct", writer(1, 130, nh=2), 128, enc)
        raise AssertionError("closed writer accepted")
    except AssertionError as e:
        assert "reasoning end" in str(e)
    assert C.live(writer(1, 131, nh=2), 128) and not C.live(writer(1, 130, nh=2), 128)
    assert C.suffix_cap(w, 128) == 2048 - 2 - 128


def test_plan_sub20():
    a = C.plan(item(0), (128, 256, 512), ("correct", "neutral", "sham"))
    assert a == [(128, "correct"), (128, "neutral")]
    b = C.plan(item(0, sub20=True), (128, 256, 512), ("correct", "neutral", "sham"))
    assert len(b) == 9 and (128, "sham") in b and (512, "sham") in b


def mk_cont(q, w, R, cut, arm, s, verdict, n_gen, finish="stop", n_note=9, nh=0):
    return dict(qid=q["qid"], writer=w, reader=R, cut=cut, arm=arm, seed=s, verdict=verdict, n_gen=n_gen, finish=finish,
                n_header=nh, n_body=cut, n_note=n_note, out="")


def test_carry_and_signs():
    S, D = C.SD["dory"]
    q = item(0)
    W = {("q0", S): writer(S, 900), ("q0", D): writer(D, 100, n_gen=300, verdict="correct")}  # D closed before 128
    Cc = {}
    for R in (S, D):
        for s in C.SUFFIX_SEEDS:
            Cc[("q0", S, R, 128, "neutral", s)] = mk_cont(q, S, R, 128, "neutral", s, "wrong", 200)
            Cc[("q0", S, R, 128, "correct", s)] = mk_cont(q, S, R, 128, "correct", s, "correct", 200)
    cells, st = C.item_cells(q, W, Cc, S, D, 128, ("correct", "neutral"))
    assert st == {S: "live", D: "closed_before_cut"}
    # the carried D writer is identical in both arms, every reader and seed
    carried = [cells[(D, R, s, a)] for R in (S, D) for s in C.SUFFIX_SEEDS for a in ("correct", "neutral")]
    assert all(c == carried[0] for c in carried) and carried[0]["carried"] and carried[0]["n_total"] == 300
    assert C.writer_gap(cells, S, D, "neutral", 1024) == 1.0
    assert C.writer_gap(cells, S, D, "correct", 1024) == 0.0
    assert C.primary_contrast(cells, S, D) == 1.0          # correct note closes the gap -> positive
    # sign flips when the correct note hurts the S writer instead
    for k, r in list(Cc.items()):
        Cc[k] = dict(r, verdict="correct" if r["arm"] == "neutral" else "wrong")
    cells, _ = C.item_cells(q, W, Cc, S, D, 128, ("correct", "neutral"))
    assert C.primary_contrast(cells, S, D) == -1.0
    # a missing continuation of a live writer makes the item incomplete (never silently zero)
    del Cc[("q0", S, S, 128, "correct", C.SUFFIX_SEEDS[0])]
    assert C.item_cells(q, W, Cc, S, D, 128, ("correct", "neutral")) == (None, "missing_continuation")


def test_readers_equal_weight():
    S, D = C.SD["tml"]
    q = item(0)
    W = {("q0", S): writer(S, 900), ("q0", D): writer(D, 900)}
    Cc = {}
    for w in (S, D):
        for R in (S, D):
            for s in C.SUFFIX_SEEDS:
                for a in ("correct", "neutral"):
                    ok = (w == D and R == D)         # only D writer x D reader succeeds
                    Cc[("q0", w, R, 128, a, s)] = mk_cont(q, w, R, 128, a, s, "correct" if ok else "wrong", 100)
    cells, _ = C.item_cells(q, W, Cc, S, D, 128, ("correct", "neutral"))
    assert C.writer_gap(cells, S, D, "neutral", 1024) == 0.5   # (1 + 0) / 2 readers
    assert C.primary_contrast(cells, S, D) == 0.0


def test_note_accounting():
    c = dict(n_total=1020, n_note=9, finished=True, verdict="correct")
    assert C.success(c, 1024) == 1.0 and C.success(c, 1024, charge_note=True) == 0.0
    assert C.outcome(c, 1024, True) == "unfinished" and C.outcome(c, 2048, True) == "correct"
    r = mk_cont(item(0), 1, 1, 128, "correct", 15101, "correct", 700, nh=2, n_note=11)
    cc = C.cell_from_cont(r)
    assert cc["n_total"] == 2 + 128 + 700 and cc["n_note"] == 11   # note excluded from n_total
    assert C.success(dict(cc, finished=False), 2048) == 0.0


def test_seeds_and_keys():
    a = C.suffix_seed("q0", 1, 128, 15101)
    assert a == C.suffix_seed("q0", 1, 128, 15101)
    assert a != C.suffix_seed("q0", 4, 128, 15101) and a != C.suffix_seed("q0", 1, 128, 15102)
    assert C.writer_seed("q0") == C.writer_seed("q0") != C.writer_seed("q1")
    k1 = C.key("c", "dory", "q0", writer=1, reader=4, seed=15101, cut=128, arm="correct", budget=1920)
    assert k1 != C.key("c", "dory", "q0", writer=1, reader=4, seed=15101, cut=128, arm="neutral", budget=1920)
    assert k1 != C.key("c", "dory", "q0", writer=1, reader=1, seed=15101, cut=128, arm="correct", budget=1920)


def test_resume_idempotent():
    S, D = C.SD["dory"]
    Q = [item(i, sub20=(i % 5 == 0)) for i in range(6)]
    Wm = {S: {q["qid"]: dict(writer(S, 900), qid=q["qid"]) for q in Q},
          D: {q["qid"]: dict(writer(D, 900 if i else 50), qid=q["qid"]) for i, q in enumerate(Q)}}
    with tempfile.TemporaryDirectory() as td:
        path = f"{td}/c.jsonl"
        G.items, G.cont_path = (lambda which: [dict(q) for q in Q]), (lambda m, R, which: path)
        G.block = lambda Q_, per=0, sub20=False: Q_
        p, jobs, skip = G.cont_jobs("dory", S, "blind", 0, [128, 256], ["correct", "neutral", "sham"], W=Wm)
        # 6 items x 2 arms x 2 writers x 2 seeds at 128, minus the closed D writer of q0; sub20 q0 / q5 add sham and
        # cut 256 (3 arms): q0 S writer only (D closed) and q5 both
        exp = (6 * 2 * 2 * 2 - 2 * 2) + (1 * 2 + 1 * 2 * 2 * 1) + (3 * 2 * 1 + 3 * 2 * 2 * 1)
        assert len(jobs) == exp, (len(jobs), exp)
        assert skip["closed_before_cut"] == 2 + 4   # q0 D writer: 2 main arms + sham@128, 3 arms @256
        assert len({j["k"] for j in jobs}) == len(jobs)
        with open(path, "w") as fh:
            for j in jobs[:7]:
                fh.write(json.dumps(dict(key=j["k"])) + "\n")
            fh.write('{"key": "trunc')            # a torn last line from a killed job is ignored
        _, jobs2, _ = G.cont_jobs("dory", S, "blind", 0, [128, 256], ["correct", "neutral", "sham"], W=Wm)
        assert [j["k"] for j in jobs2] == [j["k"] for j in jobs[7:]]
        # shared sampler seed across arms and readers (common random numbers)
        _, jobsD, _ = G.cont_jobs("dory", D, "blind", 0, [128], ["correct", "neutral"], W=Wm)
        sd = {(j["q"]["qid"], j["w"]["P"], j["cut"], j["s"], j["arm"]): j["seed"] for j in jobs}
        for j in jobsD:
            assert j["seed"] == sd[(j["q"]["qid"], j["w"]["P"], j["cut"], j["s"], j["arm"])]
        for (q_, w_, c_, s_, a_), v in sd.items():
            assert v == sd[(q_, w_, c_, s_, "correct")]      # shared across arms


def test_ledger_orders():
    def row(i, ds, split="blind", rank=None, neutral="m", sub20=False):
        return dict(id=f"o1-{ds}-{i}", dataset=ds, domain="arithmetic" if ds == "svamp" else "logic", stratum=ds,
                    group=f"g{ds}{i}", split=split, rank=i if rank is None else rank, sub20=sub20, sub25=False, kind="natural",
                    prompt_text="p", answer="7", grader={"type": "numeric", "value": 7.0},
                    notes={"correct": "Note: 3 + 4 = 7.", "neutral": neutral}, anchor={"value": "7", "foil": "8"})
    rows = [row(i, "svamp", sub20=i % 5 == 0) for i in range(20)] + [row(i, "bbh_ld") for i in range(10)]
    rows += [row(99, "bbh_ld", split="dev"), row(98, "bbh_ld", neutral=None), dict(row(97, "svamp"), kind="synthetic")]
    with tempfile.TemporaryDirectory() as td:
        p = f"{td}/o1_ledger.jsonl"
        with open(p, "w") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")
        Q = L.natural("blind", [p])
        assert len(Q) == 30 and {q["kind"] for q in Q} == {"svamp"} and Q[0]["gold"] == "7"
        assert sum(q["sub20"] for q in Q) == 4                  # lane B's frozen subset is kept
        rr = L.round_robin(Q, 3)
        assert len(rr) == 6 and [q["stratum"] for q in rr] == ["bbh_ld", "svamp"] * 3
        assert [q["rank"] for q in rr] == [0, 0, 1, 1, 2, 2]
        assert L.round_robin(Q, 10)[:6] == rr       # blocks are nested prefixes
        assert len(L.synthetic("blind", [p])) == 1 and len(L.natural("dev", [p])) == 1


def test_answer_proposal():
    assert not C.has_answer_proposal("Put the final answer in \\boxed{}. Maybe \\boxed{?} or \\boxed{...}")
    assert C.has_answer_proposal("so \\boxed{93}") and C.has_answer_proposal("\\boxed{B}")
    assert C.has_answer_proposal("the answer is 12") and not C.has_answer_proposal("we need the answer as a number")


def test_anchor_in():
    from o4_stats import anchor_in
    assert anchor_in("so she has 1,200 apples", "1200")
    assert anchor_in("x = 12.0 now", "12") and not anchor_in("x = 125", "12") and not anchor_in("3.12", "12")
    assert anchor_in("Thus Tom is taller than Ann.", "Tom is taller than Ann")
    assert not anchor_in("", "12") and not anchor_in("abc", None)


def test_domjoint_weights():
    from o4_stats import DomJoint
    Q = {f"a{i}": dict(dataset="gsm8k", domain="arithmetic", group=f"a{i}") for i in range(10)}
    Q.update({f"b{i}": dict(dataset="svamp", domain="arithmetic", group=f"b{i}") for i in range(2)})
    Q.update({f"c{i}": dict(dataset="reclor", domain="logic", group=f"c{i}") for i in range(4)})
    vals = {u: (1.0 if u.startswith("a") else 0.0 if u.startswith("b") else 0.5) for u in Q}
    J = DomJoint(sorted(Q), Q)
    pt, bs, n, nds = J.stat(vals)
    assert abs(pt - ((1 + 0) / 2 + .5) / 2) < 1e-12 and n == 16 and J.J.b == 10000
    assert np.isfinite(bs).all()


def test_native_formats():
    """Note insertion stays inside the native reasoning block for every model's real tokenizer."""
    from o4_stats import tokenizer
    for m in ("tml", "dory", "ouro"):
        try:
            tok = tokenizer(m)
        except Exception as e:   # tokenizer cache not reachable here
            print(f"  skip native format {m}: {e}")
            continue
        e = lambda t: tok(t, add_special_tokens=False)["input_ids"]
        note = e(C.NOTE_WRAP % "x = 12")
        assert tok.decode(note) == C.NOTE_WRAP % "x = 12", m
        specials = set(tok.all_special_ids)
        assert not (set(note) & specials), m
        end = e({"tml": "<|end_message|>", "dory": "</think>", "ouro": "</think>"}[m])
        assert end[0] not in note, m


def test_stats_end_to_end():
    """Full o4_stats.main on a fake ledger / fake generations: primary sign, subsets, closure carry, outputs."""
    import random
    import o4_stats as T

    class Tok:
        def decode(self, ids, skip_special_tokens=False):
            return " ".join(map(str, ids))
    rng = random.Random(0)
    with tempfile.TemporaryDirectory() as td:
        Q = [dict(item(i, ds=("svamp", "asdiv", "bbh_ld")[i % 3], dom="logic" if i % 3 == 2 else "arithmetic",
                       sub20=i % 5 == 0), kind="svamp", split="blind", stratum=None) for i in range(60)]
        for q in Q:
            q["stratum"] = q["dataset"]
        paths = {}
        T.items = lambda which: [dict(q) for q in Q] if which == "blind" else []
        T.writer_path = lambda m, P, which: paths.setdefault(("w", m, P, which), f"{td}/w_{m}_{P}_{which}.jsonl")
        T.cont_path = lambda m, R, which: paths.setdefault(("c", m, R, which), f"{td}/c_{m}_{R}_{which}.jsonl")
        T.tokenizer = lambda m: Tok()
        T.RES, T.PRIMARY_PARTS, T.VERDICT = f"{td}/res", f"{td}/primary_d.csv", f"{td}/o4.md"
        T.MODELS = ("dory",)
        T.lane_done = lambda tag: False     # lanes "running": status must be interim
        S, D = C.SD["dory"]
        boxed = lambda v: "x</think>\\boxed{%s}" % v
        for P in (S, D):
            with open(T.writer_path("dory", P, "blind"), "w") as fh:
                for i, q in enumerate(Q):
                    nr = 60 if (P == D and i == 1) else 1500          # one D writer closes before the cut
                    fh.write(json.dumps(dict(key=f"w{P}{i}", qid=q["qid"], seed=C.WRITER_SEED, kind="svamp", gold="7",
                                             n_options=None, out=boxed(7), finish="stop", ids=list(range(nr + 20)),
                                             n_header=0, n_reason=nr, n_gen=nr + 20, prompt_ids=[1])) + "\n")
            with open(T.cont_path("dory", P, "blind"), "w") as fh:
                for i, q in enumerate(Q):
                    for w in (S, D):
                        if w == D and i == 1:
                            continue
                        for cut, arm in C.plan(q, (128, 256, 512), ("correct", "neutral", "sham")):
                            for s in C.SUFFIX_SEEDS:
                                # D writer succeeds always; S writer succeeds with the correct note only
                                ok = w == D or arm == "correct" or rng.random() < .1
                                fh.write(json.dumps(dict(qid=q["qid"], writer=w, reader=P, cut=cut, arm=arm, seed=s, kind="svamp",
                                                         gold="7", n_options=None, out=boxed(7 if ok else 9), finish="stop",
                                                         n_header=0, n_body=cut, n_gen=300, n_note=12 if arm != "sham" else 0)) + "\n")
        T.main()
        import csv
        pr = list(csv.DictReader(open(T.PRIMARY_PARTS)))
        assert pr[0]["test"] == "O4-dory" and pr[0]["n"] == "60", pr
        assert .7 < float(pr[0]["estimate"]) <= 1.0 and float(pr[0]["p"]) < .01
        rows = list(csv.DictReader(open(f"{td}/res/contrasts.csv")))
        get = lambda **kw: [r for r in rows if all(r[k] == str(v) for k, v in kw.items())]
        bl = get(split="blind", cut=128, design="all", subset="both_live", budget=1024, note_charged=False,
                 contrast="delta_Gneutral_minus_Gcorrect")
        assert bl and bl[0]["n"] == "59"
        assert get(split="blind", cut=256, design="sub20", subset="all", budget=1024, note_charged=False, contrast="G_sham")[0]["n"] == "12"
        assert os.path.exists(f"{td}/o4.md") and pr[0]["status"] == "interim"


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
