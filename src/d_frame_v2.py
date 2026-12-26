"""Phase D expansion: frozen six-dataset frame shared by D1/D2/E1/E2 (docs/phase-d-expansion.md §2).

Drawn with seed 42 on the dataset question lists that have seed-42 traces at both depths for BOTH models,
before any outcome is inspected (no filter on correctness, savings or labels).
  math500 / gpqa / aime / gsm8k : the v3 seeded order (prefix-consistent with the v3 frame and the pilots)
  olympiad : pilot items (v3 order, first 50) kept, then filled to 300 stratified by subfield
  mmlupro  : 300 stratified by category (v3 subset() with n=300); option count validated
Old C3 items (c3_old) are moved to the end of each dataset order and flagged previously_studied.

Experiment assignment (wave 1 counts are cumulative incl. compatible pilots; independent items first):
  D2  gpqa/olympiad/math500: d2 pilot items + next new items to 100 (MATH skips the D1-pilot items)
  D1  (TML) math500: 20 pilot + 50 new level 4-5 not in D2 wave 1; gpqa/olympiad: 50 not in D2 wave 1
  E1  (TML) gpqa/olympiad: 30 held out from D2 wave 1 and D1 wave 1
  full targets: every frame item, wave-1 items first, previously studied last.

  python src/d_frame_v2.py --out outputs/phase_d_v2/frame
"""
import argparse
import collections
import hashlib
import json
import os
import random

from v3_frame import subset

FULL = {"gpqa": 198, "olympiad": 300, "math500": 500, "aime": 60, "gsm8k": 200, "mmlupro": 300}
W1_D2 = {"gpqa": 100, "olympiad": 100, "math500": 100}
W1_D1 = {"gpqa": 50, "olympiad": 50, "math500": 70}
W1_E1 = {"gpqa": 30, "olympiad": 30}
GRADED = ["outputs/summary_32k/graded.jsonl", "outputs/summary_newds/graded.jsonl"]
DEPTHS = {"tml": (1, 5), "dory": (1, 4)}


def h(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True).encode()).hexdigest()[:12]


