"""E1 text-only timing intervention: paired effects within each site (k = 0/256/512) on common eligible questions.

Arms SS (shallow window, shallow reader), DS (deep 128-token window, shallow reader), DD (always deep).
Per trajectory: reasoning after the prefix = window + finish tokens before the end of reasoning (censored at the cap),
correctness (no answer invented when capped), cap hit, executed core passes, unused budget, wall time.
Seeds averaged within question; 2000 question bootstraps.  -> {out}/e1_summary.csv, e1_paired.csv
"""
import argparse
import collections
import csv
import json
import os
import random

from transformers import AutoTokenizer

from d2_reanalysis import outcome
from loops import MODELS

B = 2000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="outputs/phase_d_v2/e1")
    ap.add_argument("--out", default="results/phase_d_v2/e1")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    tok = AutoTokenizer.from_pretrained(MODELS["tml"]["repo"], trust_remote_code=True)
    count = lambda s: len(tok(s, add_special_tokens=False)["input_ids"])
    R = {}
    for l in open(f"{a.raw}/finish.jsonl"):
        f = json.loads(l)
        text = f["w_text"] + f["f_text"]
        n = f["w_n"] + f["f_n"]
        capped = f["f_finish"] == "length"
        o = outcome("tml", f["dataset"], f["gold"], text, n, "length" if capped else "stop", count)
        R[(f["dataset"], f["qid"], f["k"], f["rep"], f["arm"])] = dict(
            rem=o["rem"], correct=float(o["correct"]), capped=float(capped), ended_in_window=float(f["f_finish"] == "ended_in_window"),
            passes=f["passes_executed"], unused=f["budget_unused"], sec=f.get("f_sec", 0.0))
    cells = sorted({(d, k) for d, _, k, _, _ in R})
    summ, pair = [], []
    rng = random.Random(0)
    for ds, k in cells:
        qs = sorted({q for d, q, kk, _, arm in R if d == ds and kk == k})
        # common eligible: all three arms present for both seeds
        qm = {}
        for q in qs:
            reps = sorted({r for d, qq, kk, r, _ in R if (d, qq, kk) == (ds, q, k)})
            if all((ds, q, k, r, arm) in R for r in reps for arm in ("SS", "DS", "DD")) and reps:
                qm[q] = {arm: {m: sum(R[(ds, q, k, r, arm)][m] for r in reps) / len(reps)
                               for m in ("rem", "correct", "capped", "ended_in_window", "passes", "unused", "sec")}
                         for arm in ("SS", "DS", "DD")}
        Q = sorted(qm)
        for arm in ("SS", "DS", "DD"):
            summ.append(dict(dataset=ds, k=k, arm=arm, n_q=len(Q), **{m: round(sum(qm[q][arm][m] for q in Q) / max(1, len(Q)), 4)
                                                                    for m in ("rem", "correct", "capped", "ended_in_window", "passes", "unused", "sec")}))
        for a1, a0 in (("DS", "SS"), ("DD", "SS"), ("DD", "DS")):
            for m in ("rem", "correct", "capped", "passes"):
                d = [qm[q][a1][m] - qm[q][a0][m] for q in Q]
                if not d:
                    continue
                bs = sorted(sum(rng.choice(d) for _ in d) / len(d) for _ in range(B))
                pair.append(dict(dataset=ds, k=k, contrast=f"{a1}-{a0}", metric=m, n_q=len(Q), diff=round(sum(d) / len(d), 4),
                                 lo=round(bs[50], 4), hi=round(bs[B - 51], 4)))
    for name, rows in (("e1_summary", summ), ("e1_paired", pair)):
        with open(f"{a.out}/{name}.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(f"[e1_stats] trajectories={len(R)} -> {a.out}")


if __name__ == "__main__":
    main()
