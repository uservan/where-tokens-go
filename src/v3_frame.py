"""Phase C expansion / D2: frozen sampling frame BEFORE any episode-label, onset or effect-size filter.

docs/probability-analysis.md, "Active instructions" §0-1. Per dataset a random question subset is drawn
from ALL questions with seed-42 traces at both depths (shared across models, independent of length and
correctness), with population flags attached afterwards:
  cc_eos     both depths originally correct and naturally ended
  any        everything sampled (incl. failures and truncation)
  c3_old     question was in the old C pilot / confirmation manifest
Sites (reasoning-token offsets k, prefix = reasoning ids[:k]) on BOTH source traces (1 and D):
  frac_0 (shared prompt-only site; emitted once, source 1), frac_25/50/75/90, end (natural end only)
  bnd_25/50/75   completed-step opportunity: first paragraph boundary at or after the fraction
  cand1          boundary after the first paragraph that states a candidate answer (regex, depth-blind)
  verify1        boundary before the first later paragraph that opens a check / verification
  nonfinal       paragraph boundary matched to cand1 on relative position, not a cand/verify boundary
Truncated traces keep fractional sites flagged src_trunc=True (sensitivity only, never a natural end).
Writes the C frame (C1/C2 sites) and the D2 frame (question list + per-source reasoning lengths).

  python src/v3_frame.py --model tml --out outputs/prob_v3/frame_tml.jsonl
"""
import argparse
import collections
import hashlib
import json
import os
import random
import re

from transformers import AutoTokenizer

from analyze import split_trace
from force_answer import DEEP
from loops import MODELS

TARGET = {"math500": 500, "gpqa": 198, "gsm8k": 200, "olympiad": 200, "mmlupro": 200, "aime": 60}
FRACS = [("frac_25", .25), ("frac_50", .5), ("frac_75", .75), ("frac_90", .9)]
RAW_DIRS = ["/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/merged_32k",
            "/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/newds"]
GRADED = ["outputs/summary_32k/graded.jsonl", "outputs/summary_newds/graded.jsonl"]
OLD_MAN = ["outputs/prob_v2/manifest_{m}.jsonl", "outputs/prob_v2c/manifest_{m}.jsonl"]
CAND = re.compile(r"(\\boxed|answer is|final answer|the answer should be|so the answer|thus the answer|"
                  r"therefore,? the answer|answer:|so answer|answer =)", re.I)
VERIFY = re.compile(r"^\s*(?:but\s+|now\s+|let me\s+|let's\s+|let us\s+|we should\s+|we can\s+|to\s+)?"
                    r"(?:double[- ]check|check|verify|sanity|confirm)", re.I)


def sha(x):
    return hashlib.sha1(json.dumps(x).encode()).hexdigest()[:16]


def reasoning_of(m, raw):
    """Reasoning text; for truncated traces (no delimiter) the open reasoning block."""
    r, _, ok = split_trace(m, raw)
    if ok and r:
        return r, False
    if m == "tml":
        i = raw.find("<|content_thinking|>")
        txt = raw[i + len("<|content_thinking|>"):] if i >= 0 else raw
        return txt.split("<|end_message|>")[0], True
    return raw.replace("<think>", "").split("</think>")[0], True


