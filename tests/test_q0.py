"""CPU tests for Phase Q0 (lane QA): ledger verification, frozen manifest invariants (whole-base heavy subset, unit
counts, no overwrite), join keys. Run: PYTHONPATH=src .venv/bin/python tests/test_q0.py"""
import collections
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import q0_freeze as F  # noqa: E402
import q_common as C  # noqa: E402

HAVE = os.path.exists(C.O1_LEDGER)


def test_verify():
    if not HAVE:
        print("skip: no private ledger")
        return
    v, R = F.verify()
    assert v["ledger_sha_ok"] and v["counts_ok"] and v["all_ok"], v
    assert v["counts"] == F.EXPECT


def test_manifest():
    mp = f"{C.RES}/manifest/q0_manifest.json"
    up = f"{C.MAN}/q0_units.jsonl"
    if not (os.path.exists(mp) and os.path.exists(up)):
        print("skip: manifest not frozen")
        return
    man = json.load(open(mp))
    U = C.load_jsonl(up)
    assert man["o1_ledger_sha"] == C.O1_SHA and man["units_sha"] == C.sha(sorted(u["uid"] for u in U))
    np_ = [u for u in U if u["split"] != "pilot"]
    assert man["n_units_synthetic"] == 2400 and man["n_units_natural"] == 214
    # every synthetic base has both worlds; heavy subset is whole bases, ~25% per stratum, never pilot
    w = collections.defaultdict(set)
    hv = collections.defaultdict(set)
    for u in np_:
        w[u["base"]].add(u["world"])
        hv[u["base"]].add(u["heavy"])
    assert all(len(s) == 1 for s in hv.values())
    assert all(w[u["base"]] == {"A", "B"} for u in np_ if u["synthetic"])
    by = collections.defaultdict(list)
    for u in np_:
        by[u["stratum"]].append(u["heavy"])
    big = {s: sum(v) / len(v) for s, v in by.items() if len(v) >= 100}
    assert all(.1 < x < .4 for x in big.values()), big
    assert man["heavy_sha"] == C.sha(sorted(u["uid"] for u in np_ if u["heavy"]))
    # no overwrite
    before = open(mp).read()
    F.freeze()
    assert open(mp).read() == before


def test_keys():
    assert C.unit_id("q", None) == "q" and C.unit_id("q", "A") == "q" and C.unit_id("q", "B") == "q#B"
    assert C.ids_hash([1, 2, 3]) == C.ids_hash([1, 2, 3]) != C.ids_hash([1, 2, 4])
    assert C.final_interval("dory") == (2, 4) and C.final_interval("ouro") == (3, 4)
    assert C.final_interval("tml", validated=(1, 3, 5)) == (3, 5) and C.final_interval("tml") == (4, 5)


if __name__ == "__main__":
    fs = [v for k, v in list(globals().items()) if k.startswith("test_")]
    for f in fs:
        f()
        print("ok", f.__name__)
    print(f"[test_q0] {len(fs)} tests passed")
