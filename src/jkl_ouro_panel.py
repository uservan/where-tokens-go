"""Phases J/K Ouro exploratory replication panel (independent of the TML/Dory primaries; never pooled).

Ouro has no serving-runtime discovery traces; the cohort reuses the Phase I Ouro generations (official checkpoint,
validated static cache, T .6 / top-p .95, seed 9101), S = depth 1 and D = depth 4 writers paired by question:
  - logic: the 300-item Phase I logic subset (arlsat / bbh_ld / logiqa2), ouro_logic_p{1,4}
  - synthetic: the 400 fresh H2 items generated at every depth, ouro_syn_p{1,4}
J0 uses a disjoint held-out pool: Phase I natural-set traces (ouro_nat_p{1,4}, items not in the cohort).
Split: same frozen rule as the TML/Dory panel (hash of dataset and group, 1 in 5 -> dev). No outcome filtering:
capped and failed traces are kept (n_reason = all tokens when </think> never appears).
  .venv/bin/python src/jkl_ouro_panel.py -> outputs/phase_jkl/manifest/{discovery_ouro,discovery_traces_ouro,j0_traces_ouro}.jsonl
"""
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from jkl_common import MAN, RES, h256, load_jsonl, wjsonl  # noqa: E402

PI_GEN = "outputs/phase_i/gen"
COHORT = (("logic", "ouro_logic"), ("syn", "ouro_syn"))
SEED = 9101
END_TOKEN = "</think>"


def split_of(dataset, group):
    return "dev" if int(h256("jkl_split", dataset, group)[:8], 16) % 5 == 0 else "blind"


def trace_row(r, end_id, extract, grade, tok, role="main"):
    ids = r["ids"]
    closed = end_id in ids
    text = tok.decode(ids, skip_special_tokens=False)
    pred = extract("ouro", text)
    ok = bool(grade(r.get("kind") or "mc", pred, r["gold"], r.get("n_options") or 10)) if pred is not None else False
    return dict(qid=r["qid"], dataset=r["dataset"], writer=r["P"], seed=r["seed"], role=role, src="phase_i_ouro",
                src_key=r["key"], prompt_ids=r["prompt_ids"], ids=ids, n_header=0,
                n_reason=ids.index(end_id) if closed else len(ids), closed=closed, finish=r["finish"],
                capped=r["finish"] == "length", correct=ok, pred=pred)


def main():
    from transformers import AutoTokenizer
    from g_grade import extract, grade
    from ouro_hf import REPO, REVISION
    tok = AutoTokenizer.from_pretrained(REPO, revision=REVISION)
    end_id = tok.convert_tokens_to_ids(END_TOKEN)
    pi, pt, pj = f"{MAN}/discovery_ouro.jsonl", f"{MAN}/discovery_traces_ouro.jsonl", f"{MAN}/j0_traces_ouro.jsonl"
    if os.path.exists(pi) and os.path.exists(pt) and os.path.exists(pj):
        print("ouro panel: frozen")
        return
    nat = {q["qid"]: q for q in load_jsonl("outputs/phase_i/manifest/ouro_natural.jsonl")}
    h2 = {r["base"]: r for r in load_jsonl("outputs/phase_h/manifest/h2_instances.jsonl")}
    items, traces, per = [], [], {}
    for which, lane in COHORT:
        W = {P: {r["qid"]: r for r in load_jsonl(f"{PI_GEN}/{lane}_p{P}.jsonl") if r["seed"] == SEED} for P in (1, 4)}
        both = sorted(set(W[1]) & set(W[4]), key=lambda q: h256("jkl_ouro_panel", which, q))
        per[which] = dict(p1=len(W[1]), p4=len(W[4]), paired=len(both))
        for q in both:
            r1 = W[1][q]
            if which == "logic":
                src = nat[q]
                group = src.get("group", q)
                row = dict(dataset=src["dataset"], qid=q, group=group, prompt_text=src["prompt_text"], gold=src["gold"],
                           n_options=src["n_options"], kind=src.get("kind", "mc"), src="phase_i_ouro_logic")
            else:
                b = h2[q]
                group = q
                row = dict(dataset=r1["dataset"], qid=q, group=group, prompt_text=b["worlds"]["A"]["prompt_text"],
                           gold=b["worlds"]["A"]["gold"], n_options=4, kind="mc", family=b["family"], length=b["length"],
                           src="phase_i_ouro_syn", split_h2=b["split"])
            row.update(split=split_of(row["dataset"], group), second_seed=False, middle=False, model="ouro")
            items.append(row)
            traces += [trace_row(W[P][q], end_id, extract, grade, tok) for P in (1, 4)]
    pool = []
    for P in (1, 4):
        for r in load_jsonl(f"{PI_GEN}/ouro_nat_p{P}.jsonl"):
            if r["seed"] == SEED:
                pool.append(trace_row(r, end_id, extract, grade, tok))
    cohort_q = {it["qid"] for it in items}
    pool = [t for t in pool if t["qid"] not in cohort_q]
    assert not ({t["qid"] for t in pool} & cohort_q)
    os.makedirs(MAN, exist_ok=True)
    wjsonl(pi, items)
    wjsonl(pt, traces)
    wjsonl(pj, pool)
    c = collections.Counter((t["writer"], t["dataset"][:3]) for t in traces)
    summ = dict(n_items=len(items), n_traces=len(traces), n_j0_pool=len(pool), per_set=per,
                dev=sum(r["split"] == "dev" for r in items), by_writer_set={f"p{a}_{b}": v for (a, b), v in sorted(c.items())},
                capped={f"p{P}": sum(t["capped"] for t in traces if t["writer"] == P) for P in (1, 4)},
                correct={f"p{P}": sum(t["correct"] for t in traces if t["writer"] == P) for P in (1, 4)},
                sha=h256(open(pi).read())[:16])
    os.makedirs(f"{RES}/manifest", exist_ok=True)
    json.dump(summ, open(f"{RES}/manifest/discovery_summary_ouro.json", "w"), indent=1)
    print(json.dumps(summ))


if __name__ == "__main__":
    main()
