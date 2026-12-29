"""Phase M M1 panel (lane C): frozen per-model selection from existing discovery traces, before any outcome is read.

Per model, natural: up to 100 problems each of LogiQA, ReClor, AR-LSAT, BBH logical deduction (Ouro: the 300 logic
problems available: BBH-LD, AR-LSAT, LogiQA2); synthetic: H2, 25 per family x length cell (Ouro: the 400 synthetic
pairs). Both S and D writer main traces (original seed), no success filter. Items in the J0 validation subset
(jkl_hf.j0_subset) are excluded: they are the excluded prefixes of the Phase M hook gate. Selection in sha256 order of
the stable qid. Split 30% dev / 70% replication by passage / base-problem group hash.
Full-vector subset: 120 problems per model (60 natural + 60 synthetic in hash order, shortfall reported) x 2 writers.
-> outputs/phase_m/manifest/m1_panel_{m}.jsonl (one row per trace; written once, never rewritten unless --force)
  python src/m_panel.py --model dory
"""
import argparse
import collections
import json
import os

from jkl_common import SD, h256, load_jsonl
from jkl_hf import j0_subset

MANJ = "outputs/phase_jkl/manifest"
MANM = "outputs/phase_m/manifest"
NAT = {"tml": ("logiqa", "reclor", "arlsat", "bbh_ld"), "dory": ("logiqa", "reclor", "arlsat", "bbh_ld"),
       "ouro": ("bbh_ld", "arlsat", "logiqa2")}
PER_NAT, PER_CELL, PER_FAM_OURO, N_FULL = 100, 25, 100, 120


def split_of(ds, group):
    return "dev" if int(h256("phase_m_split", ds, group)[:8], 16) % 10 < 3 else "rep"


def build(m):
    S, D = SD[m]
    items = {r["qid"]: r for r in load_jsonl(f"{MANJ}/discovery_{m}.jsonl")}
    T = [t for t in load_jsonl(f"{MANJ}/discovery_traces_{m}.jsonl") if t["role"] == "main" and t["writer"] in (S, D)]
    byq = collections.defaultdict(dict)
    for t in T:
        byq[t["qid"]][t["writer"]] = t
    pairs = {q: v for q, v in byq.items() if len(v) == 2 and not (m != "ouro" and j0_subset(q))}
    sel, short = [], {}
    cells = collections.defaultdict(list)
    for q in pairs:
        ds = items[q]["dataset"]
        if ds in NAT[m]:
            cells[ds].append(q)
        elif ds.startswith("h2"):
            cells[ds].append(q)
    for ds, qs in sorted(cells.items()):
        cap = PER_NAT if ds in NAT[m] else (PER_FAM_OURO if m == "ouro" else PER_CELL)
        qs = sorted(qs, key=lambda q: h256("phase_m_panel", m, q))
        if len(qs) < cap:
            short[ds] = cap - len(qs)
        sel += qs[:cap]
    nat = sorted([q for q in sel if items[q]["dataset"] in NAT[m]], key=lambda q: h256("phase_m_full", m, q))
    syn = sorted([q for q in sel if items[q]["dataset"] not in NAT[m]], key=lambda q: h256("phase_m_full", m, q))
    full = set(nat[:N_FULL // 2] + syn[:N_FULL // 2])
    rows = []
    for q in sorted(sel, key=lambda q: h256("phase_m_order", m, q)):
        it = items[q]
        for w in (S, D):
            t = pairs[q][w]
            rows.append(dict(model=m, qid=q, dataset=it["dataset"], group=it["group"], kind="natural" if it["dataset"] in NAT[m] else "synthetic",
                             family=it.get("family"), length=it.get("length"), split=split_of(it["dataset"], it["group"]),
                             writer=w, seed=t["seed"], full_vectors=q in full, n_prompt=len(t["prompt_ids"]), n_gen=len(t["ids"]),
                             correct=t.get("correct"), capped=t.get("capped")))
    return rows, short


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    os.makedirs(MANM, exist_ok=True)
    p = f"{MANM}/m1_panel_{a.model}.jsonl"
    if os.path.exists(p) and not a.force:
        print(f"[m panel] {p} exists (frozen); --force to rebuild")
        return
    rows, short = build(a.model)
    tmp = p + ".tmp"
    with open(tmp, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    os.replace(tmp, p)
    c = collections.Counter((r["kind"], r["split"]) for r in rows)
    json.dump(dict(model=a.model, n_traces=len(rows), n_problems=len(rows) // 2, by_kind_split={f"{k[0]}_{k[1]}": v for k, v in c.items()},
                   n_full_vector_problems=len({r["qid"] for r in rows if r["full_vectors"]}), shortfall=short,
                   excluded="J0 validation subset (Phase M hook-gate prefixes)" if a.model != "ouro" else "none (Ouro gate uses j0_traces_ouro)"),
              open(f"{MANM}/m1_panel_{a.model}.summary.json", "w"), indent=1)
    print(open(f"{MANM}/m1_panel_{a.model}.summary.json").read())


if __name__ == "__main__":
    main()