def stratified_fill(order_pilot, pool, key, n, seed):
    """Keep pilot items, fill to n with proportional per-stratum quotas over the whole pool."""
    rng = random.Random(f"dv2-{seed}-strat")
    by = collections.defaultdict(list)
    for q in sorted(pool):
        by[key[q]].append(q)
    tot = sum(len(v) for v in by.values())
    quota = {c: int(n * len(v) / tot) for c, v in by.items()}
    for c in sorted(by, key=lambda c: -len(by[c]))[: n - sum(quota.values())]:
        quota[c] += 1
    have = collections.Counter(key[q] for q in order_pilot)
    new = []
    for c in sorted(by):
        cand = [q for q in by[c] if q not in set(order_pilot)]
        rng.shuffle(cand)
        new += cand[: max(0, quota[c] - have[c])]
    rng.shuffle(new)
    return list(order_pilot) + new[: n - len(order_pilot)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="outputs/phase_d_v2/frame")
    a = ap.parse_args()
    from data import load_questions
    os.makedirs(a.out, exist_ok=True)
    have = collections.defaultdict(set)  # dataset -> qids with seed-42 traces at both depths for both models
    per = collections.defaultdict(set)
    for f in GRADED:
        for l in open(f):
            r = json.loads(l)
            if r["seed"] == 42 and r["model"] in DEPTHS and r["passes"] in DEPTHS[r["model"]]:
                per[(r["dataset"], r["qid"])].add((r["model"], r["passes"]))
    for (ds, q), s in per.items():
        if len(s) == 4:
            have[ds].add(q)
    v3 = {}
    for l in open("outputs/prob_v3/frame_tml_questions.jsonl"):
        r = json.loads(l)
        v3[(r["dataset"], r["qid"])] = r
    meta = {}
    for ds in FULL:
        for q in load_questions(ds, 10 ** 6 if ds != "mmlupro" else 1000):
            meta[(ds, q["qid"])] = q
    rows, report = [], {}
    for ds, n in FULL.items():
        pool = sorted(have[ds])
        if ds == "olympiad":
            v3o = [q for q in subset(ds, pool, 200, a.seed)]
            order = stratified_fill(v3o[:50], pool, {q: meta[(ds, q)]["meta"]["subfield"] for q in pool}, n, a.seed)
        else:
            order = subset(ds, pool, n, a.seed)
        c3_old = {q for q in order if v3.get((ds, q), {}).get("c3_old")}
        order = [q for q in order if q not in c3_old] + [q for q in order if q in c3_old]
        # pilots (exactly as selected by d2_run.d2_questions / d1_hf pilot: v3 rank order, non-c3_old)
        v3ord = sorted((r for r in v3.values() if r["dataset"] == ds and not r["c3_old"]), key=lambda r: r["rank"])
        d2p = {r["qid"] for r in v3ord[:50]} if ds in W1_D2 else set()
        d1p = {r["qid"] for r in v3ord[50:70]} if ds == "math500" else set()
        indep = [q for q in order if q not in c3_old]
        # D2 wave 1
        d2w = [q for q in indep if q in d2p]
        for q in indep:
            if len(d2w) >= W1_D2.get(ds, 0):
                break
            if q not in d2p and q not in d1p and q not in d2w:
                d2w.append(q)
        # D1 wave 1
        d1w = []
        if ds in W1_D1:
            d1w = [q for q in indep if q in d1p]
            lvl_ok = (lambda q: meta[(ds, q)]["meta"]["level"] >= 4) if ds == "math500" else (lambda q: True)
            for q in order:  # independent first (order puts c3_old last)
                if len(d1w) >= W1_D1[ds]:
                    break
                if q not in d2w and q not in d1w and lvl_ok(q):
                    d1w.append(q)
        e1w = []
        if ds in W1_E1:
            for q in order:
                if len(e1w) >= W1_E1[ds]:
                    break
                if q not in d2w and q not in d1w:
                    e1w.append(q)
        # full-target priority: wave-1 items first, then the rest in frame order (previously studied last)
        d2full = d2w + [q for q in order if q not in d2w]
        d1full = d1w + [q for q in order if q not in d1w]
        for i, q in enumerate(order):
            mq = meta[(ds, q)]
            r3 = v3.get((ds, q))
            rows.append(dict(
                dataset=ds, qid=q, order=i, gold=mq["answer"], revision=mq.get("revision"),
                prompt_hash=mq.get("prompt_hash") or h(mq["prompt_text"]),
                level=mq.get("meta", {}).get("level"), subfield=mq.get("meta", {}).get("subfield"),
                category=mq.get("meta", {}).get("category"), n_options=mq.get("meta", {}).get("n_options"),
                domain=mq.get("meta", {}).get("domain"), year=mq.get("meta", {}).get("year"),
                previously_studied=q in c3_old, in_v3_frame=r3 is not None,
                d2_pilot=q in d2p, d1_pilot=q in d1p,
                d2_w1=q in d2w, d2_prio=d2full.index(q), d1_w1=q in d1w, d1_prio=d1full.index(q), e1_w1=q in e1w))
        report[ds] = dict(available=len(pool), frame=len(order), target=n, shortfall=max(0, n - len(order)),
                          previously_studied=len(c3_old), d2_pilot=len(d2p), d2_w1=len(d2w),
                          d2_w1_new=len([q for q in d2w if q not in d2p]), d1_pilot=len(d1p), d1_w1=len(d1w),
                          d1_w1_new=len([q for q in d1w if q not in d1p]),
                          d1_w1_prev_studied=len([q for q in d1w if q in c3_old]), e1_w1=len(e1w),
                          e1_w1_prev_studied=len([q for q in e1w if q in c3_old]),
                          overlap_d1_d2w1=len(set(d1w) & set(d2w)), overlap_e1_other=len(set(e1w) & (set(d1w) | set(d2w))))
        if ds == "mmlupro":
            bad = [q for q in order if not meta[(ds, q)]["meta"].get("n_options")]
            report[ds]["missing_option_count"] = len(bad)
    with open(f"{a.out}/frame_questions.jsonl", "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    report["_hash"] = h([(r["dataset"], r["qid"], r["order"]) for r in rows])
    json.dump(report, open(f"{a.out}/frame_summary.json", "w"), indent=1)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
