"""Phase H §H6: logic replication (LogiQA / ReClor) and answer probabilities at fixed reasoning cuts.

--task data (CPU, frozen once): up to 200 unused LogiQA test + 100 unused ReClor validation questions. Excluded:
  every G1 manifest item and group, every item flagged in outputs/phase_g/manifest/g1_overlap.jsonl (overlap with the
  older sets or across new sets), and near-duplicates (8-gram Jaccard >= .5) of any G1 LogiQA/ReClor item. Whole
  context groups in hash order; shortfalls logged. Two option orders per question: original (dataset order) and
  balanced (gold position cycled over A-D in hash order, as in G1); answer labels remapped and checked.
  -> outputs/phase_h/manifest/h6_questions.jsonl, results/phase_h/manifest/h6_summary.json
--task gen: both orders x seeds 8101/8102/8103, native template, T .6, top-p .95, Phase G cap 32768.
  -> outputs/phase_h/gen/h6_{m}_p{P}.jsonl
--task prob (reader = this server's depth): for every H6 source trajectory of this model (both source depths), at
  reasoning-token cuts 0/256/512/1024/2048 (counted after the thinking header; a cut is used only if the reasoning is
  longer), the prefix ids are copied exactly, the reasoning is closed and the answer opener appended, and the
  next-token log-probs of every option label (canonical encodings) are read with fresh KV. 10% of prefixes (hash)
  are scored twice for same-depth repeat noise.  -> outputs/phase_h/gen/h6prob_{m}_r{P}.jsonl
"""
import argparse
import collections
import hashlib
import json
import math
import os

from h_gen import CFG, load_jsonl, sha

MAN = "outputs/phase_h/manifest/h6_questions.jsonl"
OUT = "outputs/phase_h/gen"
LET = "ABCDEFGHIJ"
SEEDS = (8101, 8102, 8103)
CAP = 32768
CUTS = (0, 256, 512, 1024, 2048)
TARGET = {"logiqa": 200, "reclor": 100}
HEADER = {"tml": "<|message_model|><|content_thinking|>", "dory": ""}
CLOSE = {"tml": "<|end_message|><|message_model|><|content_text|>\\boxed{", "dory": "</think>\\boxed{"}


def h(*x):
    return hashlib.sha256("|".join(map(str, x)).encode()).hexdigest()


