"""Phase P lane PC, P5 statistics (frozen before any blind P5 outcome).

Per item and arm: mean over the two seeds of correct completion at 512 / 1024 / 2048 (and 4096 on sub10), wrong exit,
cap, explicit recalculation, tokens to correct finish (failures charged 2048) and immediate JS. Contrasts per item:
arm - native (global_k1, dep, ctl), dep - ctl (specificity of the dependency rollback), global_k1 - dep, and the
fixed-first-token versions on sub10 (x_ff - native). Unit = base; strata weighted equally; synthetic and natural
separately; i_boot.Joint cluster bootstrap over bases (10,000 draws, seed 417); BH within lane.
Persistence (edited slots unchanged after decode) is summarized as validation rows.
  PYTHONPATH=src .venv/bin/python src/p5_stats.py
"""
import collections
import csv
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i_boot import Joint, add_bh, row  # noqa: E402

OUT = "outputs/phase_p/p5"
RES = "results/phase_p/p5"
MEAS = ("correct_512", "correct_1024", "correct_2048", "correct_4096", "wrong_exit_2048", "capped_2048", "recalc",
        "cost_2048", "js0")
CONTR = (("global_k1", "native"), ("dep", "native"), ("ctl", "native"), ("dep", "ctl"), ("global_k1", "dep"),
         ("global_k1_ff", "native"), ("dep_ff", "native"), ("ctl_ff", "native"), ("dep_ff", "ctl_ff"))


def load():
    recs = {}
    for p in sorted(glob.glob(f"{OUT}/run_*.jsonl")):
        if "_pilot" in p or "_dev" in p:
            continue
        for l in open(p):
            r = json.loads(l)
            recs.setdefault(r["key"], r)
    return [r for r in recs.values() if r.get("eligible") and r.get("split") == "blind"]


def per_item(recs):
    by = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(list)))
    meta = {}
    for r in recs:
        meta[(r["model"], r["base"])] = (r["kind"], r["stratum"])
        for k in MEAS:
            v = r.get(k)
            if v is not None:
                by[(r["model"], r["base"])][r["arm"]][k].append(float(v))
    out = {}
    for key, arms in by.items():
        out[key] = {a: {k: float(np.mean(v)) for k, v in d.items()} for a, d in arms.items()}
    return out, meta


def main():
    os.makedirs(RES, exist_ok=True)
    recs = load()
    I, meta = per_item(recs)
    rows = []
    for m in sorted({k[0] for k in I}):
        for kind in ("synthetic", "natural"):
            bases = [b for (mm, b) in I if mm == m and meta[(mm, b)][0] == kind]
            if not bases:
                continue
            st = {b: meta[(m, b)][1] for b in bases}
            J = Joint(sorted(bases), lambda u: st[u], lambda u: u)
            for a, b in CONTR:
                for k in MEAS:
                    vals = {}
                    for u in bases:
                        A, B = I[(m, u)].get(a, {}), I[(m, u)].get(b, {})
                        if k in A and k in B:
                            vals[u] = A[k] - B[k]
                    pt, bs, n, nds = J.stat(vals)
                    if pt is not None:
                        rows.append(row(dict(model=m, kind=kind, contrast=f"{a}_minus_{b}", measure=k), pt, bs, n, nds))
            for a in ("native", "global_k1", "dep", "ctl"):
                for k in ("correct_2048", "cost_2048"):
                    pt, bs, n, nds = J.stat({u: I[(m, u)].get(a, {}).get(k) for u in bases})
                    if pt is not None:
                        rows.append(row(dict(model=m, kind=kind, contrast=f"level_{a}", measure=k), pt, bs, n, nds))
    add_bh([r for r in rows if r.get("contrast", "").find("_minus_") > 0])
    if rows:
        keys = ["model", "kind", "contrast", "measure", "n", "estimate", "lo", "hi", "p", "q_bh", "n_by_dataset"]
        with open(f"{RES}/secondary.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
    pc = [r["persist_maxabs"] for r in recs if r.get("persist_maxabs") is not None]
    cov = collections.Counter((r["model"], r["arm"]) for r in recs)
    with open(f"{RES}/coverage.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["model", "arm", "rows"])
        for (m, a), n in sorted(cov.items()):
            w.writerow([m, a, n])
    print(json.dumps(dict(n_rows=len(recs), n_stat_rows=len(rows), persist_max=max(pc) if pc else None), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
