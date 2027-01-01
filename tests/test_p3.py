"""Phase P lane PC, P3 CPU tests: dependency graph, exact token spans, matching / calipers, rollback semantics on a
fake per-pass cache, arm bookkeeping with a fake backend, and the statistics path.
  PYTHONPATH=src .venv/bin/python tests/test_p3.py
"""
import copy
import json
import os
import sys
import types

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import torch  # noqa: E402

import p3_graph as G  # noqa: E402

LEDGER = "outputs/phase_o/manifest/o1_ledger.jsonl"


def fake_row(fam="modaff"):
    q = ("A register holds the number 10. The following 4 updates are applied in order:\n"
         "Step 1: replace x by (93 * x + 47) mod 97.\nStep 2: replace x by (77 * x + 94) mod 97.\n"
         "Step 3: replace x by (10 * x + 83) mod 97.\nStep 4: replace x by (5 * x + 60) mod 97.\n"
         "Which number does the register hold at the end?")
    pt = "Answer the following multiple-choice question. Put the letter of your final answer in \\boxed{}.\n\n" + q + \
         "\n\n(A) 1\n(B) 2\n(C) 3\n(D) 4"
    anchor = dict(cue="After step 2, x =", derivation="After step 1, x = 7.", value="51", foil="35", step_index=1,
                  terminator=".", kind="synthetic_midpoint", downstream="After step 3, x = 11.", next_value="11")
    return dict(id="o1s-modaff-4-x", kind="synthetic", family="modaff", length=4, dataset="h2_modaff_4",
                domain="synthetic", stratum="modaff_4", group="syn-x", split="dev", rank=0, hash="00", question=q,
                prompt_text=pt, options=["1", "2", "3", "4"], answer="A", grader=dict(type="mc", n_options=4),
                anchor=anchor, worlds=dict(A=dict(states=["10", "7", "51", "11", "18"], prompt_text=pt, gold="A")),
                locked=dict(alternative="95"), notes={}, exploratory=None, sub10=False, sub20=False, sub25=False)


class CharTok:
    """character-level tokenizer with a 2-char merge for digits pairs (exercises subword spans)."""

    def __call__(self, t, add_special_tokens=False):
        ids, i = [], 0
        while i < len(t):
            if t[i:i + 2].isdigit() and len(t[i:i + 2]) == 2:
                ids.append(1000 + int(t[i:i + 2]))
                i += 2
            else:
                ids.append(ord(t[i]))
                i += 1
        return {"input_ids": ids}

    def decode(self, ids, skip_special_tokens=False):
        return "".join(f"{i - 1000:02d}" if i >= 1000 else chr(i) for i in ids)


def test_graph_fake():
    it = G.item_from_row(fake_row(), "A")
    g = G.graph(it)
    assert g["eligible"], g
    par = {x["name"]: x for x in g["spans"] if x["role"] == "parent"}
    assert par["op"]["text"] == "(77 * x + 94) mod 97" and par["state"]["text"] == "7", par
    er = [x for x in g["spans"] if x["role"] == "earlier_result"]
    assert [x["text"] for x in er] == ["10"], er
    # the operator with the alternative / value strings is an alternative, never a control
    assert all(x["type"] == "operator" for x in g["spans"] if x["role"] == "same_type")
    tok = CharTok()
    enc = lambda t: tok(t)["input_ids"]  # noqa: E731
    pre = "<u>"
    B = G.build("dory", tok, it, [], lambda t: enc(pre + t + "</u>"), enc)
    assert G.map_tokens(tok, it, g, B) is None
    for x in g["spans"]:
        s = tok.decode([B["ids"][t] for t in x["tok"]])
        assert x["text"] in s and len(s) <= len(x["text"]) + 2, (x, s)
        assert x["rec"] == len(B["ids"]) - 1 - x["tok"][-1]
    assert max(par["state"]["tok"]) < len(B["ids"]) - 1
    # matching without salience calipers: operator component has 3 same-type candidates, state has 1
    sets, diag = G.match(g, {}, it["uid"])
    assert len(sets) == 1 and len(sets[0]) == 2, (sets, diag)
    # calipers: an impossible ntok caliper removes candidates of different size
    for x in g["spans"]:
        x["sal"] = 0.1
    cal = G.calibrate([g])
    assert "operator" in cal and "state" in cal
    sets2, _ = G.match(g, {"state": dict(ntok=0, rec=0.0, sal=None)}, it["uid"])
    assert len(sets2) == 0


