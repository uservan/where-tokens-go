"""Phase G §G3 add-on: the F2/C1 answer-margin link skipped in Phase F (one reader depth per server).

At every frozen F2 repeat-opportunity site of a multiple-choice item (GPQA, MMLU-Pro), the identical id prefix
ids[:pos] is closed and the answer opener appended (tail of force_answer.prefix_text); every option label is scored
from its canonical tail encoding (TML exact gather, Dory top-4096). Margin = log p(gold) - max other. Analysis
(g3_stats.py) asks whether repeat mass falls while the gold margin rises across depths at the same sites; neither
association establishes internalization.
  bash script/run_v3.sh G PORT tml 5 g3c1_tml5 'g3_c1.py'  -> outputs/phase_g/g3/c1_{m}_p{P}.jsonl
"""
import argparse
import json
import math
import os

from data import load_questions
from force_answer import prefix_text
from g_gen_util import Client, run_pool

F2 = "outputs/phase_f/repeat_probability"
LET = "ABCDEFGHIJ"


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    a = ap.parse_args()
    m = a.model
    c = Client(m, a.backend, a.port)
    items = {r["iid"]: r for r in map(json.loads, open(f"{F2}/items_{m}.jsonl")) if r["dataset"] in ("gpqa", "mmlupro")}
    gold, nopt = {}, {}
    for ds in ("gpqa", "mmlupro"):
        for q in load_questions(ds, 12100 if ds == "mmlupro" else 10 ** 6):
            gold[q["qid"]] = q["answer"]
            nopt[q["qid"]] = q["meta"].get("n_options", 4)
    tail = prefix_text(m, "\x00").split("\x00", 1)[1]
    sites = [s for s in map(json.loads, open(f"{F2}/sites_{m}.jsonl")) if s["iid"] in items]
    path = f"outputs/phase_g/g3/c1_{m}_p{a.depth}.jsonl"
    done = {(r["iid"], r["bin"]) for r in map(json.loads, open(path))} if os.path.exists(path) else set()
    jobs = [s for s in sites if (s["iid"], s["bin"]) not in done]

    def one(s):
        it = items[s["iid"]]
        k = nopt[it["qid"]]
        encs = [c.enc(tail + L) for L in LET[:k]]
        n = 0
        while len({e[n] for e in encs}) == 1:
            n += 1
        assert all(len(e) == n + 1 for e in encs)
        lps = c.label_lp(it["ids"][:s["pos"]] + encs[0][:n], [e[n] for e in encs])
        gi = LET.index(gold[it["qid"]])
        others = [x for i, x in enumerate(lps) if i != gi and x is not None]
        ok = [x for x in lps if x is not None]
        z = math.log(sum(math.exp(x) for x in ok)) if ok else None
        return dict(iid=s["iid"], bin=s["bin"], qid=it["qid"], dataset=it["dataset"], group=it["group"], role=it["role"],
                    depth=a.depth, progress=s["progress"], label_lp=lps,
                    margin=None if lps[gi] is None or not others else lps[gi] - max(others),
                    gold_norm_lp=None if lps[gi] is None else lps[gi] - z)
    print(f"[g3c1 {m} p{a.depth}] todo={len(jobs)}", flush=True)
    run_pool(jobs, one, path, 64, f"g3c1 {m} p{a.depth}")


if __name__ == "__main__":
    main()
