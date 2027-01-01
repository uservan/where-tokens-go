"""O0 tests (CPU): frozen top-up manifest, key reconstruction, block balance, refusal of reader-before-writer, seed and
prefix identity with the N2 records, resume idempotence. Run in the Ouro env (tokenizer + n2 modules):
  PYTHONPATH=src /scratch/pioneer/jobs/wxy320/envs/ouro/bin/python tests/test_o_o0.py
"""
import collections
import os
import sys
import types

sys.path.insert(0, "src")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import o0_common as C0  # noqa: E402
from n2_common import items  # noqa: E402

MAN = C0.load_manifest()


def test_manifest_partition():
    B = [q for q in items("nat") if q["split"] == "blind"]
    assert len(B) == 650
    blk = MAN["blocks"]
    new = [x for k in ("b1", "b2", "b3", "b4") for x in blk[k]]
    allm = blk["b0"] + new
    assert len(allm) == len(set(allm)) == 518 == MAN["n_missing"]
    assert not set(allm) & set(MAN["initial_complete"])
    assert set(allm) | set(MAN["initial_complete"]) == {q["qid"] for q in B}
    assert len(blk["s20"]) == sum(q["sub20"] for q in B)


def test_blocks_balanced():
    ds = {q["qid"]: q["dataset"] for q in items("nat")}
    for k, cap in (("b1", 10), ("b2", 15)):
        c = collections.Counter(ds[x] for x in MAN["blocks"][k])
        assert len(c) == 8 and max(c.values()) <= cap, (k, c)


def test_make_blocks_synthetic():
    qs = [dict(qid=f"q{d}{i}", dataset=f"d{d}", sub20=i % 5 == 0) for d in range(3) for i in range(30)]
    W = {1: {"q00": dict(n_reason=10, n_header=0)}, 4: {"q00": dict(n_reason=900, n_header=0)}}
    b = C0.make_blocks(qs, W, set())
    assert b["b0"] == ["q00"]
    assert len(b["b1"]) == 30 and len(b["b2"]) == 45 and sum(len(b[f"b{i}"]) for i in range(5)) == 90
    # a closed S writer needs no continuation; the live D writer needs 4
    ks, u = C0.expected_keys("q00", W)
    assert u == 0 and len(ks) == 2 + 4


def _args(**kw):
    d = dict(task="w", depth=1, block="b1", set="nat", writers="")
    d.update(kw)
    return types.SimpleNamespace(**d)


def _tok():
    from transformers import AutoTokenizer
    from ouro_hf import REPO, REVISION
    return AutoTokenizer.from_pretrained(REPO, revision=REVISION)


def test_planner_against_n2():
    import o0_ouro
    from ouro_hf import prompt_ids
    tok = _tok()
    enc = lambda t: tok(t, add_special_tokens=False)["input_ids"]
    dec = lambda ids: tok.decode(ids, skip_special_tokens=False)
    think = enc("<think>\n")
    pi = lambda t: prompt_ids(tok, t)
    # reader before writer is refused (block b1 has no writers yet)
    _, jobs, rc = o0_ouro.plan_jobs(_args(task="c", depth=1, block="b1"), enc, dec, think, pi)
    if not all(q in C0.writers_union(1) and q in C0.writers_union(4) for q in MAN["blocks"]["b1"]):
        assert jobs is None and rc == 4
    # b0: every pending key is W4 x R1; nothing present in N2 is planned again
    _, jobs, rc = o0_ouro.plan_jobs(_args(task="c", depth=1, block="b0"), enc, dec, think, pi)
    n2keys = C0.keys_in(C0.cpath(C0.N2GEN, 1))
    o0keys = C0.keys_in(C0.cpath(C0.GEN0, 1))
    assert rc == 0 and not {j["k"] for j in jobs} & n2keys
    assert len(jobs) + len(o0keys & set(_b0_expected())) == 60
    assert all(j["w"]["P"] == 4 for j in jobs)
    # identity with N2: replanning existing N2 rows (skip=False) reproduces their sampler seeds and prefix lengths
    _, alljobs, _ = o0_ouro.plan_jobs(_args(task="c", depth=1, block="b0"), enc, dec, think, pi, skip=False)
    recs = {r["key"]: r for r in C0.conts_union(1).values() if r["src"] == "n2"}
    hit = [j for j in alljobs if j["k"] in recs]
    assert len(hit) >= 50
    for j in hit:
        r = recs[j["k"]]
        assert r["sampler_seed"] == j["seed"] and r["n_prefix"] == len(j["prompt"]), r["key"]
    _, wj, _ = o0_ouro.plan_jobs(_args(task="w", depth=4, block="b0"), enc, dec, think, pi, skip=False)
    wrec = C0.writers_union(4)
    for j in wj[:30]:
        r = wrec[j["q"]["qid"]]
        assert r["key"] == j["k"] and r["sampler_seed"] == j["seed"] and r["prompt_ids"] == j["prompt"]
    # resume idempotence: writers for b0 already exist, so nothing is planned
    _, wj2, _ = o0_ouro.plan_jobs(_args(task="w", depth=4, block="b0"), enc, dec, think, pi)
    assert wj2 == []


def _b0_expected():
    W = {P: C0.writers_union(P) for P in (1, 4)}
    out = []
    for q in MAN["blocks"]["b0"]:
        ks, _ = C0.expected_keys(q, W)
        out += ks
    return out


if __name__ == "__main__":
    fs = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fs:
        f()
        print("ok", f.__name__)
    print(f"[test_o_o0] {len(fs)} passed")
