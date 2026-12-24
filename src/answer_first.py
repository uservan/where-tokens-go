"""Where does the gold answer first appear in the reasoning? (README step 4, row 2, text-level check)

For cc_eos pairs (correct and finished at 1 pass and at depth p, same qid and seed) on datasets with
numeric gold answers (gsm8k, aime, numeric math500/olympiad), locate the first standalone occurrence of
the gold number in the reasoning text. Tokens before it = time-to-answer; after it = post-answer text.
Token positions are estimated as n_reason * (char offset / reasoning length).
"""
import argparse
import collections
import json
import os
import re
import statistics as st

from analyze import split_trace
from data import load_questions
from exp1_report import DEPTHS, cluster_ci

NUM = re.compile(r"(?<![\d.])-?\d[\d,]*(?:\.\d+)?(?![\d.]*\d)")


def gold_num(g):
    g = g.strip().strip("$").replace("\\!", "").replace(",", "")
    g = re.sub(r"^\\boxed\{(.*)\}$", r"\1", g)
    try:
        return float(g)
    except ValueError:
        return None


def first_pos(text, g):
    for m in NUM.finditer(text):
        try:
            if abs(float(m.group().replace(",", "")) - g) < 1e-9:
                return m.start()
        except ValueError:
            pass
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--graded", nargs="+", required=True)
    ap.add_argument("--raw-dirs", nargs="+", required=True)
    ap.add_argument("--datasets", default="gsm8k,math500,aime,olympiad")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    dss = a.datasets.split(",")
    rows = {}
    for f in a.graded:
        for l in open(f):
            r = json.loads(l)
            if r["dataset"] in dss:
                rows.setdefault((r["model"], r["dataset"], r["passes"], r["qid"], r["seed"]), r)
    # Robust matching: skip golds with a single digit or already present in the problem statement.
    qtext = {q["qid"]: q["question"] for ds in dss for q in load_questions(ds, 10 ** 6)}

    def usable(qid, gold):
        g = gold_num(gold)
        return g is not None and abs(g) >= 10 and first_pos(qtext[qid], g) is None
    pos = {}  # key -> (tok_before, tok_after, frac)
    for d in a.raw_dirs:
        for fn in sorted(os.listdir(d)):
            m, ds = fn.split("_")[0], fn.split("_")[1]
            if ds not in dss:
                continue
            for l in open(os.path.join(d, fn)):
                r = json.loads(l)
                k = (r["model"], r["dataset"], r["passes"], r["qid"], r["seed"])
                if k in pos or k not in rows:
                    continue
                g = gold_num(rows[k]["gold"])
                if not usable(r["qid"], rows[k]["gold"]):
                    pos[k] = None
                    continue
                reason, _, _ = split_trace(m, r["raw"])
                i = first_pos(reason, g)
                n = rows[k]["n_reason"]
                pos[k] = None if i is None or not reason else (n * i / len(reason), n * (1 - i / len(reason)), i / len(reason))
    out = []
    print(f"{'model':10s}{'dataset':9s}{'p':>3s}{'n':>6s} {'found':>6s} {'before@1':>9s}{'before@p':>9s}{'after@1':>9s}{'after@p':>9s}"
          f" {'frac@1':>7s}{'frac@p':>7s}  saving_before [CI] | saving_after [CI]")
    for m, ds in sorted({(k[0], k[1]) for k in rows}):
        for p in DEPTHS[m][1:]:
            gb, ga = collections.defaultdict(list), collections.defaultdict(list)
            B1, Bp, A1, Ap, F1, Fp = [], [], [], [], [], []
            n_pairs = 0
            for (mm, d, pp, q, s), r in rows.items():
                if mm != m or d != ds or pp != p:
                    continue
                b = rows.get((m, ds, 1, q, s))
                if not b or not (b["correct"] and r["correct"] and b["stop"] == r["stop"] == "eos"):
                    continue
                x, y = pos.get((m, ds, 1, q, s)), pos.get((m, ds, p, q, s))
                if not usable(q, r["gold"]):
                    continue
                n_pairs += 1
                if x is None or y is None:
                    continue
                gb[q].append(x[0] - y[0]), ga[q].append(x[1] - y[1])
                B1.append(x[0]), Bp.append(y[0]), A1.append(x[1]), Ap.append(y[1]), F1.append(x[2]), Fp.append(y[2])
            if len(B1) < 10:
                continue
            lb, hb = cluster_ci(gb)
            la, ha = cluster_ci(ga)
            rec = {"model": m, "dataset": ds, "passes": p, "n_pairs": n_pairs, "n_found": len(B1),
                   "before_1": st.mean(B1), "before_p": st.mean(Bp), "after_1": st.mean(A1), "after_p": st.mean(Ap),
                   "frac_1": st.median(F1), "frac_p": st.median(Fp),
                   "saving_before": st.mean(B1) - st.mean(Bp), "ci_before": [lb, hb],
                   "saving_after": st.mean(A1) - st.mean(Ap), "ci_after": [la, ha]}
            out.append(rec)
            print(f"{m:10s}{ds:9s}{p:>3d}{n_pairs:>6d} {len(B1):>6d} {rec['before_1']:>9.0f}{rec['before_p']:>9.0f}"
                  f"{rec['after_1']:>9.0f}{rec['after_p']:>9.0f} {rec['frac_1']:>7.2f}{rec['frac_p']:>7.2f}"
                  f"  {rec['saving_before']:6.0f} [{lb:.0f},{hb:.0f}] | {rec['saving_after']:6.0f} [{la:.0f},{ha:.0f}]")
    with open(a.out, "w") as f:
        for r in out:
            f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
