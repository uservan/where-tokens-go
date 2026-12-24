"""Paired teacher-forced score analysis (docs/probability-analysis.md, parts A and B).

  python src/tf_analysis.py --model tml --score-dir .../exp1/tf_v2 --out outputs/prob_v1

delta_t = log p_D(x_t | prompt, x_<t) - log p_1(x_t | prompt, x_<t) on a fixed source trace x.
Statistical unit: trace -> question (one seed here); question-clustered bootstrap (2000); every table is
reported for all questions and for a deterministic discovery / confirmation split of question ids.
"""
import argparse
import collections
import csv
import hashlib
import json
import os
import random

import numpy as np
from transformers import AutoTokenizer

from align import majority
from analyze import split_trace
from force_answer import DEEP
from loops import MODELS

BEHAV = ["Read", "Analyze", "Plan", "Implement", "Explore", "Verify", "Monitor", "Answer"]
TARGETS = ["Explore", "Verify", "Monitor", "Answer"]
DSS = ["math500", "gpqa"]
B = 2000


def half(q):
    return "discovery" if int(hashlib.md5(q.encode()).hexdigest(), 16) % 2 == 0 else "confirm"


def boot(vals_by_q, stat=np.mean, seed=0):
    """vals_by_q: {qid: value}. Returns mean, lo, hi, n_q."""
    qs = list(vals_by_q)
    if not qs:
        return (float("nan"),) * 3 + (0,)
    v = np.array([vals_by_q[q] for q in qs], float)
    rng = np.random.default_rng(seed)
    bs = [stat(v[rng.integers(0, len(v), len(v))]) for _ in range(B)]
    return float(stat(v)), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5)), len(qs)


def ans_pair_ok(x, D):
    """Both depths present, same prefix length and target, and complete (no null) answer scores."""
    if 1 not in x or D not in x:
        return False
    r1, rD = x[1], x[D]
    if (r1["k"], r1["ans"]) != (rD["k"], rD["ans"]):
        return False
    return all(r.get("ans_lp") is not None and not r.get("n_null", 0) for r in (r1, rD))


def load_rows(score_dir, m):
    rows = collections.defaultdict(dict)   # (kind, ds, qid, seed, tp, frac) -> {sp: row}
    dup = 0
    for fn in sorted(os.listdir(score_dir)):
        if not (fn.startswith(f"{m}_score") and fn.endswith(".jsonl")):
            continue
        for l in open(os.path.join(score_dir, fn)):
            r = json.loads(l)
            k = (r["kind"], r["dataset"], r["qid"], r["seed"], r["trace_passes"], r["frac"])
            if r["score_passes"] in rows[k]:
                dup += 1
                continue
            rows[k][r["score_passes"]] = r
    return rows, dup


def load_raw(m, deep, keys, raw_dirs):
    raw = {}
    for d in raw_dirs:
        for fn in os.listdir(d):
            if not fn.startswith(f"{m}_"):
                continue
            for l in open(os.path.join(d, fn)):
                r = json.loads(l)
                k = (r["dataset"], r["qid"], r["seed"], r["passes"])
                if k in keys:
                    raw.setdefault(k, r["raw"])
    return raw


