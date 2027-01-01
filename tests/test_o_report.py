"""Lane A report / status tests (CPU): contract matching, Holm over six with p=1 for non-available rows, ambiguity,
aliases, Slurm time parsing and O0 block mapping.
  PYTHONPATH=src .venv/bin/python tests/test_o_report.py
"""
import csv
import os
import sys
import tempfile

sys.path.insert(0, "src")
import o_report as R  # noqa: E402
import o_status as S  # noqa: E402

COLS = "test,model,contrast,measure,n,estimate,lo,hi,p,status,runtime".split(",")


def _write(d, name, rows):
    os.makedirs(f"{d}/primary_parts", exist_ok=True)
    with open(f"{d}/primary_parts/{name}", "w") as fh:
        w = csv.DictWriter(fh, COLS)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def test_primary_holm_and_contract():
    d = tempfile.mkdtemp()
    R.RES = d
    _write(d, "c.csv", [
        dict(test="O3-tml", model="tml", contrast="S_gain_minus_D_gain(correct-neutral)", measure="p_correct@1024", n=100,
             estimate=.05, lo=.01, hi=.09, p=.004, status="available"),
        dict(test="O3-dory", model="dory", contrast="S_gain_minus_D_gain", measure="p_correct@2048", n=100,
             estimate=.05, lo=.01, hi=.09, p=.001, status="available"),          # wrong budget -> mismatch
        dict(test="O3-ouro", model="ouro", contrast="S_gain_minus_D_gain", measure="p_correct@1024", n=50,
             estimate=.2, lo=.1, hi=.3, p=.0001, status="interim (running)")])  # interim -> p=1
    _write(d, "d.csv", [
        dict(test="O4-tml", model="tml", contrast="G(neutral)-G(correct)", measure="p_success@1024 D-writer minus S-writer, readers equal",
             n=80, estimate=-.03, lo=-.05, hi=-.01, p=.01, status="available"),
        dict(test="O4-dory", model="dory", contrast="G_neutral_minus_G_correct", measure="p_success@1024", n=80,
             estimate=.03, lo=.0, hi=.06, p=.04, status="available"),
        dict(test="O4-dory", model="dory", contrast="G_neutral_minus_G_correct", measure="p_success@1024", n=80,
             estimate=.03, lo=.0, hi=.06, p=.04, status="available")])          # duplicate -> ambiguous
    P = {r["test"]: r for r in R.primary_table()}
    assert P["O3-tml"]["p_for_holm"] == .004 and abs(P["O3-tml"]["p_holm"] - .024) < 1e-9  # six tests: .004 x 6
    assert P["O3-dory"]["p_for_holm"] == 1.0 and "mismatch" in P["O3-dory"]["status"]
    assert P["O3-ouro"]["p_for_holm"] == 1.0
    assert P["O4-dory"]["status"].startswith("ambiguous") and P["O4-dory"]["p_for_holm"] == 1.0
    assert P["O4-ouro"]["status"].startswith("unavailable")
    assert abs(P["O4-tml"]["p_holm"] - .05) < 1e-9 and P["O4-tml"]["verdict"].startswith("not supported")
    assert P["O3-tml"]["verdict"].startswith("supported")
    assert len(P) == 6


def test_status_helpers():
    assert S.tdur("1-00:00:00") == 24 and abs(S.tdur("02:55:00") - 2.9167) < 1e-3 and S.tdur("30:00") == .5
    assert S.o0_block_of("o0w_b3_o4") == "b3" and S.o0_block_of("o0c_s20_o1") == "s20"
    assert S.o0_block_of("o0c_b0_o1") == "b0" and S.o0_block_of("o0_pilot_ouro3") == "pilot_ouro3"
    assert S.o0_block_of("o2_x") is None


if __name__ == "__main__":
    fs = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fs:
        f()
        print("ok", f.__name__)
    print(f"[test_o_report] {len(fs)} passed")
