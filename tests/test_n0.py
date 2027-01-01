"""Phase N lane A tests (CPU): label remapping, ties, failure cost, grouped bootstrap, resume dedup, Holm with
unavailable tests, exact primary-row selection and gate handling in n_report.
  PYTHONPATH=src .venv/bin/python tests/test_n0.py
"""
import csv
import json
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from i_boot import Joint, holm  # noqa: E402
from n0_lib import combine, domain_weight, fp_cost, holm_with_unavailable, kappa, loo_rows, per_ds, remap_label, unique_keys  # noqa: E402


def test_label_remap():
    perm = [2, 0, 3, 1]  # displayed A shows canonical C, ...
    assert remap_label("A", perm) == "C"
    assert remap_label("b", perm) == "A"
    assert remap_label("D", perm) == "B"
    assert remap_label("E", perm) is None  # out of range -> invalid, never correct
    assert remap_label(None, perm) is None
    assert remap_label("AB", perm) is None


def test_ties():
    from m0_lib import rankdata_avg, spearman_tie
    r = rankdata_avg(np.array([1.0, 2.0, 2.0, 3.0]))
    assert np.allclose(r, [1, 2.5, 2.5, 4])
    x = np.arange(30, dtype=float)
    y = np.r_[np.zeros(15), np.ones(15)]  # heavy ties
    s = spearman_tie(x, y)
    assert s is not None and 0.8 < s < 0.9
    c = spearman_tie(x, np.ones(30))  # constant -> missing, not 0
    assert c is None or (isinstance(c, float) and np.isnan(c))


def test_failure_cost():
    assert fp_cost(True, True, 300, 2048) == 300
    assert fp_cost(False, True, 300, 2048) == 2048  # wrong is charged the cap
    assert fp_cost(True, False, 300, 2048) == 2048  # unfinished
    assert fp_cost(True, True, 3000, 2048) == 2048  # over the cap
    import jkl_stats_l1 as L
    o, t = L.outcome_at_budget(dict(n_header=2, cut=512, n_gen=400, finish="stop", pred="B"), "B", 1024)
    assert (o, t) == ("correct", 914)
    o, t = L.outcome_at_budget(dict(n_header=2, cut=512, n_gen=600, finish="stop", pred="B"), "B", 1024)
    assert (o, t) == ("unfinished", 4608)
    o, t = L.outcome_at_budget(dict(n_header=2, cut=512, n_gen=100, finish="stop", pred="A"), "B", 1024)
    assert (o, t) == ("wrong", 4608)
    o, t = L.outcome_at_budget(dict(natural=True, n_total=300, pred="B", finish="stop"), "B", 1024)
    assert (o, t) == ("correct", 300)


