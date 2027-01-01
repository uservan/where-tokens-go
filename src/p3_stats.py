"""Phase P lane PC, P3 statistics (frozen before any blind outcome).

Unit = O1 base (synthetic: both worlds averaged within base; natural: the item). Per world:
  d_KV = mean_j margin(ctl{j}_KV) - margin(rel_KV)       (primary; j over the matched control sets, averaged within
                                                         problem; worlds without a matched set drop out of this
                                                         contrast only)
  margin = log p(" " + value + terminator) - log p(" " + foil + terminator) at the query of the native-D reader.
Estimate = equal-weight mean over strata (synthetic: 16 family x length cells; natural: dataset) of the within-stratum
mean, cluster bootstrap over bases (i_boot.Joint: 10,000 draws, seed 417, jointly across every contrast), centered
plus-one two-sided p. Primary family (P3-tml / P3-dory / P3-ouro) = O1 blind synthetic; natural replication and every
secondary contrast get BH within the lane (results/phase_p/p3/secondary.csv).
Secondary contrasts (same unit, same weighting): K-only / V-only versions; relevant and control effects vs native;
first-diverging-token margin version; per component (state / operator); irrelevant-input negative; counterfactual
donor state (label changing), donor operator (label unchanged negative), donor control; D - S native margin.
  PYTHONPATH=src .venv/bin/python src/p3_stats.py [--models dory,ouro]
"""
import argparse
import collections
import csv
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i_boot import Joint, add_bh, row  # noqa: E402

OUT = "outputs/phase_p/p3"
RES = "results/phase_p/p3"
PRIMARY = "results/phase_p/primary_parts/pc.csv"
RUNTIME = {"dory": "dory_hf_fp32_jkl_runner_kv", "ouro": "ouro_hf_fp32_jkl_runner_kv", "tml": "none"}
FIELDS = ["test", "model", "contrast", "measure", "n", "estimate", "lo", "hi", "p", "status", "runtime"]


def load(m):
    import glob
    recs = {}
    for p in sorted(glob.glob(f"{OUT}/run_{m}*.jsonl")):
        for l in open(p):
            r = json.loads(l)
            recs.setdefault(r["key"], r)
    return list(recs.values())


def _m(a, name, fdt=None):
    x = a.get(name)
    if x is None:
        return None
    if fdt is None:
        return x["margin"]
    lp = x["lp"]
    if fdt >= min(len(lp[0]), len(lp[1])):
        return None
    return lp[0][fdt] - lp[1][fdt]


def world_values(r, fdt=False):
    """contrast name -> value for one world record."""
    a, f = r["arms"], (r.get("fdt") if fdt else None)
    if fdt and f is None:
        return {}
    v = {}
    nat = _m(a, "native_D", f)
    for kv in ("KV", "K", "V"):
        rel = _m(a, f"rel_{kv}", f)
        ctl = [_m(a, f"ctl{j}_{kv}", f) for j in range(r.get("n_sets", 0))]
        ctl = [x for x in ctl if x is not None]
        if rel is not None and ctl:
            v[f"control_minus_relevant_{kv}"] = float(np.mean(ctl)) - rel
        if rel is not None and nat is not None:
            v[f"relevant_minus_native_{kv}"] = rel - nat
        if ctl and nat is not None:
            v[f"control_minus_native_{kv}"] = float(np.mean(ctl)) - nat
    if fdt:
        return {k + "_fdt": x for k, x in v.items() if k.startswith("control_minus_relevant")}
    for comp in [p["name"] for p in r.get("parents", [])]:
        rel = _m(a, f"relc_{comp}_KV")
        ctl = [x for x in (_m(a, f"ctlc{j}_{comp}_KV") for j in range(r.get("n_sets", 0))) if x is not None]
        if rel is not None and ctl:
            key = comp.split(":")[0]
            v.setdefault(f"component_{key}_control_minus_relevant_KV", [])
            v[f"component_{key}_control_minus_relevant_KV"].append(float(np.mean(ctl)) - rel)
    for k in [k for k in v if isinstance(v[k], list)]:
        v[k] = float(np.mean(v[k]))
    if nat is not None:
        for nm, arm in (("neg_irrelevant_input_minus_native_KV", "neg_instr_KV"), ("cf_state_minus_native", "cf_state"),
                        ("cf_op_minus_native_unchanged_label", "cf_op"), ("cf_ctl0_minus_native", "cf_ctl0"),
                        ("identity_minus_native", "identity")):
            x = _m(a, arm)
            if x is not None:
                v[nm] = x - nat
        s = _m(a, "native_S")
        if s is not None:
            v["native_D_minus_S"] = nat - s
        v["native_D_margin"] = nat
        cs, cc = _m(a, "cf_state"), _m(a, "cf_ctl0")
        if cs is not None and cc is not None:
            v["cf_ctl0_minus_cf_state"] = cc - cs
    return v