def test_tok_range():
    ends = [1, 3, 6, 7]   # tokens: [0,1) [1,3) [3,6) [6,7)
    assert G.tok_range(ends, 2, 4) == [1, 2]
    assert G.tok_range(ends, 0, 1) == [0]
    assert G.tok_range(ends, 6, 7, off=10) == [13]


def test_ledger_all_families():
    if not os.path.exists(LEDGER):
        print("  (ledger absent, skipped)")
        return
    import collections
    c = collections.Counter()
    for l in open(LEDGER):
        r = json.loads(l)
        for w in (("A", "B") if r["kind"] == "synthetic" else ("A",)):
            it = G.item_from_row(r, w)
            g = G.graph(it)
            c[(r["kind"], g["eligible"])] += 1
            if g["eligible"] and r["kind"] == "synthetic":
                par = [x for x in g["spans"] if x["role"] == "parent"]
                assert {x["type"] for x in par} == {"state", "operator"}, (it["uid"], par)
                for x in g["spans"]:
                    src = it["prompt_text"] if x["seg"] == "prompt" else it["prefix"]
                    assert src[x["a"]:x["b"]] == x["text"], x
    assert c[("synthetic", False)] == 0, c
    assert c[("natural", True)] > 100, c


class FakeCache:
    """per-pass cache with the Dory layout (cache.layers[i].keys/values), 1 head, d=2."""

    def __init__(self, m, P, T, seed=0):
        import jkl_arch as A
        g = torch.Generator().manual_seed(seed)
        self.layers = [types.SimpleNamespace(keys=torch.randn(1, 1, T, 2, generator=g, dtype=torch.float64),
                                             values=torch.randn(1, 1, T, 2, generator=g, dtype=torch.float64))
                       for _ in range(A.n_cache_layers(m, P))]


def fake_kv(m="dory"):
    import p3_kv
    K = p3_kv.KV.__new__(p3_kv.KV)
    K.m, K.S, K.D = m, 1, 4
    K.core = p3_kv.core(m)
    return K


def test_rollback_semantics():
    import jkl_arch as A
    import p0_backend as PB
    import p3_kv as Q
    m = "dory"
    core = Q.core(m)
    c0 = FakeCache(m, 4, 10)
    c = copy.deepcopy(c0)
    nw = PB.edit_kv(c, c0, m, Q.ops_rollback(m, 4, [2, 5], kv="k"), 10)
    assert nw == len(core) * 3 * 2
    for lay in core:
        K1 = A.pass_kv(c, m, lay, 1)[0]
        assert torch.equal(K1, A.pass_kv(c0, m, lay, 1)[0])
        for p in (2, 3, 4):
            Kp, Vp = A.pass_kv(c, m, lay, p)
            K0, V0 = A.pass_kv(c0, m, lay, p)
            assert torch.equal(Kp[..., [2, 5], :], K1[..., [2, 5], :])
            other = [i for i in range(10) if i not in (2, 5)]
            assert torch.equal(Kp[..., other, :], K0[..., other, :])
            assert torch.equal(Vp, V0)  # V untouched in K-only
    for i in range(36):
        if i not in core:
            assert torch.equal(c.layers[i].keys, c0.layers[i].keys)
    c2 = copy.deepcopy(c0)
    PB.edit_kv(c2, c0, m, Q.ops_identity(m, 4, [1, 2, 3]), 10)
    assert all(torch.equal(a.keys, b.keys) and torch.equal(a.values, b.values) for a, b in zip(c2.layers, c0.layers))
    c4 = FakeCache(m, 4, 6)   # sliding: cache holds the last 6 of 10 positions
    assert PB.edit_kv(c4, copy.deepcopy(c4), m, Q.ops_rollback(m, 4, [2, 5]), 10) == len(core) * 3
    d = FakeCache(m, 4, 10, seed=1)
    c5 = copy.deepcopy(c0)
    PB.edit_kv(c5, d, m, Q.ops_donor(m, 4, [3]), 10)
    lay = core[0]
    for p in (1, 2, 3, 4):
        assert torch.equal(A.pass_kv(c5, m, lay, p)[0][..., 3, :], A.pass_kv(d, m, lay, p)[0][..., 3, :])
        assert torch.equal(A.pass_kv(c5, m, lay, p)[0][..., 4, :], A.pass_kv(c0, m, lay, p)[0][..., 4, :])
    c3 = copy.deepcopy(c0)   # single pass swap p <- p-1 reads the immutable donor
    PB.edit_kv(c3, c0, m, Q.ops_single(m, 4, 4, 3, [4]), 10)
    assert torch.equal(A.pass_kv(c3, m, lay, 4)[0][..., 4, :], A.pass_kv(c0, m, lay, 3)[0][..., 4, :])
    sal = Q.salience(c0, m, 10, [0, 3], 4)
    assert len(sal) == 2 and all(s > 0 for s in sal)
    c6 = copy.deepcopy(c0)
    PB.edit_kv(c6, c0, m, Q.ops_rollback(m, 4, [3]), 10)
    assert Q.salience(c6, m, 10, [3], 4)[0] == 0.0
    assert Q.fingerprint(c6, m, 4, [0, 1], 10) == Q.fingerprint(c0, m, 4, [0, 1], 10)


