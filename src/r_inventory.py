"""Phase R inventory of reusable cohorts (lane RA) -> results/phase_r/coverage.csv (total / eligible / missing by
cohort x model x family x length x split) plus resource rows (I7 native generation, M0/M1 layer summaries, O1 ledger,
P/Q matched pre-mention positions, Q1 raw keyed rows, P4). Eligible = observed at every native depth of the cohort
with identical replicate sets (common IDs over depths); missing = total - eligible. Counts only (no IDs, no text).
  PYTHONPATH=src .venv/bin/python src/r_inventory.py
"""
import collections
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r_cohorts as RC  # noqa: E402
from r_common import RES, load_jsonl, wcsv  # noqa: E402


def targets(name, model, kind):
    """-> {unit: (family, length, split)} intended cohort membership (before any depth is observed)."""
    if name in ("gen_h2", "gen_i7syn", "gen_ouro_syn", "gen_ouro_syn2"):
        man = {r["base"]: r for r in load_jsonl("outputs/phase_h/manifest/h2_instances.jsonl")}
        if name == "gen_h2":
            ids = [b for b, r in man.items() if not r.get("pilot")]
        elif name == "gen_i7syn":
            ids = json.load(open("outputs/phase_i/manifest/subsets.json"))["i7_syn"]
        else:
            import r_ouro_seed as RO
            ids = RO.cohort_qids()
        return {b: (man.get(b, {}).get("family"), man.get(b, {}).get("length"), man.get(b, {}).get("split", "all")) for b in ids}
    if name == "gen_i7mc":
        sub = set(json.load(open("outputs/phase_i/manifest/subsets.json"))["i7_mc"])
        return {q["qid"]: (q["dataset"], None, "all") for q in load_jsonl("outputs/phase_i/manifest/panel.jsonl") if q["qid"] in sub}
    if name in ("gen_ouro_nat", "gen_ouro_nat2"):
        return {r["qid"]: (r["dataset"], None, "all") for r in load_jsonl(f"{RC.PI_GEN}/ouro_nat_p1.jsonl") if r["seed"] == 9101}
    out = {}
    for r in RC.ledger().values():
        if (r.get("kind") == "synthetic") != (kind == "synthetic"):
            continue
        if name == "pre_q1" and r["split"] not in ("dev", "blind"):
            continue
        out[r["id"]] = (r.get("family") or r.get("dataset"), r.get("length"), r["split"])
    return out


def resources():
    rows = []

    def add(res, model, n, note):
        rows.append(dict(cohort=f"resource:{res}", model=model, family="-", length="-", split="-", total=n, eligible=None,
                         missing=None, note=note))
    for m in ("tml", "dory"):
        for P in RC.DEPTHS[m]:
            p = f"{RC.PI_GEN}/mc8192_{m}_p{P}.jsonl"
            if os.path.exists(p):
                add("I7_native_generation_mc", m, sum(1 for _ in open(p)), f"depth {P} rows (all arms/seeds)")
    for m in ("tml", "dory", "ouro"):
        p = f"outputs/phase_m/m0/per_trace_{m}.jsonl"
        if os.path.exists(p):
            add("M0_layer_summaries", m, sum(1 for _ in open(p)), "per-trace rows")
        d = f"outputs/phase_m/m1/{m}"
        if os.path.isdir(d):
            add("M1_layer_summaries", m, len(os.listdir(d)), "files")
    add("O1_ledger", "-", len(RC.ledger()), f"ledger sha {RC.O1_SHA}")
    p = "outputs/phase_q/manifest/q0_units.jsonl"
    if os.path.exists(p):
        add("PQ_matched_prefix_units_Q0", "-", sum(1 for _ in open(p)), "Q0 frozen units (pre-mention positions shared with P0-P5)")
    for m in ("tml", "dory", "ouro"):
        n = sum(sum(1 for _ in open(f)) for f in glob.glob(f"outputs/phase_q/q1/q1_{m}_d*.jsonl"))
        add("Q1_raw_keyed_rows", m, n, "q1_{m}_d{P}[.s].jsonl rows")
        n = sum(sum(1 for _ in open(f)) for f in glob.glob(f"outputs/phase_p/p4/*{m}*.jsonl"))
        add("P4_rows", m, n, "outputs/phase_p/p4")
        n = sum(sum(1 for _ in open(f)) for f in glob.glob(f"outputs/phase_p/p3/*{m}*.jsonl"))
        add("P3_rows", m, n, "outputs/phase_p/p3")
    n = sum(sum(1 for _ in open(f)) for f in glob.glob("outputs/phase_r/gen/ouro_syn_p*.jsonl"))
    add("R_ouro_seed9102", "ouro", n, "Phase R lane RA second-seed rows")
    return rows


def main():
    rows = []
    for spec in RC.all_cohorts():
        name, model, kind = spec
        C = RC.load(*spec)
        T = targets(name, model, kind)
        elig = set(C.common())
        cnt = collections.defaultdict(lambda: [0, 0])
        for u, (fam, ln, sp) in T.items():
            k = (fam, ln, C.units.get(u, {}).get("split", sp) if name.startswith("pre_") else sp)
            cnt[k][0] += 1
            cnt[k][1] += int(u in elig)
        for (fam, ln, sp), (t, e) in sorted(cnt.items(), key=str):
            rows.append(dict(cohort=name, model=model, kind=kind, depths="/".join(map(str, C.depths)), family=fam, length=ln,
                             split=sp, total=t, eligible=e, missing=t - e, note=""))
        print(f"[inventory] {spec} targets={len(T)} eligible={len(elig & set(T))}", flush=True)
    rows += resources()
    wcsv(f"{RES}/coverage.csv", rows)


if __name__ == "__main__":
    main()
