"""Phase C0: freeze the comparison manifest (docs/probability-analysis.md, Phase C).

Up to N eligible discovery-half questions per model x dataset (seed-42 shallow traces from cc_eos,
scored in A/B with ThinkARM labels), sampled with a fixed seed BEFORE looking at probability differences.
Sites on the shallow (1-pass) source trace, as reasoning-token offsets k (prefix = reasoning ids[:k]):
  C1/C2: frac_0, frac_25, frac_50, frac_75, frac_90, end (last position before the natural delimiter)
  C3:    explore_onset   one Explore episode start chosen uniformly (cut before its first token)
         control_matched non-onset site matched on relative position and shallow surprisal,
                         outside +-16 tokens of transitions into Explore/Verify/Monitor/Answer
         control_epstart another (non-Explore) episode start closest in relative position
Optional --split confirm builds the confirmation manifest with the same rules; --split all --exclude M1 M2
builds the C3 expansion over all remaining eligible questions (outputs/prob_v3/c3).

  python src/c_manifest.py --model tml --score-dir $EXP/tf_v2 --out outputs/prob_v2/manifest_tml.jsonl
"""
import argparse
import collections
import hashlib
import json
import os
import random

import numpy as np
from transformers import AutoTokenizer

from align import majority
from analyze import split_trace
from force_answer import DEEP, prefix_text
from loops import MODELS
from tf_analysis import half, load_raw, load_rows, token_labels

DSS = ["math500", "gpqa"]
FRAC_SITES = [("frac_0", 0.0), ("frac_25", 0.25), ("frac_50", 0.5), ("frac_75", 0.75), ("frac_90", 0.9)]
TARGETS = ("Explore", "Verify", "Monitor", "Answer")