def unit_table(recs, kind):
    """-> {base: {contrast: value averaged over worlds}}, {base: stratum}."""
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    st = {}
    for r in recs:
        if not r.get("eligible") or r.get("kind") != kind or r.get("split") != "blind":
            continue
        st[r["base"]] = r["stratum"]
        for k, x in list(world_values(r).items()) + list(world_values(r, fdt=True).items()):
            by[r["base"]][k].append(x)
    return {b: {k: float(np.mean(v)) for k, v in d.items()} for b, d in by.items()}, st


def stats(recs, kind, b=10000):
    U, st = unit_table(recs, kind)
    if not U:
        return [], 0
    J = Joint(sorted(U), lambda u: st[u], lambda u: u, b=b)
    keys = sorted({k for d in U.values() for k in d})
    out = []
    for k in keys:
        pt, bs, n, nds = J.stat({u: U[u].get(k) for u in U})
        if pt is None:
            continue
        out.append(row(dict(contrast=k, kind=kind), pt, bs, n, nds))
    return out, len(U)


def expected_blind(m, kind):
    """number of eligible blind bases (ledger) for completeness; eligibility = graph + tokens (recorded rows)."""
    import p3_run as R
    rows = [r for r in R.ledger_rows("blind") if r["kind"] == kind]
    return len({r["group"] for r in rows})


def primary_rows(recs, m, b=10000, status=None):
    rows, n = stats(recs, "synthetic", b=b)
    out = []
    for r in rows:
        if r["contrast"] == "control_minus_relevant_KV":
            out.append(dict(test=f"P3-{m}", model=m, contrast=r["contrast"], measure="margin_nats", n=r["n"],
                            estimate=r["estimate"], lo=r["lo"], hi=r["hi"], p=r["p"], status=status or "interim",
                            runtime=RUNTIME.get(m)))
    return out


def write_primary(rows_by_model):
    os.makedirs(os.path.dirname(PRIMARY), exist_ok=True)
    rows = []
    for m in ("tml", "dory", "ouro"):
        r = rows_by_model.get(m)
        if r:
            rows += r
        else:
            rows.append(dict(test=f"P3-{m}", model=m, contrast="control_minus_relevant_KV", measure="margin_nats", n=0,
                             estimate="", lo="", hi="", p=1.0, status="unavailable", runtime=RUNTIME.get(m)))
    old = list(csv.DictReader(open(PRIMARY))) if os.path.exists(PRIMARY) else []
    old = [r for r in old if not r["test"].startswith("P3-")]
    with open(PRIMARY, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(old + rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="dory,ouro")
    ap.add_argument("--b", type=int, default=10000)
    a = ap.parse_args()
    os.makedirs(RES, exist_ok=True)
    prim, sec = {}, []
    cov = []
    for m in a.models.split(","):
        recs = load(m)
        if not recs:
            continue
        for kind in ("synthetic", "natural"):
            got = {r["base"] for r in recs if r.get("split") == "blind" and r.get("kind") == kind}
            exp = expected_blind(m, kind)
            elig = {r["base"] for r in recs if r.get("split") == "blind" and r.get("kind") == kind and r.get("eligible")}
            cov.append(dict(model=m, kind=kind, expected_bases=exp, done_bases=len(got), eligible_bases=len(elig)))
            rows, n = stats(recs, kind, b=a.b)
            for r in rows:
                sec.append(dict(model=m, **r))
            if kind == "synthetic" and rows:
                status = "available" if len(got) >= exp else "interim"
                prim[m] = [dict(test=f"P3-{m}", model=m, contrast=r["contrast"], measure="margin_nats", n=r["n"],
                                estimate=r["estimate"], lo=r["lo"], hi=r["hi"], p=r["p"], status=status,
                                runtime=RUNTIME.get(m)) for r in rows if r["contrast"] == "control_minus_relevant_KV"]
    sec = [r for r in sec if not (r["kind"] == "synthetic" and r["contrast"] == "control_minus_relevant_KV")]
    add_bh(sec)
    if sec:
        keys = ["model", "kind", "contrast", "n", "estimate", "lo", "hi", "p", "q_bh", "n_by_dataset"]
        with open(f"{RES}/secondary.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
            w.writeheader()
            w.writerows(sec)
    if cov:
        with open(f"{RES}/coverage.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(cov[0]))
            w.writeheader()
            w.writerows(cov)
    write_primary(prim)
    print(json.dumps(dict(primary=prim, n_secondary=len(sec), coverage=cov), indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
