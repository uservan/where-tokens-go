"""O0(a) tests (CPU): N5 grid / integrity checker on synthetic records; frozen order reproduces 400 balanced keys.
  PYTHONPATH=src .venv/bin/python tests/test_o_o0n5.py
"""
import copy
import sys

sys.path.insert(0, "src")
import o0_n5 as T  # noqa: E402


def rec():
    rows = []
    for a in T.ARMS:
        for s in T.ROW_SEEDS:
            rows.append(dict(arm=a, seed=s, correct=True, finished=True, n_suffix=900, wrong=False, capped=False,
                             parse_fail=False, intended=0 if a == "native" else 32, actual=0 if a == "native" else 32,
                             suffix_sha=f"h{s}" if a in ("native", "identity") else f"x{a}{s}"))
    return dict(rows=rows, dtype="torch.float32", packed=True, mid_layer=23, cfg="phase-n5-v1")


def test_grid_ok():
    bad, meta = T.grid_checks([rec(), rec()])
    assert sum(bad.values()) == 0 and meta["dtype"]["torch.float32"] == 2


def test_grid_detects():
    r = rec()
    r["rows"][2]["suffix_sha"] = "other"           # identity != native
    r["rows"][4]["actual"] = 31                      # edit shortfall
    r["rows"][5].update(correct=True, finished=False, capped=True)  # correct but unfinished
    bad, _ = T.grid_checks([r])
    assert bad["identity"] == 1 and bad["edit"] == 1 and bad["consistency"] == 1
    r2 = copy.deepcopy(rec())
    r2["rows"].pop()
    assert T.grid_checks([r2])[0]["arms"] == 1


def test_frozen_order():
    o, n = T.frozen_order("ouro", 400)
    assert len(o) == 400 and len({x["qid"] for x in o}) == 400 and n >= 400
    assert o == T.frozen_order("ouro", 400)[0]


if __name__ == "__main__":
    fs = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fs:
        f()
        print("ok", f.__name__)
    print(f"[test_o_o0n5] {len(fs)} passed")
