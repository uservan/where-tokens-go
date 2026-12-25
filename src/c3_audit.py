"""C3 blind second-judge audit: second LLM annotator vs the primary (Qwen) on a stratified 10% of the existing
pilot + confirmation samples. Reports confusion matrix, raw agreement, Cohen's kappa, flag agreement and
unresolved fractions, overall and per model. Dispute examples are summarised by label pair and short
annotator rationales are NOT exported (no raw benchmark text leaves the cluster).

  python src/c3_audit.py --second outputs/prob_v3/c3/audit_labels_glm.jsonl --out results/prob_v3/c3
"""
import argparse
import collections
import csv
import json
import os

LABELS = ["Read", "Analyze", "Plan", "Implement", "Explore", "Verify", "Monitor", "Answer", "UNRESOLVED"]


def lab(x):
    return "UNRESOLVED" if x["unresolved"] else x["first_action"]


def kappa(pairs):
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    ca, cb = collections.Counter(a for a, _ in pairs), collections.Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / n ** 2
    return po, (po - pe) / (1 - pe) if pe < 1 else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--primary", nargs="+", default=["outputs/prob_v2/c3_labels_qwen.jsonl", "outputs/prob_v2c/c3_labels_qwen.jsonl"])
    ap.add_argument("--second", required=True)
    ap.add_argument("--samples", nargs="+", default=[f"outputs/prob_v2{c}/raw/{m}_d{p}_sample.jsonl" for c in ("", "c")
                                                      for m, p in (("tml", 1), ("tml", 5), ("dory", 1), ("dory", 4))])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    meta = {}
    for f in a.samples:
        if os.path.exists(f):
            for r in map(json.loads, open(f)):
                meta[r["key"]] = r
    P = {r["key"]: r for f in a.primary for r in map(json.loads, open(f))}
    S = {r["key"]: r for r in map(json.loads, open(a.second))}
    keys = [k for k in S if k in P and k in meta]
    os.makedirs(a.out, exist_ok=True)
    rows = []
    groups = {"all": keys}
    for m in sorted({meta[k]["model"] for k in keys}):
        groups[m] = [k for k in keys if meta[k]["model"] == m]
    for site in ("explore_onset", "control_matched", "control_epstart"):
        groups[site] = [k for k in keys if meta[k]["site"] == site]
    for g, ks in groups.items():
        if not ks:
            continue
        pairs = [(lab(P[k]), lab(S[k])) for k in ks]
        po, kp = kappa(pairs)
        ex = [(P[k]["first_action"] == "Explore") == (S[k]["first_action"] == "Explore") for k in ks]
        row = dict(group=g, n=len(ks), agreement=round(po, 4), kappa=round(kp, 4), explore_binary_agreement=round(sum(ex) / len(ks), 4),
                   unresolved_primary=round(sum(bool(P[k]["unresolved"]) for k in ks) / len(ks), 4),
                   unresolved_second=round(sum(bool(S[k]["unresolved"]) for k in ks) / len(ks), 4))
        for flag in ("enters_final_answer", "corrects_error"):
            row[f"{flag}_agreement"] = round(sum(bool(P[k][flag]) == bool(S[k][flag]) for k in ks) / len(ks), 4)
        rows.append(row)
    with open(f"{a.out}/audit_agreement.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    conf = collections.Counter((lab(P[k]), lab(S[k])) for k in keys)
    with open(f"{a.out}/audit_confusion.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["primary\\second"] + LABELS)
        for x in LABELS:
            w.writerow([x] + [conf[(x, y)] for y in LABELS])
    disputes = collections.Counter((lab(P[k]), lab(S[k]), meta[k]["model"], meta[k]["site"]) for k in keys if lab(P[k]) != lab(S[k]))
    with open(f"{a.out}/audit_disputes.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["primary", "second", "model", "site", "n"])
        for k, v in disputes.most_common():
            w.writerow(list(k) + [v])
    print(json.dumps(rows[0]))


if __name__ == "__main__":
    main()
