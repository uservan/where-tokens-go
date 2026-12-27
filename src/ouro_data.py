"""Phase I §I1 Ouro item lists (CPU, frozen once; main env).
syn: 2,000 H2 synthetic items (125 per family x length cell, frozen h2 order, non-pilot), round-robin over cells.
nat: up to 250 per historical set (12 Phase F/G sets, questions that have F/G trajectories), hash order, round-robin.
logic: fixed 300 I8 logic items (100 per set, eval split first) for I3/I5 at the validated extremes.
The round-robin order makes any completed prefix balanced (balanced blocks of 25 per cell/set).
  python src/ouro_data.py -> outputs/phase_i/manifest/{ouro_natural.jsonl, ouro_subsets.json}
"""
import collections
import json
import os

from i_common import MAN, RES, h256, wjsonl


def main():
    assert not os.path.exists(f"{MAN}/ouro_subsets.json"), "frozen"
    import g_baseline as GB
    from data import load_questions
    h2 = [json.loads(l) for l in open("outputs/phase_h/manifest/h2_instances.jsonl")]
    cells = collections.defaultdict(list)
    for r in sorted((r for r in h2 if not r["pilot"]), key=lambda r: r["h2_idx"]):
        cells[(r["family"], r["length"])].append(r["base"])
    syn = [cells[c][k] for k in range(125) for c in sorted(cells)]
    g0, _ = GB.load_g0()
    have = {(r["dataset"], r["qid"]) for r in g0} | {(r["dataset"], r["qid"]) for r in GB.load_g1()}
    items = []
    for ds, n in (("gsm8k", 10 ** 6), ("math500", 500), ("aime", 60), ("olympiad", 10 ** 6), ("gpqa", 198), ("mmlupro", 12100)):
        for q in load_questions(ds, n):
            if (ds, q["qid"]) in have:
                kind = "mc" if ds in ("gpqa", "mmlupro") else ("svamp" if ds == "gsm8k" else "minerva")
                items.append(dict(qid=q["qid"], dataset=ds, prompt_text=q["prompt_text"], gold=q["answer"], kind=kind,
                                  n_options=(4 if ds == "gpqa" else q["meta"]["n_options"]) if kind == "mc" else None))
    for r in map(json.loads, open("outputs/phase_g/manifest/g1_questions.jsonl")):
        if (r["dataset"], r["qid"]) in have:
            items.append(dict(qid=r["qid"], dataset=r["dataset"], prompt_text=r["prompt_text"], gold=r["gold"], kind=r["kind"],
                              n_options=r.get("n_options")))
    by = collections.defaultdict(list)
    for q in sorted(items, key=lambda q: h256("ouro_nat", q["dataset"], q["qid"])):
        if len(by[q["dataset"]]) < 250:
            by[q["dataset"]].append(q["qid"])
    nat = []
    for k in range(250):
        for ds in sorted(by):
            if k < len(by[ds]):
                nat.append(by[ds][k])
    keep = set(nat)
    i8 = [q for q in map(json.loads, open(f"{MAN}/i8_questions.jsonl")) if q["order"] == "canonical"]
    lb = collections.defaultdict(list)
    for q in sorted(i8, key=lambda q: (q["split"] != "eval", h256("ouro_logic", q["qid"]))):
        if len(lb[q["dataset"]]) < 100:
            lb[q["dataset"]].append(q)
    logic = []
    for k in range(100):
        for ds in sorted(lb):
            logic.append(lb[ds][k]["qid"])
    rows = [q for q in items if q["qid"] in keep]
    rows += [dict(qid=q["qid"], dataset=q["dataset"], prompt_text=q["prompt_text"], gold=q["gold"], kind="mc",
                  n_options=q["n_options"], split=q["split"], group=q["group"]) for q in i8 if q["qid"] in set(logic)]
    wjsonl(f"{MAN}/ouro_natural.jsonl", rows)
    json.dump(dict(syn=syn, nat=nat, logic=logic), open(f"{MAN}/ouro_subsets.json", "w"))
    os.makedirs(f"{RES}/manifest", exist_ok=True)
    summ = dict(syn=len(syn), nat=len(nat), nat_by_set={k: len(v) for k, v in by.items()}, logic=len(logic),
                logic_eval=sum(1 for q in i8 if q["qid"] in set(logic) and q["split"] == "eval"))
    json.dump(summ, open(f"{RES}/manifest/ouro_summary.json", "w"), indent=1)
    print(summ)


if __name__ == "__main__":
    main()
