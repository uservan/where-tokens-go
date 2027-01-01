"""Lane RB R5 tests: P4 per-pass parent vs control, dependence sign, reachable depths, anti-join / duplicate prevention.
  PYTHONPATH=src .venv/bin/python tests/test_r5.py
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, "src")
import rb_common as RB  # noqa: E402
import r5_stats as S5  # noqa: E402
import r5_run as R5  # noqa: E402


def unit(kind, base):
    return dict(kind=kind, kdp={"3": [None, base, base / 2], "4": [None, base * 3, base]},
                vdp={"3": [None, base, base]}, kd1={}, vd1={}, attn_mean=[.1, .2 * base, .3],
                disp_loop=[None, base, base / 4], causal={"swap_2": dict(dm=-base, js=.01), "swap_3": dict(dm=-base / 2, js=.0)})


def test_p4_pass():
    rec = dict(units=[unit("parent", 1.0), unit("parent", 3.0), unit("control", 1.0), unit("quartile", 9.0)])
    x = S5.p4_item_pass(rec, 1)
    assert abs(x["kdp_par"] - 4.0) < 1e-12        # mean over layers (1,3)->2 and (3,9)->6 -> mean 4
    assert abs(x["kdp_ctl"] - 2.0) < 1e-12 and abs(x["kdp_diff"] - 2.0) < 1e-12
    assert abs(x["swap_dm_diff"] - (-2.0 + 1.0)) < 1e-12
    y = S5.p4_item_pass(rec, 2)
    assert abs(y["swap_dm_par"] - (-1.0)) < 1e-12 and "kd1_par" not in y   # quartile units never enter


def test_dep_sign():
    d = S5.dep_value(1.0, 0.2, [0.9, 0.7])      # parents capped hurt more than controls -> positive dependence
    assert abs(d["dep"] - 0.6) < 1e-12 and abs(d["rel_minus_native"] + 0.8) < 1e-12 and abs(d["ctl_minus_native"] + 0.2) < 1e-12
    assert S5.dep_value(1.0, None, [1.0]) == {} and S5.dep_value(1.0, 0.5, [None]) == {}


def test_depths():
    ok = lambda m, r: (m, r) in {("ouro", 3), ("ouro", 4), ("dory", 4)}  # noqa: E731  (P0 grid: no Dory 2 / Ouro 2)
    assert R5.wanted_depths("ouro", ok) == [3]
    assert R5.wanted_depths("dory", ok) == []          # never invents Dory 3; Dory 2 has no P0 verdict
    assert R5.wanted_depths("tml", ok) == []
    assert set(R5.blocked_depths("ouro", ok)) == {2} and set(R5.blocked_depths("dory", ok)) == {2}
    assert R5.prev_depth("dory", 4) == 2 and R5.prev_depth("ouro", 3) == 2 and R5.prev_depth("ouro", 1) is None


def test_antijoin_and_dedup():
    import q3_core as C
    d = tempfile.mkdtemp()
    RB.OUT = R5.OUT = d
    C.OUT = os.path.join(d, "q3")
    its = [dict(qid=f"q{i}", world="A") for i in range(3)]
    p3 = {(it["qid"], "A"): dict(key=f"k{i}") for i, it in enumerate(its)}
    todo, cnt = R5.antijoin("ouro", "dev", its, p3, [3])
    assert cnt == dict(wanted=3, covered_q3=0, done_here=0, missing=3) and len(todo) == 3
    # one done here -> skipped; a Q3 spans row only ever covers the final interval (4,3), never (3,2)
    C.append(R5.out_path("ouro", "dev"), dict(key=R5.key("ouro", "q0", "A", 3, "k0"), ok=True))
    C.append(f"{C.OUT}/spans_ouro_dev.jsonl", dict(key="x", qid="q1", world="A", b=4, a=3, ok=True))
    todo, cnt = R5.antijoin("ouro", "dev", its, p3, [3])
    assert cnt["done_here"] == 1 and cnt["missing"] == 2 and cnt["covered_q3"] == 0
    # keys differ by depth and P3 record (no duplicate shards across cells)
    assert R5.key("ouro", "q0", "A", 3, "k0") != R5.key("ouro", "q0", "A", 2, "k0") != R5.key("ouro", "q0", "A", 3, "k1")


def test_dependence_rows_join():
    import q3_core as C
    d = tempfile.mkdtemp()
    RB.OUT = d
    C.OUT = os.path.join(d, "q3")
    C.append(f"{C.OUT}/spans_ouro_blind.jsonl", dict(key="a", qid="q", world="A", base="b", stratum="s", b=4, a=3, ok=True,
                                                     valid=True, native=1.0, dep_kv=0.5, ctl_kv=[dict(m=0.9), dict(m=0.7)]))
    C.append(f"{d}/r5_spans_ouro_blind.jsonl", dict(key="c", qid="q", world="A", base="b", stratum="s", r=3, a=2, ok=True,
                                                    valid=True, native=1.0, dep_kv=0.6, dep1_kv=0.1,
                                                    ctl_kv=[dict(m=0.8, m1=0.5)]))
    rows = S5.dependence_rows("ouro", "blind")
    cells = {(x["r"], x["k"]): x["dep"] for x in rows}
    assert abs(cells[(4, 3)] - 0.3) < 1e-12 and abs(cells[(3, 2)] - 0.2) < 1e-12 and abs(cells[(3, 1)] - 0.4) < 1e-12


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            print("ok", k)