def token_labels(tok, reasoning, ids, doc, lab):
    """Per-token (label, episode index, first-in-episode offset) via char overlap with ThinkARM sentences.
    Returns None if the ids do not round-trip."""
    enc = tok(reasoning, add_special_tokens=False, return_offsets_mapping=True)
    if enc["input_ids"] != ids:
        return None, "ids_mismatch"
    spans, cur, miss = [], 0, 0
    for i, s in enumerate(doc["sentences"]):
        if s["type"] != "think":
            continue
        j = reasoning.find(s["sentence"], cur)
        if j < 0:
            miss += 1
            continue
        spans.append((j, j + len(s["sentence"]), lab.get((doc["doc_id"], i), "?")))
        cur = j + len(s["sentence"])
    if not spans or miss > 0.05 * (len(spans) + miss):
        return None, "sentence_unmatched"
    # episodes: consecutive spans with same label (as in align.episodes)
    ep_of_span, ep_lab, e = [], [], -1
    for t, (_, _, l) in enumerate(spans):
        if t == 0 or l != spans[t - 1][2]:
            e += 1
            ep_lab.append(l)
        ep_of_span.append(e)
    lab_t, ep_t = [], []
    si = 0
    for (a, b) in enc["offset_mapping"]:
        while si + 1 < len(spans) and spans[si][1] <= a:
            si += 1
        # token before the first span or in a gap -> nearest span by overlap / following span
        best = si
        if si + 1 < len(spans) and max(0, min(b, spans[si + 1][1]) - max(a, spans[si + 1][0])) > \
                max(0, min(b, spans[si][1]) - max(a, spans[si][0])):
            best = si + 1
        lab_t.append(spans[best][2])
        ep_t.append(ep_of_span[best])
    return (lab_t, ep_t, ep_lab), "ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--score-dir", required=True)
    ap.add_argument("--raw-dirs", nargs="+", default=[
        "/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/merged_32k",
        "/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/newds"])
    ap.add_argument("--graded", nargs="+", default=["outputs/summary_32k/graded.jsonl", "outputs/summary_newds/graded.jsonl"])
    ap.add_argument("--docs", default="outputs/episodes/v2/docs.jsonl")
    ap.add_argument("--labels", nargs="+", default=[f"outputs/episodes/v2/final/labels_{n}.jsonl" for n in ("deepseek", "glm", "qwen")])
    ap.add_argument("--align", nargs="+", default=["outputs/align/align_deepseek.jsonl", "outputs/align/align_glm_merged.jsonl"])
    ap.add_argument("--maxtok", type=int, default=16000)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    m, D = a.model, DEEP[a.model]
    os.makedirs(a.out, exist_ok=True)
    rows, dup = load_rows(a.score_dir, m)

    # ---------------- A. coverage ----------------
    graded = {}
    for f in a.graded:
        for l in open(f):
            r = json.loads(l)
            if r["model"] == m and r["dataset"] in DSS and r["seed"] == 42 and r["passes"] in (1, D):
                graded.setdefault((r["dataset"], r["qid"], r["passes"]), r)
    ok = lambda r: r and r["correct"] and r["stop"] == "eos" and r["split_ok"]
    elig = {(ds, q) for (ds, q, p), r in graded.items() if p == 1 and ok(r) and ok(graded.get((ds, q, D)))}
    cov = []
    for ds in DSS:
        E = sorted(q for d, q in elig if d == ds)
        for tp in (1, D):
            lens = [graded[(ds, q, tp)]["n_reason"] for q in E]
            long_ = sum(n > a.maxtok for n in lens)
            tr = [rows.get(("trace", ds, q, 42, tp, -1), {}) for q in E]
            both = [x for x in tr if 1 in x and D in x]
            nulls = sum(sum(v is None for v in x[sp]["lp"]) for x in both for sp in (1, D))
            ntok = sum(len(x[1]["lp"]) for x in both)
            idmis = sum(x[1]["ids"] != x[D]["ids"] for x in both)
            joint = [x[1].get("joint_tok_match") for x in both if "joint_tok_match" in x[1]]
            ans = [rows.get(("ans", ds, q, 42, tp, f), {}) for q in E for f in [i / 10 for i in range(11)]]
            ansb = [x for x in ans if 1 in x and D in x]
            ans_inc = sum(any(x[sp].get("ans_lp", 0) is None or x[sp].get("n_null", 0) > 0 for sp in (1, D)) for x in ansb)
            ans_mis = sum((x[1]["k"], x[1]["ans"]) != (x[D]["k"], x[D]["ans"]) for x in ansb)
            cov.append(dict(model=m, dataset=ds, source_passes=tp, eligible_pairs=len(E), excluded_long=long_,
                            excluded_long_frac=round(long_ / max(1, len(E)), 4),
                            mean_len_excluded=round(np.mean([n for n in lens if n > a.maxtok]), 0) if long_ else "",
                            trace_scored_1=sum(1 in x for x in tr), trace_scored_D=sum(D in x for x in tr),
                            trace_pairs=len(both), null_lp_tokens=nulls, scored_tokens=ntok, id_mismatch=idmis,
                            joint_tok_match_frac=round(np.mean(joint), 4) if joint else "n/a(v1)",
                            ans_pairs=len(ansb), ans_expected=len(E) * 11, ans_incomplete=ans_inc, ans_key_mismatch=ans_mis))
    with open(f"{a.out}/coverage_{m}.csv", "w") as fh:
        w = csv.DictWriter(fh, fieldnames=list(cov[0]))
        w.writeheader()
        w.writerows(cov)
    print(f"[A] duplicates dropped: {dup}")
    for c in cov:
        print("[A]", c)

    # ---------------- token labels ----------------
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    docs = {d["doc_id"]: d for d in map(json.loads, open(a.docs)) if d["model"] == m}
    lab = majority(a.labels)
    keys = {(ds, q, 42, tp) for ds, q in elig for tp in (1, D)}
    raw = load_raw(m, D, keys, a.raw_dirs)
    al = {}
    for f in a.align:
        name = "deepseek" if "deepseek" in f else "glm"
        for r in map(json.loads, open(f)):
            if r["model"] == m:
                al[(name, r["qid"])] = r
    T = {}   # (ds, q, tp) -> dict
    status = collections.Counter()
    for ds, q in sorted(elig):
        for tp in (1, D):
            x = rows.get(("trace", ds, q, 42, tp, -1), {})
            if 1 not in x or D not in x:
                status["unpaired"] += 1
                continue
            reasoning, _, _ = split_trace(m, raw[(ds, q, 42, tp)])
            doc = docs.get(f"{m}|p{tp}|{q}")
            if doc is None:
                status["no_doc"] += 1
                continue
            res, st = token_labels(tok, reasoning, x[1]["ids"], doc, lab)
            status[st] += 1
            if res is None:
                continue
            lp1 = np.array([np.nan if v is None else v for v in x[1]["lp"]])
            lpD = np.array([np.nan if v is None else v for v in x[D]["lp"]])
            T[(ds, q, tp)] = dict(lp1=lp1, lpD=lpD, d=lpD - lp1, lab=np.array(res[0]), ep=np.array(res[1]), ep_lab=res[2])
    print(f"[labels] {dict(status)}")

    out_b, out_bd, out_om, out_ans = [], [], [], []
    for ds in DSS:
        for tp in (1, D):
            keysT = [k for k in T if k[0] == ds and k[2] == tp]
            for split in ("all", "discovery", "confirm"):
                ks = [k for k in keysT if split == "all" or half(k[1]) == split]
                if not ks:
                    continue
                # ---- B1 overall + behaviors ----
                for b in ["ALL"] + BEHAV:
                    sg, ab, ng, sh = {}, {}, {}, {}
                    for k in ks:
                        t = T[k]
                        msk = ~np.isnan(t["d"]) & ((t["lab"] == b) if b != "ALL" else True)
                        if msk.sum() == 0:
                            continue
                        dd = t["d"][msk]
                        sg[k[1]], ab[k[1]], ng[k[1]] = dd.mean(), np.abs(dd).mean(), (dd < 0).mean()
                        tot_abs = np.nansum(np.abs(t["d"]))
                        if b != "ALL" and tot_abs > 0:
                            sh[k[1]] = (np.abs(dd).sum() / tot_abs) / (msk.sum() / (~np.isnan(t["d"])).sum())
                    for metric, vals in (("mean_delta", sg), ("mean_abs_delta", ab), ("frac_neg", ng), ("abs_share_ratio", sh)):
                        if b == "ALL" and metric == "abs_share_ratio":
                            continue
                        mu, lo, hi, nq = boot(vals)
                        out_b.append(dict(model=m, dataset=ds, source_passes=tp, split=split, behavior=b, metric=metric,
                                          value=round(mu, 4), lo=round(lo, 4), hi=round(hi, 4), n_q=nq))
                # ---- boundaries: first 4 vs interior ----
                for b in BEHAV:
                    fd, fa = {}, {}
                    for k in ks:
                        t = T[k]
                        ep, d = t["ep"], t["d"]
                        starts = np.r_[0, np.nonzero(np.diff(ep))[0] + 1]
                        first = np.zeros(len(d), bool)
                        for s in starts:
                            if t["ep_lab"][ep[s]] == b:
                                first[s:s + 4] = True
                        inter = (t["lab"] == b) & ~first
                        first &= ~np.isnan(d)
                        inter &= ~np.isnan(d)
                        if first.sum() and inter.sum():
                            fd[k[1]] = d[first].mean() - d[inter].mean()
                            fa[k[1]] = np.abs(d[first]).mean() - np.abs(d[inter]).mean()
                    for metric, vals in (("first4_minus_interior_delta", fd), ("first4_minus_interior_abs", fa)):
                        mu, lo, hi, nq = boot(vals)
                        out_bd.append(dict(model=m, dataset=ds, source_passes=tp, split=split, target=b, metric=metric,
                                           offset="", window="", value=round(mu, 4), lo=round(lo, 4), hi=round(hi, 4), n_q=nq))
                # ---- transitions into target behaviors, profiles and matched controls ----
                rng = random.Random(0)
                for b in TARGETS:
                    prof = collections.defaultdict(dict)
                    win = {W: {} for W in (1, 4, 8)}
                    for k in ks:
                        t = T[k]
                        ep, d, lp1 = t["ep"], t["d"], t["lp1"]
                        n = len(d)
                        starts = [s for s in np.r_[0, np.nonzero(np.diff(ep))[0] + 1] if s > 0 and t["ep_lab"][ep[s]] == b]
                        if not starts:
                            continue
                        acc = collections.defaultdict(list)
                        for s in starts:
                            for o in range(-16, 17):
                                if 0 <= s + o < n and not np.isnan(d[s + o]):
                                    acc[o].append(d[s + o])
                        for o, v in acc.items():
                            prof[o][k[1]] = np.mean(v)
                        # controls: positions >16 tokens from any transition into b, matched on relative location and shallow surprisal
                        far = np.ones(n, bool)
                        for s in starts:
                            far[max(0, s - 16):s + 17] = False
                        cand = np.nonzero(far & ~np.isnan(d) & ~np.isnan(lp1))[0]
                        if len(cand) < 10:
                            continue
                        sur = -lp1
                        rk = np.argsort(np.argsort(np.nan_to_num(sur))) / n
                        for W in (1, 4, 8):
                            diffs = []
                            for s in starts:
                                if s + W > n or np.isnan(lp1[s]):
                                    continue
                                score = np.abs(cand / n - s / n) + np.abs(rk[cand] - rk[s])
                                c = cand[np.argmin(score)]
                                if c + W > n:
                                    continue
                                diffs.append(np.nanmean(d[s:s + W]) - np.nanmean(d[c:c + W]))
                            if diffs:
                                win[W][k[1]] = np.mean(diffs)
                    for o in range(-16, 17):
                        mu, lo, hi, nq = boot(prof[o])
                        out_bd.append(dict(model=m, dataset=ds, source_passes=tp, split=split, target=b, metric="profile_delta",
                                           offset=o, window="", value=round(mu, 4), lo=round(lo, 4), hi=round(hi, 4), n_q=nq))
                    for W in (1, 4, 8):
                        mu, lo, hi, nq = boot(win[W])
                        out_bd.append(dict(model=m, dataset=ds, source_passes=tp, split=split, target=b, metric="boundary_minus_matched_control",
                                           offset="", window=W, value=round(mu, 4), lo=round(lo, 4), hi=round(hi, 4), n_q=nq))
                # ---- omitted vs retained shallow steps (alignment), source = shallow only ----
                if tp == 1:
                    for judge in ("deepseek", "glm"):
                        E = []   # (q, behavior, status, mean_d, mean_abs, loglen, relpos, mean_sur)
                        for k in ks:
                            r = al.get((judge, k[1]))
                            if r is None:
                                continue
                            steps = r["a_steps"] if isinstance(r["a_steps"], list) else eval(r["a_steps"])
                            t = T[k]
                            if len(steps) != len(t["ep_lab"]):
                                continue
                            n = len(t["d"])
                            for e, st in enumerate(steps):
                                msk = (t["ep"] == e) & ~np.isnan(t["d"])
                                if msk.sum() == 0:
                                    continue
                                pos = np.nonzero(msk)[0]
                                E.append((k[1], t["ep_lab"][e], st["status"], t["d"][msk].mean(), np.abs(t["d"][msk]).mean(),
                                          np.log(msk.sum()), pos.mean() / n, np.nanmean(-t["lp1"][msk])))
                        for b in BEHAV:
                            Eb = [x for x in E if x[1] == b and x[2] in ("omitted", "retained")]
                            qs = sorted({x[0] for x in Eb})
                            if len(qs) < 10:
                                continue
                            for yi, yname in ((3, "mean_delta"), (4, "mean_abs_delta")):
                                def est(sample):
                                    X = np.array([[1, x[2] == "omitted", x[5], x[6], x[7]] for x in sample], float)
                                    y = np.array([x[yi] for x in sample])
                                    o = X[:, 1] == 1
                                    if o.sum() < 3 or (~o).sum() < 3:
                                        return np.nan, np.nan
                                    raw_ = y[o].mean() - y[~o].mean()
                                    adj = np.linalg.lstsq(X, y, rcond=None)[0][1]
                                    return raw_, adj
                                byq = collections.defaultdict(list)
                                for x in Eb:
                                    byq[x[0]].append(x)
                                r0, a0 = est(Eb)
                                rng_ = np.random.default_rng(1)
                                bs = []
                                for _ in range(B):
                                    samp = [x for q in rng_.choice(qs, len(qs)) for x in byq[q]]
                                    bs.append(est(samp))
                                bs = np.array(bs, float)
                                for nm, v, col in (("raw", r0, 0), ("adjusted", a0, 1)):
                                    out_om.append(dict(model=m, dataset=ds, split=split, judge=judge, behavior=b, outcome=yname,
                                                       estimate=nm, omitted_minus_retained=round(v, 4),
                                                       lo=round(np.nanpercentile(bs[:, col], 2.5), 4), hi=round(np.nanpercentile(bs[:, col], 97.5), 4),
                                                       n_q=len(qs), n_omitted=sum(x[2] == "omitted" for x in Eb),
                                                       n_retained=sum(x[2] == "retained" for x in Eb)))
            # ---- B2 answer curve ----
            for split in ("all", "discovery", "confirm"):
                Q = sorted(q for d, q in elig if d == ds and (split == "all" or half(q) == split))
                g0 = {}
                for f in [i / 10 for i in range(11)]:
                    l1, lD, gp, gn = {}, {}, {}, {}
                    for q in Q:
                        x = rows.get(("ans", ds, q, 42, tp, f), {})
                        if 1 not in x or D not in x:
                            continue
                        if not ans_pair_ok(x, D):
                            continue
                        v1, vD = x[1]["ans_lp"], x[D]["ans_lp"]
                        l1[q], lD[q], gp[q] = v1, vD, vD - v1
                        if f == 0:
                            g0[q] = vD - v1
                        elif q in g0:
                            gn[q] = (vD - v1) - g0[q]
                    for metric, vals in (("lp_1", l1), ("lp_D", lD), ("gap_D_minus_1", gp), ("gap_minus_f0_gap", gn)):
                        if f == 0 and metric == "gap_minus_f0_gap":
                            continue
                        mu, lo, hi, nq = boot(vals)
                        out_ans.append(dict(model=m, dataset=ds, source_passes=tp, split=split, frac=f, metric=metric,
                                            value=round(mu, 4), lo=round(lo, 4), hi=round(hi, 4), n_q=nq))
    for name, data in (("behavior_delta", out_b), ("boundary_delta", out_bd), ("omitted_vs_retained", out_om), ("answer_curve", out_ans)):
        if not data:
            continue
        with open(f"{a.out}/{name}_{m}.csv", "w") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
    print(f"[done] {m}: wrote {a.out}")


if __name__ == "__main__":
    main()
