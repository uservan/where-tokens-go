"""Phase I §I8: fresh logic replication, natural trajectories (CPU).

Per model x depth x dataset x task (BBH option count 3/5/7): accuracy, generated / reasoning tokens (kept separate),
cap, unclosed reasoning, parse failures; S/D contrasts per seed-averaged question (seeds 9101-9103 when present) with
the joint passage bootstrap (eval split confirmatory-descriptive, dev reported separately); seed stability
(answer agreement across seeds, per-question correctness variance). Replication is marked incomplete if fewer than two
eligible sets have evaluation data.
  python src/i8_stats.py -> results/phase_i/i8/*.csv
"""
import collections
import json
import os

import numpy as np

from i_boot import Joint, add_bh, row
from i_common import GEN, MAN, RES, SD, load_jsonl, wcsv


def rows_for(m):
    from g_grade import extract, grade, mc_pick
    Q = {q["qid"]: q for q in map(json.loads, open(f"{MAN}/i8_questions.jsonl")) if q["order"] == "canonical"}
    out = []
    for P in SD[m]:
        for r in load_jsonl(f"{GEN}/i8_{m}_p{P}.jsonl"):
            q = Q[r["qid"]]
            pred = extract(m, r["out"])
            pick = mc_pick(pred, q["n_options"]) if pred is not None else None
            out.append(dict(qid=r["qid"], dataset=q["dataset"], task=q["task"], n_options=q["n_options"], split=q["split"], P=P,
                            seed=r["seed"], correct=float(pick == q["gold"]), pick=pick, capped=float(r["finish"] == "length"),
                            unclosed=float(not r["closed"]), parse_fail=float(r["closed"] and pick is None), n_gen=r["n_gen"],
                            n_reason=r["n_reason"], n_final=max(0, r["n_gen"] - r["n_reason"] - 1) if r["closed"] else 0))
    return out, Q


def main():
    os.makedirs(f"{RES}/i8", exist_ok=True)
    desc, con, stab = [], [], []
    have_sets = set()
    for m in ("tml", "dory"):
        R, Q = rows_for(m)
        if not R:
            continue
        S, D = SD[m]
        g = collections.defaultdict(list)
        for r in R:
            g[(r["P"], r["dataset"], r["task"], r["split"], r["seed"])].append(r)
        for (P, ds, task, split, seed), v in sorted(g.items()):
            desc.append(dict(model=m, depth=P, dataset=ds, task=task, split=split, seed=seed, n=len(v),
                             **{k: round(float(np.mean([x[k] for x in v])), 4) for k in ("correct", "capped", "unclosed", "parse_fail")},
                             gen_tokens=round(float(np.mean([x["n_gen"] for x in v])), 1),
                             reason_tokens=round(float(np.mean([x["n_reason"] for x in v])), 1),
                             final_tokens=round(float(np.mean([x["n_final"] for x in v])), 1)))
        for split in ("eval", "dev"):
            units = sorted(q for q in Q if Q[q]["split"] == split)
            J = Joint(units, lambda q: Q[q]["dataset"], lambda q: (Q[q]["dataset"], Q[q]["group"]))
            per = collections.defaultdict(lambda: collections.defaultdict(list))
            for r in R:
                if r["split"] == split:
                    per[r["qid"]][r["P"]].append(r)
            if split == "eval":
                have_sets |= {Q[q]["dataset"] for q in per}
            for seeds in ("seed9101", "all_seeds"):
                for meas, sign in (("correct", 1), ("n_gen", -1), ("n_reason", -1), ("capped", 1), ("parse_fail", 1)):
                    vals = {}
                    for q, v in per.items():
                        a = [x[meas] for x in v.get(D, []) if seeds == "all_seeds" or x["seed"] == 9101]
                        b = [x[meas] for x in v.get(S, []) if seeds == "all_seeds" or x["seed"] == 9101]
                        vals[q] = sign * (np.mean(a) - np.mean(b)) if a and b else None
                    pt, bs, n, nds = J.stat(vals)
                    con.append(row(dict(model=m, split=split, seeds=seeds, contrast=f"{meas}_{'D_minus_S' if sign == 1 else 'S_minus_D'}"), pt, bs, n, nds))
                    for t in sorted({Q[q]["task"] for q in units}):
                        us = [q for q in units if Q[q]["task"] == t]
                        Jt = Joint(us, lambda q: Q[q]["dataset"], lambda q: (Q[q]["dataset"], Q[q]["group"]))
                        pt, bs, n, nds = Jt.stat({q: vals.get(q) for q in us})
                        con.append(row(dict(model=m, split=split, seeds=seeds, task=t, contrast=f"{meas}_{'D_minus_S' if sign == 1 else 'S_minus_D'}"), pt, bs, n, nds))
            # seed stability
            for P in (S, D):
                agree, var = {}, {}
                for q, v in per.items():
                    xs = sorted(v.get(P, []), key=lambda x: x["seed"])
                    if len(xs) >= 2:
                        picks = [x["pick"] for x in xs]
                        agree[q] = float(len(set(picks)) == 1)
                        var[q] = float(np.var([x["correct"] for x in xs]))
                for nm, vv in (("all_seed_answers_agree", agree), ("correctness_variance_across_seeds", var)):
                    pt, bs, n, nds = J.stat(vv)
                    stab.append(row(dict(model=m, split=split, depth=P, measure=nm), pt, bs, n, nds))
    wcsv(f"{RES}/i8/natural_desc.csv", desc)
    wcsv(f"{RES}/i8/natural_contrasts.csv", add_bh(con))
    wcsv(f"{RES}/i8/seed_stability.csv", stab)
    json.dump(dict(eval_sets_with_data=sorted(have_sets), replication_complete=len(have_sets) >= 2),
              open(f"{RES}/i8/replication.json", "w"), indent=1)


if __name__ == "__main__":
    main()
