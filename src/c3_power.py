"""C3 required sample size from the DISCOVERY half (protocol §1): n = (2.80 * SD / 0.05)^2, where SD is the
question-level SD of the paired primary contrast (deep-minus-shallow change in P(first action = Explore) at the
onset minus the same change at the matched control; also the onset change alone).

  python src/c3_power.py --out results/prob_v3/c3/power.csv
"""
import argparse
import collections
import csv
import glob
import json
import os

import numpy as np

from force_answer import DEEP


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="outputs/prob_v2/raw")
    ap.add_argument("--labels", default="outputs/prob_v2/c3_labels_qwen.jsonl")
    ap.add_argument("--pool", nargs="*", default=sorted(glob.glob("outputs/prob_v3/c3/manifest_*.jsonl")))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    lab = {r["key"]: r for r in map(json.loads, open(a.labels))}
    share = collections.defaultdict(list)  # (m, ds, q, site, depth) -> explore indicators
    for f in glob.glob(f"{a.raw}/*_sample.jsonl"):
        for r in map(json.loads, open(f)):
            x = lab.get(r["key"])
            if x:
                share[(r["model"], r["dataset"], r["qid"], r["site"], r["depth"])].append(
                    float(x["first_action"] == "Explore" and not x["unresolved"]))
    pool = collections.Counter()
    for f in a.pool:
        for r in map(json.loads, open(f)):
            if r["site"] == "explore_onset":
                pool[(r["model"], r["dataset"])] += 1
    rows = []
    for m, ds in sorted({k[:2] for k in share}):
        D = DEEP[m]
        qs = sorted({k[2] for k in share if k[:2] == (m, ds)})
        g = lambda q, s, d: np.mean(share[(m, ds, q, s, d)]) if share.get((m, ds, q, s, d)) else None
        for contrast in ("onset_change", "onset_minus_matched"):
            v = []
            for q in qs:
                t1, tD = g(q, "explore_onset", 1), g(q, "explore_onset", D)
                if t1 is None or tD is None:
                    continue
                if contrast == "onset_change":
                    v.append(tD - t1)
                else:
                    c1, cD = g(q, "control_matched", 1), g(q, "control_matched", D)
                    if c1 is not None and cD is not None:
                        v.append((tD - t1) - (cD - c1))
            sd = float(np.std(v, ddof=1))
            n_req = int(np.ceil((2.80 * sd / 0.05) ** 2))
            avail = pool[(m, ds)]
            rows.append(dict(model=m, dataset=ds, contrast=contrast, discovery_n=len(v), sd=round(sd, 4), n_required=n_req,
                             expansion_pool=avail, attainable_halfwidth_pp=round(100 * 1.96 * sd / np.sqrt(max(avail, 1)), 2),
                             mde_80pct_pp=round(100 * 2.80 * sd / np.sqrt(max(avail, 1)), 2)))
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