def data():
    from g_data import INSTR, raw_items, shingles
    assert not os.path.exists(MAN), "frozen"
    os.makedirs(os.path.dirname(MAN), exist_ok=True)
    os.makedirs("results/phase_h/manifest", exist_ok=True)
    g1 = [json.loads(l) for l in open("outputs/phase_g/manifest/g1_questions.jsonl")]
    used_ids = {(r["dataset"], r["native_id"]) for r in g1}
    used_groups = {(r["dataset"], r["group"]) for r in g1}
    flagged = {(r["dataset"], r["native_id"]) for r in map(json.loads, open("outputs/phase_g/manifest/g1_overlap.jsonl"))}
    items = [it for it in raw_items() if it["dataset"] in TARGET]
    by_id = {(it["dataset"], it["native_id"]): it for it in items}
    g1_sh = [shingles(by_id[k]["stem"]) for k in used_ids if k in by_id]
    rows, summ = [], {}
    for ds, n in TARGET.items():
        excl = collections.Counter()
        pool = []
        for it in items:
            if it["dataset"] != ds:
                continue
            k = (ds, it["native_id"])
            if k in used_ids:
                excl["g1_item"] += 1
            elif (ds, it["group"]) in used_groups:
                excl["g1_group"] += 1
            elif k in flagged:
                excl["overlap_flag"] += 1
            else:
                s = shingles(it["stem"])
                if any(len(s & t) / len(s | t) >= .5 for t in g1_sh):
                    excl["near_g1"] += 1
                else:
                    pool.append(it)
        pool.sort(key=lambda it: h("phase_h6", ds, it["native_id"]))
        groups = collections.OrderedDict()
        for it in pool:
            groups.setdefault(it["group"], []).append(it)
        pick = []
        for v in groups.values():
            if len(pick) + len(v) > n:
                continue
            pick += v
            if len(pick) == n:
                break
        for k_, it in enumerate(pick):
            K = len(it["options"])
            hh = h("phase_h6", ds, it["native_id"])
            perms = {"original": list(range(K))}
            tp = k_ % K
            others = [j for j in range(K) if j != it["gold_idx"]]
            rot = int(hh[:8], 16) % len(others)
            others = others[rot:] + others[:rot]
            perms["balanced"] = others[:tp] + [it["gold_idx"]] + others[tp:]
            for order, perm in perms.items():
                opts = [it["options"][j].strip() for j in perm]
                gold = LET[perm.index(it["gold_idx"])]
                assert opts[LET.index(gold)] == it["options"][it["gold_idx"]].strip()
                body = it["stem"].strip() + "\n\n" + "\n".join(f"({LET[j]}) {o}" for j, o in enumerate(opts))
                rows.append(dict(dataset=ds, qid=f"h6-{ds}-{it['native_id']}", native_id=it["native_id"], group=it["group"],
                                 order=order, perm=perm, n_options=K, gold=gold, kind="mc",
                                 prompt_text=f"{INSTR['mc']}\n\n{body}", revision=it["rev"]))
        summ[ds] = dict(pool=sum(it["dataset"] == ds for it in items), excluded=dict(excl), eligible=len(pool), target=n,
                        selected=len(pick), shortfall=max(0, n - len(pick)),
                        gold_original=dict(collections.Counter(r["gold"] for r in rows if r["dataset"] == ds and r["order"] == "original")),
                        gold_balanced=dict(collections.Counter(r["gold"] for r in rows if r["dataset"] == ds and r["order"] == "balanced")))
    with open(MAN, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    summ["sha"] = h(open(MAN).read())[:16]
    json.dump(summ, open("results/phase_h/manifest/h6_summary.json", "w"), indent=1)
    print(json.dumps(summ))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True, choices=["data", "gen", "prob"])
    for k in ("model", "backend"):
        ap.add_argument(f"--{k}")
    ap.add_argument("--port", type=int)
    ap.add_argument("--depth", type=int)
    ap.add_argument("--conc", type=int, default=160)
    a = ap.parse_args()
    if a.task == "data":
        return data()
    from g_gen_util import Client, run_pool
    m = a.model
    c = Client(m, a.backend, a.port)
    Q = [json.loads(l) for l in open(MAN)]
    if a.task == "gen":
        path = f"{OUT}/h6_{m}_p{a.depth}.jsonl"
        done = {r["key"] for r in load_jsonl(path)}
        jobs = [(q, s, sha([CFG, "h6", m, q["qid"], q["order"], s, a.depth, CAP])) for s in SEEDS for q in Q]
        jobs = [j for j in jobs if j[2] not in done]

        def one(j):
            q, s, key = j
            ids = c.prompt_ids(q["prompt_text"])
            fr, out, oids = c.gen(ids, int(sha([CFG, "h6", q["qid"], q["order"], s])[:7], 16), CAP)
            return dict(key=key, task="h6", model=m, P=a.depth, qid=q["qid"], dataset=q["dataset"], order=q["order"], seed=s,
                        gold=q["gold"], n_options=q["n_options"], n_prompt=len(ids), finish=fr, out=out, ids=oids,
                        n_gen=len(oids), closed=c.end_id in oids, n_reason=oids.index(c.end_id) if c.end_id in oids else len(oids))
        print(f"[h6 gen {m} p{a.depth}] todo={len(jobs)}", flush=True)
        run_pool(jobs, one, path, a.conc, f"h6 gen {m} p{a.depth}")
        return
    # prob
    qmap = {(q["qid"], q["order"]): q for q in Q}
    hdr = c.enc(HEADER[m]) if HEADER[m] else []
    srcs = []
    import glob
    for f in sorted(glob.glob(f"{OUT}/h6_{m}_p*.jsonl")):
        srcs += load_jsonl(f)
    path = f"{OUT}/h6prob_{m}_r{a.depth}.jsonl"
    done = {r["key"] for r in load_jsonl(path)}
    canon = {}

    def labels(K):
        if K not in canon:
            encs = [c.enc(CLOSE[m] + L) for L in LET[:K]]
            n = 0
            while all(len(e) > n for e in encs) and len({e[n] for e in encs}) == 1:
                n += 1
            canon[K] = (encs[0][:n], [e[n] for e in encs] if all(len(e) == n + 1 for e in encs) else None)
        return canon[K]
    jobs = []
    pids = {}
    for r in srcs:
        q = qmap[(r["qid"], r["order"])]
        ids = r["ids"]
        start = len(hdr) if hdr and ids[:len(hdr)] == hdr else 0
        reason = ids[start:r["n_reason"]]
        for cut in CUTS:
            for rep in ((0, 1) if int(sha(["h6rep", r["key"], cut]), 16) % 10 == 0 else (0,)):
                key = sha([CFG, "h6prob", r["key"], cut, a.depth, rep])
                if key in done:
                    continue
                jobs.append((r, q, cut, rep, key, start, reason))

    def one(j):
        r, q, cut, rep, key, start, reason = j
        rec = dict(key=key, model=m, reader=a.depth, src_P=r["P"], src_key=r["key"], qid=r["qid"], dataset=r["dataset"],
                   order=r["order"], seed=r["seed"], cut=cut, rep=rep, n_reason=len(reason), gold=q["gold"])
        if cut > 0 and len(reason) <= cut:
            return dict(rec, survived=False)
        k = (r["qid"], r["order"])
        if k not in pids:
            pids[k] = c.prompt_ids(q["prompt_text"])
        shared, lab = labels(q["n_options"])
        if lab is None:
            return dict(rec, survived=True, note="labels_split")
        ids = pids[k] + r["ids"][:start] + reason[:cut] + shared
        lps = c.label_lp(ids, lab)
        ok = [x for x in lps if x is not None]
        gi = LET.index(q["gold"])
        z = math.log(sum(math.exp(x) for x in ok)) if ok else None
        probs = [math.exp(x - z) if x is not None else 0.0 for x in lps] if ok else None
        others = [x for i, x in enumerate(lps) if i != gi and x is not None]
        return dict(rec, survived=True, label_lp=lps, missing=sum(x is None for x in lps),
                    margin=(lps[gi] - max(others)) if lps[gi] is not None and others else None,
                    gold_p=probs[gi] if probs else None,
                    entropy=-sum(p * math.log(p) for p in probs if p > 0) if probs else None,
                    argmax=LET[max(range(len(lps)), key=lambda i: lps[i] if lps[i] is not None else -1e9)])
    print(f"[h6 prob {m} r{a.depth}] sources={len(srcs)} todo={len(jobs)}", flush=True)
    run_pool(jobs, one, path, 64, f"h6 prob {m} r{a.depth}", every=2000)


if __name__ == "__main__":
    main()