def sha(x):
    return hashlib.sha1(json.dumps(x).encode()).hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--score-dir", required=True)
    ap.add_argument("--split", default="discovery")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--raw-dirs", nargs="+", default=[
        "/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/merged_32k",
        "/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/newds"])
    ap.add_argument("--graded", nargs="+", default=["outputs/summary_32k/graded.jsonl", "outputs/summary_newds/graded.jsonl"])
    ap.add_argument("--docs", default="outputs/episodes/v2/docs.jsonl")
    ap.add_argument("--labels", nargs="+", default=[f"outputs/episodes/v2/final/labels_{n}.jsonl" for n in ("deepseek", "glm", "qwen")])
    ap.add_argument("--exclude", nargs="*", default=[], help="manifests whose questions are skipped (C3 expansion)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    used = {(r["dataset"], r["qid"]) for f in a.exclude for r in map(json.loads, open(f))}
    m, D = a.model, DEEP[a.model]
    rows, _ = load_rows(a.score_dir, m)
    graded = {}
    for f in a.graded:
        for l in open(f):
            r = json.loads(l)
            if r["model"] == m and r["dataset"] in DSS and r["seed"] == 42 and r["passes"] in (1, D):
                graded.setdefault((r["dataset"], r["qid"], r["passes"]), r)
    ok = lambda r: r and r["correct"] and r["stop"] == "eos" and r["split_ok"]
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    docs = {d["doc_id"]: d for d in map(json.loads, open(a.docs)) if d["model"] == m}
    lab = majority(a.labels)
    from data import load_questions
    qtext = {}
    for ds in DSS:
        for q in load_questions(ds, 10 ** 6):
            qtext[q["qid"]] = q
    excl = collections.Counter()
    out = []
    for ds in DSS:
        elig_all = sorted(q for (d, q, p), r in graded.items() if d == ds and p == 1 and ok(r) and ok(graded.get((d, q, D))))
        elig = [q for q in elig_all if (a.split == "all" or half(q) == a.split) and (ds, q) not in used]
        excl[(ds, "other_split_or_used")] += len(elig_all) - len(elig)
        rng = random.Random(f"{a.seed}-{m}-{ds}-{a.split}")
        order = elig[:]
        rng.shuffle(order)                     # sampled before inspecting any probability difference
        raw = load_raw(m, D, {(ds, q, 42, 1) for q in order}, a.raw_dirs)
        chosen = 0
        for q in order:
            if chosen >= a.n:
                break
            x = rows.get(("trace", ds, q, 42, 1, -1), {})
            if 1 not in x or D not in x:
                excl[(ds, "not_scored_or_long")] += 1
                continue
            doc = docs.get(f"{m}|p1|{q}")
            if doc is None:
                excl[(ds, "no_annotation")] += 1
                continue
            reasoning, _, _ = split_trace(m, raw[(ds, q, 42, 1)])
            res, st = token_labels(tok, reasoning, x[1]["ids"], doc, lab)
            if res is None:
                excl[(ds, st)] += 1
                continue
            lab_t, ep_t, ep_lab = res
            ids = x[1]["ids"]
            n = len(ids)
            lp1 = np.array([np.nan if v is None else v for v in x[1]["lp"]])
            starts = [0] + [t for t in range(1, n) if ep_t[t] != ep_t[t - 1]]
            onsets = [s for s in starts if s > 0 and ep_lab[ep_t[s]] == "Explore" and s < n - 1]
            if not onsets:
                excl[(ds, "no_explore_onset")] += 1
                continue
            # C3 target: uniform among eligible onsets (no delta used)
            s = rng.choice(onsets)
            far = np.ones(n, bool)
            for t in starts:
                if t > 0 and ep_lab[ep_t[t]] in TARGETS:
                    far[max(0, t - 16):t + 17] = False
            far[[t for t in starts]] = False
            cand = np.nonzero(far & ~np.isnan(lp1))[0]
            cand = cand[(cand > 0) & (cand < n - 1)]
            if len(cand) == 0:
                excl[(ds, "no_matched_control")] += 1
                continue
            rk = np.argsort(np.argsort(np.nan_to_num(-lp1))) / n
            score = np.abs(cand / n - s / n) + np.abs(rk[cand] - rk[s])
            c = int(cand[np.argmin(score)])
            others = [t for t in starts if t > 0 and ep_lab[ep_t[t]] != "Explore" and t < n - 1]
            e = min(others, key=lambda t: abs(t - s)) if others else None
            g = graded[(ds, q, 1)]
            base = dict(model=m, dataset=ds, qid=q, seed=42, split=a.split, source_passes=1, n_reason=n,
                        gold=g["gold"], options="ABCD" if ds == "gpqa" else None,
                        tokenizer=MODELS[m]["repo"], ids_hash=sha(ids))
            sites = [(nm, int(round(f * n))) for nm, f in FRAC_SITES] + [("end", n)]
            sites += [("explore_onset", s), ("control_matched", c)]
            if e is not None:
                sites.append(("control_epstart", e))
            for nm, k in sites:
                rec = dict(base, site=nm, k=k, relpos=round(k / n, 4),
                           boundary_label=lab_t[k] if k < n else "END",
                           episode_start=k in starts)
                if nm == "control_matched":
                    rec.update(match_relpos_diff=round(abs(c - s) / n, 4), match_surprisal_rank_diff=round(float(abs(rk[c] - rk[s])), 4))
                if nm == "control_epstart":
                    rec.update(epstart_label=ep_lab[ep_t[e]], match_relpos_diff=round(abs(e - s) / n, 4))
                rec["site_key"] = sha([m, ds, q, 42, 1, nm, k])
                out.append(rec)
            chosen += 1
        excl[(ds, "chosen")] = chosen
        excl[(ds, "eligible_in_split")] = len(elig)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as fh:
        for r in out:
            fh.write(json.dumps(r) + "\n")
    with open(a.out.replace(".jsonl", "_exclusions.json"), "w") as fh:
        json.dump({f"{k[0]}|{k[1]}": v for k, v in excl.items()}, fh, indent=1)
    print(f"[manifest {m} {a.split}] sites={len(out)}", dict(excl))


if __name__ == "__main__":
    main()
