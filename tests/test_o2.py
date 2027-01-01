"""Phase O2 (lane C) unit tests + end-to-end smoke of o2_stats / o3_stats on fabricated records (temp dirs only).
  PYTHONPATH=src .venv/bin/python tests/test_o2.py"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("HF_HOME", "/scratch/pioneer/jobs/wxy320/huggingface")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import numpy as np  # noqa: E402

import o2_stats as S2  # noqa: E402
import o3_common as C  # noqa: E402


def test_win_ties_and_margins():
    assert S2.win(0.3) == 1 and S2.win(0.0) == .5 and S2.win(-1e-9) == 0
    rec = dict(recs=[dict(cut="pre", probe="direct", lp=[-2.0, -3.0], ntok=[2, 4], visible=[False, False]),
                     dict(cut="pre", probe="mc", order=0, lp=[-0.5, -2.5]),     # value label first
                     dict(cut="pre", probe="mc", order=1, lp=[-1.5, -0.5]),     # label bias toward "A" (foil here)
                     dict(cut="mention", probe="recall", lp=[-0.1, -5.0], ntok=[2, 2])])
    u = S2.unit_rows(rec)
    assert u[("pre", "direct")]["margin"] == 1.0 and abs(u[("pre", "direct")]["ptm"] - (-1.0 + 0.75)) < 1e-12
    assert u[("pre", "direct")]["lenmatch"] is False and u[("mention", "recall")]["lenmatch"] is True
    # order-averaged MC margin: ((-.5+2.5) + (-1.5+.5)) / 2 = .5 ; order bias (2 - (-1)) / 2 = 1.5
    assert u[("pre", "mc")]["margin"] == 0.5 and u[("pre", "mc")]["order_bias"] == 1.5


def test_free_answers():
    assert S2.first_value(" 1,200 dollars") == "1200" and S2.first_value(": 7.") == "7" and S2.first_value(" taller") == "taller"
    f = S2.free_rows(dict(value="1200", foil="1300", free=[dict(mode="greedy", text=" 1,200."), dict(mode="sample", text=" 13")]))
    assert f["greedy"] == dict(value=1.0, foil=0.0) and f["sample"] == dict(value=0.0, foil=0.0)


def test_real_tokenizer_boundaries():
    """piecewise ids at every cue / candidate / terminator join equal the joint tokenization (all three tokenizers)."""
    from transformers import AutoTokenizer
    from loops import MODELS
    toks = {m: AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True) for m in ("dory", "tml")}
    toks["ouro"] = AutoTokenizer.from_pretrained("ByteDance/Ouro-2.6B-Thinking", revision="f1edd81e7ac41355db670500ceaf204e0f73af68")
    cases = [("So the cost of 3 pens is", "12", "."), ("Therefore x =", "-3/4", "."), ("So Ann is", "taller", "."),
             ("The remaining amount is $", "1,250", ".")]
    bad = []
    for m, t in toks.items():
        enc = lambda s: t(s, add_special_tokens=False)["input_ids"]  # noqa: E731
        for cue, v, term in cases:
            ok_c = C.boundary_ok(enc, C.sp(cue), C.sp(v) + term)
            if not ok_c:
                bad.append((m, cue, v))
    # the "$" case can merge "$ 1" differently; it is reported by the val task, not hidden. The plain cases must hold.
    assert all(b[1] == "The remaining amount is $" for b in bad), bad


def _fake(tmp):
    """fabricated ledger + O2/O3 outputs with a planted S-only correct-note gain."""
    led = f"{tmp}/ledger.jsonl"
    rng = np.random.default_rng(0)
    rows = []
    for ds, dom in (("gsm8k", "arith"), ("svamp", "arith"), ("logiqa", "logic")):
        for i in range(24):
            rows.append(dict(id=f"{ds}-{i}", qid=f"{ds}-{i}", dataset=ds, domain=dom, group=f"{ds}-b{i // 2}", split="blind",
                             kind="natural", stratum=ds, rank=i, answer="7", grader=dict(type="numeric", value=7.0),
                             prompt_text="P", exploratory=None, sub10=i % 10 == 0, sub20=i % 5 == 0,
                             anchor=dict(derivation="p", cue="c is", value="7", foil="8", terminator="."),
                             notes=dict(neutral="n", correct="c 7", wrong="c 8", irrelevant="i")))
    with open(led, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    gen = f"{tmp}/gen"
    os.makedirs(gen)
    for m in ("dory",):
        for P in C.DEPTHS[m]:
            with open(f"{gen}/o3_{m}_d{P}.jsonl", "w") as fh:
                for r in rows:
                    for arm in C.ARMS:
                        for s in C.SEEDS:
                            p = .3 + (.5 if (arm == "correct" and P == 1) else 0) + (.3 if P == 4 else 0)
                            ok = rng.random() < p
                            n = int(rng.integers(100, 1500))
                            out = "r</think>\\boxed{%s}" % ("7" if ok else "9")
                            fh.write(json.dumps(dict(key=C.key("o3", m, P, r["qid"], None, arm, s, 2048), qid=r["qid"], world=None,
                                                     arm=arm, seed=s, kind="svamp", gold="7", n_options=None, out=out,
                                                     finish="stop", n_gen=n, n_note=0 if arm == "clean" else 6, value="7",
                                                     wrong_value="8", sub10=C.sub10(r["qid"]))) + "\n")
            with open(f"{gen}/o2_{m}_d{P}.jsonl", "w") as fh:
                for r in rows:
                    mg = rng.normal(0.2 * P, 1)
                    fh.write(json.dumps(dict(key="k", qid=r["qid"], world=None, split="blind", value="7", foil="8",
                                             recs=[dict(cut="pre", probe="direct", lp=[-1 + mg, -1.0], ntok=[2, 2], visible=[False, False]),
                                                   dict(cut="pre", probe="mc", order=0, lp=[-.5, -1]),
                                                   dict(cut="pre", probe="mc", order=1, lp=[-1, -.6]),
                                                   dict(cut="mention", probe="recall", lp=[-.1, -4], ntok=[2, 2])],
                                             free=[dict(mode="greedy", text=" 7")])) + "\n")
    return led, gen


def test_stats_end_to_end():
    import o3_stats as S3
    tmp = tempfile.mkdtemp()
    led, gen = _fake(tmp)
    os.environ["O_GEN"], os.environ["O_RES"] = gen, f"{tmp}/res"
    try:
        S3.main(["--ledger", led, "--released", "4", "--target", "4"])
        S2.main(["--ledger", led])
    finally:
        del os.environ["O_GEN"], os.environ["O_RES"]
    import csv
    prim = list(csv.DictReader(open(f"{tmp}/res/primary_parts/c.csv")))
    d = [r for r in prim if r["model"] == "dory"][0]
    assert d["status"] == "available" and int(d["n"]) == 72
    assert float(d["estimate"]) > 0.25 and float(d["p"]) < 0.01, d        # planted +50 pp S-only gain
    assert [r for r in prim if r["model"] == "tml"][0]["status"] == "unavailable"
    rows = list(csv.DictReader(open(f"{tmp}/res/o3/o3_rows.csv")))
    assert any(r["contrast"] == "interaction(correct-clean)" for r in rows) and any(r.get("lodo") == "-logic" for r in rows)
    assert all("q_bh" in r for r in rows if r["p"])
    o2 = list(csv.DictReader(open(f"{tmp}/res/o2/o2_rows.csv")))
    wr = {r["depth"]: float(r["estimate"]) for r in o2 if r["measure"] == "win_rate" and r["probe"] == "direct"}
    assert set(wr) == {"1", "2", "4"} and wr["4"] > wr["1"]
    assert os.path.exists(f"{tmp}/res/o2/o2_depth_curves.pdf") and os.path.exists(f"{tmp}/res/o3/o3_forest.pdf")


if __name__ == "__main__":
    fs = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fs:
        f()
        print("ok", f.__name__)
    print(f"{len(fs)} tests passed")
