"""CPU tests for Phase Q1 (lane QA): telescoping, token alignment, tie handling, candidate leakage, paired resampling,
resume, length-matched foils, bucketed JS. Run: PYTHONPATH=src .venv/bin/python tests/test_q1.py"""
import json
import math
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import q1_run as R  # noqa: E402
import q1_stats as S  # noqa: E402
import q_common as C  # noqa: E402
from q_stats import Boot, avg_rank, js_bucketed, spearman  # noqa: E402

V = 300


class Tok:
    def decode(self, ids, skip_special_tokens=False):
        return "".join(chr(i) for i in ids)


class FakeEngine:
    """char-level tokenizer; next-token distribution = deterministic function of the preceding ids only."""
    m, hdr, runtime = "fake", [], "fake"

    def __init__(self, seed=0):
        self.seed = seed
        self.tok = Tok()

    def enc(self, t):
        return [min(ord(c), V - 1) for c in t]

    def dec(self, ids):
        return self.tok.decode(ids)

    def prompt_ids(self, text):
        return self.enc("<u>" + text + "<a>")

    def _lp(self, ctx):
        rng = np.random.default_rng(abs(hash((self.seed, tuple(ctx[-6:]), len(ctx)))) % 2 ** 32)
        z = rng.normal(0, 2, V)
        return z - np.log(np.exp(z - z.max()).sum()) - z.max()

    def seq_lp(self, ids, start):
        return [float(self._lp(ids[:i])[ids[i]]) for i in range(start, len(ids))]

    def seq_lp_top(self, ids, start, k=1):
        lp, tops = [], []
        for i in range(start, len(ids)):
            row = self._lp(ids[:i])
            lp.append(float(row[ids[i]]))
            o = np.argsort(-row)[:k]
            tops.append([(int(j), float(row[j])) for j in o])
        return lp, tops


def item():
    from o3_common import norm
    row = dict(id="o1s-test-4-x", kind="synthetic", group="syn-x", split="dev", stratum="test_4", dataset="h2_test_4",
               domain="synthetic", prompt_text="Track the state.", grader={"type": "mc", "n_options": 4},
               anchor=dict(derivation="s1 = 3.\ns2 = 4.", cue="s3 =", value="12", foil="17", terminator=".",
                           downstream="so = 12 + 1 = 13.", next_value="13"),
               cf_anchor=dict(value="17", foil="12"), locked=dict(alternative="19"), family="test", length=4)
    return norm(row), row


def test_telescoping():
    ms = [-1.5, 0.3, -0.2, 2.0, 2.5]
    t = S.trajectory(ms)
    assert abs(sum(t["g"]) - (ms[-1] - ms[0])) < 1e-12 and t["tele_err"] < 1e-12
    assert t["reversals"] == 2 and t["cross_up"] == 2 and t["cross_down"] == 1
    assert abs(t["largest_share"] - 2.2 / sum(abs(x) for x in t["g"])) < 1e-12
    assert S.trajectory([1.0, 1.0, 1.0])["largest_share"] is None      # never divide by a near-zero total
    assert S.first_stable([-1, 1, -1, 2, 3]) == 3 and S.first_stable([1, 2]) == 0 and S.first_stable([1, -1]) is None


def test_alignment_and_leakage():
    E = FakeEngine()
    it, row = item()
    r = R.score_unit(E, it, row, repeat=True)
    pre = r["pre"]
    # first diverging token: "12." vs "17." share " 1" -> divergence at candidate index 2 (" ", "1", then "2"/"7")
    assert pre["div_pos"] == 2, pre["div_pos"]
    assert pre["shared_prefix_maxdiff"] == 0.0               # same context -> identical forced log-probs before d
    d = pre["div"]
    assert d["v_tok"] == ord("2") and d["f_tok"] == ord("7")
    # ranks from the engine distribution agree with the top list
    vseq = E.prompt_ids(it["prompt_text"]) + E.enc(it["prefix"]) + E.enc(it["sep"] + it["cue"])
    row_lp = E._lp(vseq + E.enc(" 1"))
    assert d["v_rank"] == 1 + int((row_lp > row_lp[ord("2")]).sum())
    # candidate leakage: the scored pre context ends at the cue and contains neither candidate
    ctx_text = E.dec(vseq)
    assert ctx_text.endswith("s3 =") and "12" not in ctx_text and "17" not in ctx_text
    assert pre["n_prefix"] == len(vseq)
    # query distribution stored with its tail mass
    assert len(pre["query"]["top"]) <= C.TOPK_STORE and 0 <= pre["query"]["tail"] <= 1
    # repeat of an identical deterministic request -> zero noise
    m = sum(pre["value"]["lp"]) - sum(pre["foil"]["lp"])
    mr = sum(pre["repeat"]["value"]) - sum(pre["repeat"]["foil"])
    assert abs(m - mr) < 1e-12
    # after mention: recall (copy) and next-unseen probes present, next probe scores the downstream value
    assert "mention_recall" in r and "down_recall" in r
    assert "mention_next" in r


