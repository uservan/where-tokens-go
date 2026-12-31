"""Phase N1 excluded validation pool (CPU, frozen once before any N1 generation).

Source: BIG-Bench Hard (lukaemon/bbh, test split, local cache), every subtask EXCEPT logical_deduction_* (the only BBH
subtasks any earlier phase used: I8 / JKL / M7 bbh_ld). No N2-N5 pool uses BBH. An item is additionally dropped if a
40-character signature of its input occurs in any earlier manifest file (outputs/**/manifest*/*.jsonl, phases D-N) or
duplicates another candidate after normalization. 160 items: 7 per subtask in sha256 order (23 subtasks -> 161, the
last in hash order dropped). These ids are validation-only: never used in any N2-N6 statistic, and listed in
outputs/phase_n/manifest/n1_items.jsonl for every lane to exclude.
The prompt asks for step-by-step reasoning with a \\boxed{} answer (the native chat template is applied by each runtime);
the items are never graded - only the text prefixes matter for numerical validation.
  python src/n1_panel.py
"""
import collections
import glob
import json
import os
import re

import pandas as pd

from n1_common import MAN, N_POOL, RES, h256, wjson

SNAP = glob.glob("/scratch/pioneer/jobs/wxy320/huggingface/hub/datasets--lukaemon--bbh/snapshots/*")[0]
PROMPT = "Solve the following problem. Reason step by step, then put your final answer in \\boxed{{}}.\n\n{q}"


def norm(s):
    return re.sub(r"\s+", " ", s.lower()).strip()


def signature(s):
    """the longest run of plain characters (no quotes/backslashes/newlines, so it survives JSON escaping), 40 chars."""
    runs = re.findall(r"[A-Za-z0-9 ,.;:!?()'-]{40,}", s)
    return max(runs, key=len)[:40] if runs else None


def main():
    out_p = f"{MAN}/n1_items.jsonl"
    if os.path.exists(out_p):
        raise SystemExit("frozen")
    tasks = sorted(d for d in os.listdir(SNAP) if os.path.isdir(f"{SNAP}/{d}") and not d.startswith("logical_deduction"))
    cands = []
    for t in tasks:
        df = pd.read_parquet(glob.glob(f"{SNAP}/{t}/*.parquet")[0])
        for i, r in df.iterrows():
            cands.append(dict(task=t, native_id=f"bbh-{t}-{i}", input=r["input"], target=r["target"]))
    files = [f for f in glob.glob("outputs/**/manifest*/*.jsonl", recursive=True) if "/phase_n/manifest/n1_" not in f]
    blob = "\n".join(open(f, errors="ignore").read() for f in files)
    rej = collections.Counter()
    seen = set()
    by = collections.defaultdict(list)
    for c in sorted(cands, key=lambda c: h256("n1_pool", c["native_id"])):
        if len(by[c["task"]]) >= 7:
            continue
        n = norm(c["input"])
        if n in seen:
            rej["duplicate"] += 1
            continue
        sig = signature(c["input"])
        if sig and sig in blob:
            rej["in_prior_manifest"] += 1
            continue
        seen.add(n)
        by[c["task"]].append(c)
    rows = []
    for k in range(7):
        for t in tasks:
            if k < len(by[t]):
                rows.append(by[t][k])
    rows = rows[:N_POOL]
    out = []
    for c in rows:
        out.append(dict(qid="n1-" + c["native_id"], dataset="bbh", task=c["task"], native_id=c["native_id"],
                        source_split="test", revision=os.path.basename(SNAP)[:16], split="validation_only",
                        prompt_text=PROMPT.format(q=c["input"].strip()), target=c["target"]))
    os.makedirs(MAN, exist_ok=True)
    with open(out_p, "w") as fh:
        for r in out:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    summ = dict(n=len(out), source="lukaemon/bbh test (non-logical-deduction subtasks)", revision=os.path.basename(SNAP)[:16],
                n_manifest_files_checked=len(files), rejected=dict(rej),
                by_task=dict(collections.Counter(r["task"] for r in out)), sha=h256(open(out_p).read())[:16])
    wjson(f"{RES}/panel_summary.json", summ)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