def test_unit_arms_fake():
    """unit_arms with a fake scorer whose margin = sum of pass-4 K at the parent slots (so rollback moves it)."""
    import p0_backend as PB
    import p3_run as R
    import jkl_arch as A
    it = G.item_from_row(fake_row(), "A")
    g = G.graph(it)
    tok = CharTok()
    enc = lambda t: tok(t)["input_ids"]  # noqa: E731
    B = G.build("dory", tok, it, [], lambda t: enc("<u>" + t + "</u>"), enc)
    assert G.map_tokens(tok, it, g, B) is None
    K = fake_kv()
    n = len(B["ids"]) - 1
    pre = PB.Prefix(B["ids"], 4, FakeCache("dory", 4, n), n, B["ids"][-1])
    par = [x for x in g["spans"] if x["role"] == "parent"]

    def edited(pre_, ops, donor=None):
        c = copy.deepcopy(pre_.cache)
        if ops:
            PB.edit_kv(c, pre_.cache if donor is None else donor.cache, "dory", ops, pre_.n)
        return c

    def score(pre_, c, cands):
        v = sum(float(A.pass_kv(c, "dory", l, 4)[0][..., x["tok"], :].sum()) for l in K.core for x in par)
        return [[v], [0.0]], torch.log_softmax(torch.tensor([v, 0.0]), 0)
    K.edited, K.score = edited, score
    R.salience_all(K, g, pre, 4)
    assert all("sal" in x for x in g["spans"])
    arms, sets, diag, cf = R.unit_arms(K, it, g, B, pre, {}, 4)
    assert arms["identity"]["margin"] == arms["native_D"]["margin"] and arms["identity"]["js"] == 0.0
    assert arms["rel_KV"]["margin"] != arms["native_D"]["margin"]
    assert arms["rel_V"]["margin"] == arms["native_D"]["margin"]   # fake score reads K only
    assert arms["ctl0_KV"]["margin"] == arms["native_D"]["margin"]  # controls are disjoint from parents
    assert "neg_instr_KV" in arms and "relc_state_KV" in arms and "ctlc0_op_KV" in arms
    assert len(sets) == 1
    # counterfactual donor with an aligned copy of itself: state donor changes K at the parent -> margin moves
    dpre = PB.Prefix(B["ids"], 4, FakeCache("dory", 4, n, seed=7), n, B["ids"][-1])
    arms2, _, _, cf2 = R.unit_arms(K, it, g, B, pre, {}, 4, donor=(dpre, g, B))
    assert cf2["aligned"] and cf2["same_op_text"] and "cf_state" in arms2 and "cf_op" in arms2 and "cf_ctl0" in arms2
    assert arms2["cf_ctl0"]["margin"] == arms2["native_D"]["margin"]


def test_stats_primary():
    import p3_stats as S
    recs = []
    for f in ("bool", "modaff"):
        for b in range(12):
            for w in ("A", "B"):
                base = f"{f}{b}"
                rel = -1.0 - 0.1 * b
                arms = dict(native_D=dict(margin=2.0), rel_KV=dict(margin=2.0 + rel), rel_K=dict(margin=2.0),
                            rel_V=dict(margin=2.0), ctl0_KV=dict(margin=1.9), ctl1_KV=dict(margin=2.1),
                            ctl0_K=dict(margin=2.0), ctl0_V=dict(margin=2.0), ctl1_K=dict(margin=2.0), ctl1_V=dict(margin=2.0))
                recs.append(dict(eligible=True, uid=f"{base}#{w}", base=base, world=w, split="blind", stratum=f"{f}_4",
                                 kind="synthetic", model="dory", n_sets=2, arms=arms))
    rows = S.primary_rows(recs, "dory", b=500)
    r = [x for x in rows if x["contrast"] == "control_minus_relevant_KV"][0]
    assert r["n"] == 24 and abs(r["estimate"] - (2.0 - (2.0 - 1.0 - 0.55))) < 1e-6, r
    assert r["p"] < 0.05


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