def test_grouped_bootstrap():
    units = [f"u{i}" for i in range(40)]
    ds = {u: ("a" if i < 20 else "b") for i, u in enumerate(units)}
    cl = {u: (ds[u], i // 4) for i, u in enumerate(units)}  # clusters of 4 within dataset
    J = Joint(units, ds.get, cl.get, b=2000)
    for i in range(0, 40, 4):  # members of a cluster always share their resampling weight
        cols = [J.ix[f"u{j}"] for j in range(i, i + 4)]
        assert all(np.array_equal(J.W[:, cols[0]], J.W[:, c]) for c in cols[1:])
    # per-dataset weights sum to the number of clusters drawn (5 clusters x 4 members = 20)
    assert np.allclose(J.W[:, :20].sum(1), 20)
    vals = {u: (1.0 if ds[u] == "a" else 3.0) for u in units}
    pt, bs, n, nds = J.stat(vals)
    assert abs(pt - 2.0) < 1e-12 and n == 40
    per = per_ds(J, vals)
    p2, b2, _, _ = combine(per)
    assert abs(p2 - pt) < 1e-12 and np.allclose(b2, bs)
    # LODO and domain weighting
    rows = loo_rows(J, vals, dict(t=1))
    lodo = {r["left_out"]: r["estimate"] for r in rows if r["view"] == "LODO"}
    assert lodo == {"a": 3.0, "b": 1.0}
    w = domain_weight(["arlsat", "reclor", "gsm8k"])
    assert abs(w["gsm8k"] - 0.5) < 1e-12 and abs(w["arlsat"] - 0.25) < 1e-12


def test_resume_dedup():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.jsonl")
        with open(p, "w") as fh:
            fh.write(json.dumps({"key": "a"}) + "\n" + json.dumps({"key": "b"}) + "\n" + json.dumps({"key": "a"}) + "\n")
            fh.write('{"key": "c", "partial')  # walltime-killed partial line is ignored
        assert unique_keys(p) == {"a", "b"}
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
        import n_status
        assert n_status.nkeys(p) == 2


def test_holm_unavailable():
    rows = [dict(p=0.01, status="available"), dict(p=0.001, status="diagnostic"), dict(p=None, status="unavailable"),
            dict(p=0.02, status="interim"), dict(p=0.03, status="available"), dict(p=0.2, status="available")]
    adj = holm_with_unavailable(rows)
    assert np.allclose(adj, holm([0.01, 1, 1, 1, 0.03, 0.2]))
    assert abs(adj[0] - 0.06) < 1e-12 and adj[1] == 1.0
    assert kappa([True, False, True], [True, False, True]) == 1.0


def test_report_primary_selection():
    """exact (test, measure) selection; ambiguous rows; gate failure keeps N5 diagnostic; N2 needs no gate."""
    import n_report as R
    with tempfile.TemporaryDirectory() as d:
        old = R.RESN
        R.RESN = d
        os.makedirs(f"{d}/primary_parts")
        cols = ["test", "model", "contrast", "measure", "n", "estimate", "lo", "hi", "p", "status", "runtime"]
        rows = [
            ["N2-dory", "dory", "D_writer_minus_S_writer", "tokens_to_correct@4608", 100, -50, -80, -20, 0.001, "available", "vllm"],
            ["N2-dory", "dory", "D_writer_minus_S_writer", "p_correct@1024", 100, 0.05, 0.01, 0.09, 0.004, "available", "vllm"],
            ["N2-tml", "tml", "D_writer_minus_S_writer", "p_correct@1024", 90, 0.1, 0.05, 0.15, 0.0001, "available", "sglang"],
            ["N2-tml", "tml", "D_writer_minus_S_writer", "p_correct@1024", 90, 0.1, 0.05, 0.15, 0.0001, "available", "sglang"],
            ["N5-dory", "dory", "rollback32_minus_random32", "fp_suffix_tokens@2048", 500, 20, 5, 35, 0.002, "available", "dory_fp32"],
            ["N5-tml", "tml", "rollback32_minus_random32", "fp_suffix_tokens@2048", 500, 20, 5, 35, 0.002, "available", "tml_hf_bf16"],
            ["N5-ouro", "ouro", "rollback32_minus_random32", "fp_suffix_tokens@2048", 500, 20, 5, 35, 0.002, "available", "ouro_fp32"],
        ]
        with open(f"{d}/primary_parts/x.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(cols)
            w.writerows(rows)
        val = [dict(lane="n1", model="dory", variant="dory_fp32", metric="greedy", value=.995, threshold=.99, passes="True"),
               dict(lane="n1", model="tml", variant="tml_hf_bf16", metric="greedy", value=.979, threshold=.99, passes="False")]
        out = {r["test"]: r for r in R.primary(val, [])}
        R.RESN = old
    assert out["N2-dory"]["estimate"] == 0.05 and out["N2-dory"]["status"] == "available"  # not the first cost row
    assert out["N2-tml"]["status"].startswith("ambiguous")
    assert out["N2-ouro"]["status"].startswith("unavailable")
    assert out["N5-dory"]["status"] == "available"
    assert out["N5-tml"]["status"].startswith("diagnostic")
    assert out["N5-ouro"]["status"].startswith("pending gate")  # no validation row for its runtime
    ps = [out[t]["p_for_holm"] for t in R.ORDER]
    assert ps == [1.0, 0.004, 1.0, 1.0, 0.002, 1.0]
    assert abs(out["N5-dory"]["p_holm"] - 0.012) < 1e-9 and abs(out["N2-dory"]["p_holm"] - 0.02) < 1e-9


def test_interim_downgrade():
    import n_report as R
    with tempfile.TemporaryDirectory() as d:
        old = R.RESN
        R.RESN = d
        os.makedirs(f"{d}/primary_parts")
        with open(f"{d}/primary_parts/c.csv", "w") as fh:
            fh.write("test,model,contrast,measure,n,estimate,lo,hi,p,status,runtime\n"
                     "N2-ouro,ouro,D_writer_minus_S_writer,p_correct@1024,50,0.1,0.0,0.2,0.04,available,ouro_hf\n")
        out = {r["test"]: r for r in R.primary([], [dict(lane="n2_gen_ouro", group="n2", status="running")])}
        R.RESN = old
    assert out["N2-ouro"]["status"].startswith("interim") and out["N2-ouro"]["p_for_holm"] == 1.0


def test_superseded_lane_not_interim():
    """a lane held as superseded (never to run) must not downgrade a final primary; a plainly held lane still does."""
    import n_report as R
    with tempfile.TemporaryDirectory() as d:
        old = R.RESN
        R.RESN = d
        os.makedirs(f"{d}/primary_parts")
        with open(f"{d}/primary_parts/e.csv", "w") as fh:
            fh.write("test,model,contrast,measure,n,estimate,lo,hi,p,status,runtime\n"
                     "N5-ouro,ouro,rollback32_minus_random32,fp_suffix_tokens@2048,400,12,-17,42,0.41,available,ouro_fp32\n")
        val = [dict(lane="n5", model="ouro", variant="ouro_fp32", metric="x", value=0, threshold=0, passes="True")]
        sup = [dict(lane="n5_bench_ouro", group="n5", status="held (superseded by n5_det_ouro)"),
               dict(lane="n5_core_ouro_s0", group="n5", status="completed")]
        a = {r["test"]: r for r in R.primary(val, sup)}
        b = {r["test"]: r for r in R.primary(val, [dict(lane="n5_core_ouro_s1", group="n5", status="held (budget)")])}
        R.RESN = old
    assert a["N5-ouro"]["status"] == "available" and a["N5-ouro"]["p_for_holm"] == 0.41
    assert b["N5-ouro"]["status"].startswith("interim")


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns:
        f()
        print(f"ok {f.__name__}")
    print(f"all {len(fns)} tests passed")
