"""Grade traces and summarize accuracy / reasoning length by model x dataset x passes.

Usage: python src/analyze.py [--dir DIR] [--out outputs/summary]
Writes graded.jsonl (one row per trace, no raw text), summary.csv, paired.csv
and prints a readable table.
"""
import argparse
import collections
import glob
import json
import os
import random
import re
import statistics as st

from math_verify import parse, verify
from transformers import AutoTokenizer

from loops import MODELS

TML_THINK = re.compile(r"<\|content_thinking\|>(.*?)<\|end_message\|>", re.S)
TML_TEXT = re.compile(r"<\|content_text\|>(.*?)(?:<\|end_message\|>|$)", re.S)


def split_trace(model, raw):
    """Return (reasoning, final, ok). ok=False when no separator was found."""
    if model == "tml":
        th = TML_THINK.findall(raw)
        tx = TML_TEXT.findall(raw)
        return "".join(th), "".join(tx), bool(tx)
    if "</think>" in raw:
        a, b = raw.split("</think>", 1)
        return a.replace("<think>", ""), b, True
    return raw, "", False


def last_boxed(s):
    i = s.rfind("\\boxed")
    if i < 0:
        return None
    j = s.find("{", i)
    if j < 0:
        return None
    depth = 0
    for k in range(j, len(s)):
        if s[k] == "{":
            depth += 1
        elif s[k] == "}":
            depth -= 1
            if depth == 0:
                return s[j + 1:k]
    return None


def norm_num(x):
    x = x.replace(",", "").replace("$", "").replace("\\%", "").replace("%", "").strip()
    x = re.sub(r"\\text\{[^}]*\}", "", x).strip()
    try:
        return float(x)
    except ValueError:
        m = re.findall(r"-?\d+\.?\d*", x)
        return float(m[-1]) if m else None


def gpqa_letter(pred):
    """Option ID from a boxed answer such as 'C', '(C)', '\\text{C}', 'C) foo'."""
    x = re.sub(r"\\text(bf)?\{([^}]*)\}", r"\2", pred).strip().strip("$ ()").upper()
    m = re.match(r"([ABCD])\b", x)
    return m.group(1) if m else None


def mc_letter(pred, letters):
    x = re.sub(r"\\text(bf)?\{([^}]*)\}", r"\2", pred).strip().strip("$ ()").upper()
    m = re.match(rf"([{letters}])\b", x)
    return m.group(1) if m else None


def grade(ds, pred, gold):
    if pred is None:
        return False
    if ds == "gpqa":
        return gpqa_letter(pred) == gold
    if ds == "mmlupro":
        return mc_letter(pred, "ABCDEFGHIJ") == gold
    if ds == "gsm8k":
        p, g = norm_num(pred), norm_num(gold)
        return p is not None and g is not None and abs(p - g) < 1e-6
    try:
        return bool(verify(parse(f"${gold}$"), parse(f"\\boxed{{{pred}}}")))
    except Exception:
        return False