def test_ties():
    top = [(1, -1.0), (2, -0.5), (3, -1.0), (4, -2.0)]
    assert R.rank_of(top, 1) == (2, 1)          # one larger, one tie
    assert R.rank_of(top, 2) == (1, 0)
    assert R.rank_of(top, 9) == (None, None)    # censored
    assert list(avg_rank([3, 1, 3, 2])) == [3.5, 1, 3.5, 2]
    assert abs(spearman([1, 2, 2, 3], [1, 2, 2, 3]) - 1) < 1e-12
    assert spearman([1, 1, 1], [1, 2, 3]) is None


def test_lm_foil():
    enc = FakeEngine().enc
    assert R.lm_foil(enc, "12", "17", ".") == (None, "foil_matched")
    s, src = R.lm_foil(enc, "12", "7", ".")
    assert len(enc(" " + s + ".")) == len(enc(" 12.")) and s not in ("12", "7")
    s, src = R.lm_foil(enc, "true", "false", ".")
    assert s is None and src == "none_matched"
    s, src = R.lm_foil(enc, "abc", "de", ".", alternative="xyz")
    assert s == "xyz" and src == "alternative"


def test_js():
    a = [(1, math.log(.5)), (2, math.log(.3)), (3, math.log(.2))]
    assert js_bucketed(a, a)[0] < 1e-12
    b = [(1, math.log(.2)), (2, math.log(.3)), (4, math.log(.5))]
    j1, j2 = js_bucketed(a, b)[0], js_bucketed(b, a)[0]
    assert abs(j1 - j2) < 1e-12 and 0 < j1 <= math.log(2)


def test_paired_resampling():
    bases = [f"b{i}" for i in range(40)]
    strat = {b: ("s1" if i % 2 else "s2") for i, b in enumerate(bases)}
    rng = np.random.default_rng(0)
    x = {b: float(rng.normal()) for b in bases}
    y = {b: x[b] + .5 + float(rng.normal(0, .1)) for b in bases}
    B = Boot(bases, strat, b=2000)
    px, bx, _, _ = B.J.stat(x)
    py, by, _, _ = B.J.stat(y)
    pd, bd, _, _ = B.J.stat({b: y[b] - x[b] for b in bases})
    assert abs(pd - (py - px)) < 1e-9 and np.allclose(bd, by - bx, atol=1e-5)   # one joint draw matrix
    r = B.row(dict(test="d"), {b: y[b] - x[b] for b in bases})
    assert r["lo"] > 0 and r["p"] < .01


def test_resume():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "q1_fake_d1.jsonl")
        k1, k2 = C.key("q1", "dory", 1, "q-a", "A"), C.key("q1", "dory", 1, "q-a", "B")
        assert k1 != k2 and k1 == C.key("q1", "dory", 1, "q-a", "A") and k1 != C.key("q1", "dory", 2, "q-a", "A")
        with open(p, "w") as fh:
            fh.write(json.dumps({"key": k1}) + "\n")
        with open(p[:-6] + ".s1.jsonl", "w") as fh:
            fh.write(json.dumps({"key": k2}) + "\n")
        assert C.done_keys(p) == {k1, k2}
    assert C.in_shard("x", None) and sum(C.in_shard("x", f"{i}/3") for i in range(3)) == 1


def test_unit_metrics():
    E = FakeEngine()
    it, row = item()
    r = R.score_unit(E, it, row, repeat=True)
    rec = dict(r, qid=it["qid"], world="A")
    x = S.unit_metrics(rec)
    assert abs(x["m"] - (x["lc"] - x["lf"])) < 1e-12 and abs(x["share"] - 1 / (1 + math.exp(-x["m"]))) < 1e-12
    assert x["rep_dm"] < 1e-12 and x["m_lm"] == x["m"]      # "12"/"17" are length-matched


if __name__ == "__main__":
    fs = [v for k, v in list(globals().items()) if k.startswith("test_")]
    for f in fs:
        f()
        print("ok", f.__name__)
    print(f"[test_q1] {len(fs)} tests passed")