def subset(ds, qids, n, seed):
    """Seeded subset shared across models; MMLU-Pro stratified by category."""
    qids = sorted(qids)
    rng = random.Random(f"v3-{seed}-{ds}")
    if ds != "mmlupro" or n >= len(qids):
        rng.shuffle(qids)
        return qids[:n]
    from data import load_questions
    cat = {q["qid"]: q["meta"]["category"] for q in load_questions("mmlupro", 1000)}
    by = collections.defaultdict(list)
    for q in qids:
        by[cat[q]].append(q)
    cats = sorted(by)
    per = {c: n // len(cats) for c in cats}
    for c in cats[: n - sum(per.values())]:
        per[c] += 1
    out = []
    for c in cats:
        rng.shuffle(by[c])
        out += by[c][:per[c]]
    rng.shuffle(out)
    return out


def boundaries(tok, text, ids):
    """Token offsets that begin a new paragraph (after '\\n\\n'), with the paragraph text that precedes."""
    offs = tok(text, add_special_tokens=False, return_offsets_mapping=True)["offset_mapping"]
    assert len(offs) == len(ids)
    paras = [mm.end() for mm in re.finditer(r"\n\s*\n", text)]
    out = []
    j = 0
    for c in paras:
        while j < len(offs) and offs[j][0] < c:
            j += 1
        if 0 < j < len(ids) and (not out or out[-1][0] != j):
            out.append((j, c))
    return out  # [(token offset, char offset)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--greedy-n", type=int, default=50)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    m, D = a.model, DEEP[a.model]
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    enc = lambda s: tok(s, add_special_tokens=False)["input_ids"]
    graded = {}
    for f in GRADED:
        for l in open(f):
            r = json.loads(l)
            if r["model"] == m and r["seed"] == 42 and r["passes"] in (1, D) and r["dataset"] in TARGET:
                graded.setdefault((r["dataset"], r["qid"], r["passes"]), r)
    old = set()
    for pat in OLD_MAN:
        p = pat.format(m=m)
        if os.path.exists(p):
            old |= {(r["dataset"], r["qid"]) for r in map(json.loads, open(p))}
    # the subset is drawn on the dataset's question list (shared across models), then intersected
    allq = collections.defaultdict(set)
    for f in GRADED:
        for l in open(f):
            r = json.loads(l)
            if r["seed"] == 42 and r["dataset"] in TARGET and r["model"] in ("tml", "dory"):
                allq[r["dataset"]].add(r["qid"])
    raw = {}
    for d in RAW_DIRS:
        for fn in os.listdir(d):
            if fn.startswith(f"{m}_"):
                for l in open(os.path.join(d, fn)):
                    r = json.loads(l)
                    if r["seed"] == 42 and r["passes"] in (1, D) and r["dataset"] in TARGET:
                        raw.setdefault((r["dataset"], r["qid"], r["passes"]), r["raw"])
    counts = collections.Counter()
    sites, qrows = [], []
    for ds, n in TARGET.items():
        chosen = subset(ds, allq[ds], n, a.seed)
        counts[(ds, "frame")] = len(chosen)
        for rank, q in enumerate(chosen):
            g1, gD = graded.get((ds, q, 1)), graded.get((ds, q, D))
            if g1 is None or gD is None or (ds, q, 1) not in raw or (ds, q, D) not in raw:
                counts[(ds, "missing_trace")] += 1
                continue
            flags = dict(correct_1=bool(g1["correct"]), correct_D=bool(gD["correct"]),
                         eos_1=g1["stop"] == "eos", eos_D=gD["stop"] == "eos",
                         split_ok_1=bool(g1["split_ok"]), split_ok_D=bool(gD["split_ok"]))
            flags["cc_eos"] = all(flags.values())
            flags["c3_old"] = (ds, q) in old
            flags["greedy"] = rank < a.greedy_n
            counts[(ds, "cc_eos")] += flags["cc_eos"]
            counts[(ds, "c3_old_overlap")] += flags["c3_old"]
            qrow = dict(model=m, dataset=ds, qid=q, rank=rank, gold=g1["gold"], **flags)
            for P in (1, D):
                text, trunc = reasoning_of(m, raw[(ds, q, P)])
                ids = enc(text)
                nr = len(ids)
                qrow[f"n_reason_{P}"], qrow[f"trunc_{P}"], qrow[f"ids_hash_{P}"] = nr, trunc, sha(ids)
                if trunc:
                    counts[(ds, f"trunc_src{P}")] += 1
                base = dict(model=m, dataset=ds, qid=q, source_passes=P, n_reason=nr, src_trunc=trunc,
                            gold=g1["gold"], ids_hash=sha(ids), **flags)
                ss = [("frac_0", 0)] if P == 1 else []
                ss += [(nm, int(round(f * nr))) for nm, f in FRACS]
                if not trunc:
                    ss.append(("end", nr))
                bnd = boundaries(tok, text, ids)
                for nm, f in (("bnd_25", .25), ("bnd_50", .5), ("bnd_75", .75)):
                    nxt = [t for t, _ in bnd if t >= f * nr]
                    if nxt:
                        ss.append((nm, nxt[0]))
                # paragraph text ending at each boundary
                starts = [0] + [c for _, c in bnd]
                cand_k = ver_k = None
                for i, (t, c) in enumerate(bnd):
                    para = text[starts[i]:c]
                    if cand_k is None and CAND.search(para):
                        cand_k = t
                    if cand_k is not None and ver_k is None:
                        nxt_para = text[c:starts[i + 2] if i + 2 < len(starts) else len(text)]
                        if VERIFY.search(nxt_para):
                            ver_k = t
                if cand_k is not None:
                    ss.append(("cand1", cand_k))
                    pool = [t for t, _ in bnd if t not in (cand_k, ver_k)]
                    if pool:
                        ss.append(("nonfinal", min(pool, key=lambda t: abs(t - cand_k))))
                if ver_k is not None:
                    ss.append(("verify1", ver_k))
                for nm, k in ss:
                    if k > nr:
                        continue
                    sites.append(dict(base, site=nm, k=k, relpos=round(k / max(nr, 1), 4),
                                      site_key=sha([m, ds, q, 42, P, nm, k])))
                    counts[(ds, f"site_{nm}")] += 1
            qrows.append(qrow)
            counts[(ds, "kept")] += 1
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w") as fh:
        for r in sites:
            fh.write(json.dumps(r) + "\n")
    qpath = a.out.replace(".jsonl", "_questions.jsonl")
    with open(qpath, "w") as fh:
        for r in qrows:
            fh.write(json.dumps(r) + "\n")
    blob = open(a.out, "rb").read()
    summ = {"sites": len(sites), "questions": len(qrows), "sha1": hashlib.sha1(blob).hexdigest(),
            "counts": {f"{k[0]}|{k[1]}": v for k, v in sorted(counts.items())}}
    json.dump(summ, open(a.out.replace(".jsonl", "_summary.json"), "w"), indent=1)
    print(f"[v3_frame {m}] sites={len(sites)} questions={len(qrows)} sha1={summ['sha1'][:12]}")


if __name__ == "__main__":
    main()