def boot_ci(diffs, iters=2000, seed=0):
    if len(diffs) < 2:
        return (float("nan"), float("nan"))
    rng = random.Random(seed)
    ms = sorted(st.mean(rng.choices(diffs, k=len(diffs))) for _ in range(iters))
    return ms[int(0.025 * iters)], ms[int(0.975 * iters)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot")
    ap.add_argument("--out", default="outputs/summary")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    toks = {}
    rows = []
    seen = set()
    for f in sorted(glob.glob(os.path.join(a.dir, "*.jsonl"))):
        for line in open(f):
            r = json.loads(line)
            key = (r["model"], r["dataset"], r["passes"], r["qid"], r["seed"])
            if key in seen:  # duplicate from overlapping workers: keep the first
                continue
            seen.add(key)
            m = r["model"]
            if m not in toks:
                toks[m] = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
            reasoning, final, ok = split_trace(m, r["raw"])
            pred = last_boxed(final) if final else None
            if pred is None:
                pred = last_boxed(r["raw"])
            enc = toks[m]
            rows.append({
                "model": m, "dataset": r["dataset"], "passes": r["passes"], "qid": r["qid"],
                "seed": r["seed"], "stop": r["stop_reason"], "n_gen": r["n_gen_tokens"],
                "n_reason": len(enc(reasoning, add_special_tokens=False).input_ids),
                "n_final": len(enc(final, add_special_tokens=False).input_ids),
                "split_ok": ok, "pred": pred, "gold": r["gold"],
                "correct": grade(r["dataset"], pred, r["gold"]),
                "level": r.get("meta", {}).get("level"),
            })
    with open(os.path.join(a.out, "graded.jsonl"), "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    groups = collections.defaultdict(list)
    for r in rows:
        groups[(r["model"], r["dataset"], r["passes"])].append(r)
    lines = ["model,dataset,passes,n,acc,mean_reason,median_reason,mean_final,trunc_rate,no_answer_rate,split_fail_rate"]
    print(f"{'model':10s}{'dataset':9s}{'p':>3s}{'n':>6s}{'acc':>7s}{'reasonμ':>9s}{'reason~':>9s}"
          f"{'final':>7s}{'trunc':>7s}{'noans':>7s}{'nosplit':>8s}")
    for k in sorted(groups):
        g = groups[k]
        acc = st.mean(r["correct"] for r in g)
        rs = [r["n_reason"] for r in g]
        vals = (len(g), acc, st.mean(rs), st.median(rs), st.mean(r["n_final"] for r in g),
                st.mean(r["stop"] == "length" for r in g), st.mean(r["pred"] is None for r in g),
                st.mean(not r["split_ok"] for r in g))
        lines.append(",".join(map(str, k + vals)))
        print(f"{k[0]:10s}{k[1]:9s}{k[2]:>3d}{vals[0]:>6d}{vals[1]:>7.3f}{vals[2]:>9.0f}{vals[3]:>9.0f}"
              f"{vals[4]:>7.0f}{vals[5]:>7.3f}{vals[6]:>7.3f}{vals[7]:>8.3f}")
    open(os.path.join(a.out, "summary.csv"), "w").write("\n".join(lines) + "\n")

    # Paired comparison vs 1 pass on shared questions.
    plines = ["model,dataset,passes,n_pairs,acc_1,acc_p,mean_reason_1,mean_reason_p,mean_saving,ci_lo,ci_hi,cc,wc,cw,ww"]
    print("\nPaired vs 1 pass (saving = reason tokens at 1 pass minus at p passes)")
    idx = {(r["model"], r["dataset"], r["passes"], r["qid"], r["seed"]): r for r in rows}  # pair within seed
    for (m, ds, p) in sorted(groups):
        if p == 1:
            continue
        pairs = [(idx[(m, ds, 1, r["qid"], r["seed"])], r) for r in groups[(m, ds, p)]
                 if (m, ds, 1, r["qid"], r["seed"]) in idx]
        if not pairs:
            continue
        d = [a1["n_reason"] - ap_["n_reason"] for a1, ap_ in pairs]
        lo, hi = boot_ci(d)
        tr = collections.Counter((a1["correct"], ap_["correct"]) for a1, ap_ in pairs)
        vals = (len(pairs), st.mean(x["correct"] for x, _ in pairs), st.mean(y["correct"] for _, y in pairs),
                st.mean(x["n_reason"] for x, _ in pairs), st.mean(y["n_reason"] for _, y in pairs),
                st.mean(d), lo, hi, tr[(True, True)], tr[(False, True)], tr[(True, False)], tr[(False, False)])
        plines.append(",".join(map(str, (m, ds, p) + vals)))
        print(f"{m:10s}{ds:9s}p={p} n={vals[0]:4d} acc {vals[1]:.3f}->{vals[2]:.3f} "
              f"reason {vals[3]:.0f}->{vals[4]:.0f} saving {vals[5]:.0f} [{lo:.0f},{hi:.0f}] "
              f"cc/wc/cw/ww={vals[8]}/{vals[9]}/{vals[10]}/{vals[11]}")
    open(os.path.join(a.out, "paired.csv"), "w").write("\n".join(plines) + "\n")


if __name__ == "__main__":
    main()
