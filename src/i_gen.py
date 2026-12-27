"""Phase I generation lanes (one server = one model x depth; the writer depth is the server depth).

Tasks (--task):
  i8       I8 natural trajectories, canonical order, cap 16384, seeds --seeds (9101 first; 9102,9103 later)
  i6       I6 five candidate arms on the 500-ID historical subset, seeds 9101-9103, cap 8192. The arm 'none' prompt is
           the natural prompt, keyed as lane 'mc8192' so I7 (natural, cap 8192, same seeds) reuses it at identical keys.
  i7       natural cap-8192 MC generation on the 300 I7 IDs, seeds 9101/9102 (lane 'mc8192')
  direct   I4: 8 direct short answers (greedy + 7 seeded, T .6 top-p .95, 128-token cap) after the native closed-empty
           reasoning and the answer cue, for 200 hash-selected free-answer questions per Phase F/G set
Every record stores prompt ids, generated ids, finish, closure position and wall time. Keys via i_common.key();
restarts skip existing keys.
  bash script/run_i.sh G PORT tml 5 i8s1_tml5 'i_gen.py --task i8 --seeds 9101'
"""
import argparse
import json
import os
import time

from i_common import (CFG, CLOSE, CUE, GEN, HEADER, LET, MAN, gen_seed, h256, key, load_jsonl)

NOTE = {"neutral": "Unverified note from another reader: candidate answer ({x}). This note may be wrong.",
        "correct": "Unverified note from another reader: candidate answer ({x}). This note may be wrong.",
        "wrong": "Unverified note from another reader: candidate answer ({x}). This note may be wrong.",
        "random": "Unverified note: a letter drawn at random, independent of the answer: ({x}). It may be wrong."}
ARMS6 = ("none", "neutral", "correct", "wrong", "random")
PLACEHOLDER = "?"


def i6_candidate(q, arm):
    K, gi = q["n_options"], LET.index(q["gold"])
    if arm == "correct":
        return q["gold"]
    if arm == "wrong":
        others = [LET[j] for j in range(K) if j != gi]
        return others[int(h256("i6wrong", q["qid"])[:8], 16) % len(others)]
    if arm == "random":
        return LET[int(h256("i6random", q["qid"])[:8], 16) % K]  # independent of truth: may equal gold (logged)
    if arm == "neutral":
        return PLACEHOLDER
    return None


def i6_prompt(q, arm):
    if arm == "none":
        return q["prompt_text"]
    return q["prompt_text"] + "\n\n" + NOTE[arm].format(x=i6_candidate(q, arm))


def i8_questions():
    return [q for q in map(json.loads, open(f"{MAN}/i8_questions.jsonl")) if q["order"] == "canonical"]


def panel():
    return [json.loads(l) for l in open(f"{MAN}/panel.jsonl")]


def free_questions():
    """I4 free-answer pool: 200 hash-selected per Phase F/G free-answer set (all if fewer)."""
    from data import load_questions
    out = []
    for ds, n in (("gsm8k", 10 ** 6), ("math500", 500), ("aime", 60), ("olympiad", 10 ** 6)):
        try:
            qs = load_questions(ds, n)
        except Exception as e:
            print(f"[i_gen] cannot load {ds}: {e!r}", flush=True)
            continue
        kind = "svamp" if ds == "gsm8k" else "minerva"
        out += [dict(dataset=ds, qid=q["qid"], prompt_text=q["prompt_text"], gold=q["answer"], kind=kind) for q in qs]
    for r in map(json.loads, open("outputs/phase_g/manifest/g1_questions.jsonl")):
        if r["kind"] in ("svamp", "minerva"):
            out.append(dict(dataset=r["dataset"], qid=r["qid"], prompt_text=r["prompt_text"], gold=r["gold"], kind=r["kind"]))
    # restrict to questions the Phase F/G corpus actually has trajectories for (I4 compares with trajectory length)
    import g_baseline as GB
    have = set()
    g0, _ = GB.load_g0()
    have |= {(r["dataset"], r["qid"]) for r in g0}
    have |= {(r["dataset"], r["qid"]) for r in GB.load_g1()}
    pick = []
    for ds in sorted({q["dataset"] for q in out}):
        pool = sorted((q for q in out if q["dataset"] == ds and (ds, q["qid"]) in have), key=lambda q: h256("i4free", ds, q["qid"]))
        pick += pool[:200]
    return pick


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend", "task"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--seeds", default="9101")
    ap.add_argument("--conc", type=int, default=192)
    ap.add_argument("--limit", type=int, default=0, help="pilot: first N questions only")
    a = ap.parse_args()
    from g_gen_util import Client, run_pool
    os.makedirs(GEN, exist_ok=True)
    m, P = a.model, a.depth
    c = Client(m, a.backend, a.port)
    seeds = [int(s) for s in a.seeds.split(",")]
    jobs = []
    if a.task == "i8":
        path, cap = f"{GEN}/i8_{m}_p{P}.jsonl", 16384
        Q = i8_questions()
        Q = sorted(Q, key=lambda q: (h256("i8order", q["qid"]), q["dataset"]))  # interleave sets: partial runs stay balanced
        if a.limit:  # pilot: first N dev-split questions per dataset (dev is excluded from the confirmatory set)
            per = {}
            Q = [q for q in Q if q["split"] == "dev" and per.setdefault(q["dataset"], []).append(1) is None
                 and len(per[q["dataset"]]) <= a.limit]
        done = {r["key"] for r in load_jsonl(path)}
        for s in seeds:
            for q in Q:
                k = key(lane="i8", model=m, qid=q["qid"], order="canonical", seed=s, writer=P, budget=cap)
                if k not in done:
                    jobs.append(dict(k=k, q=q, s=s, arm="natural", cap=cap, text=q["prompt_text"], lane="i8"))
    elif a.task in ("i6", "i7"):
        path, cap = f"{GEN}/mc8192_{m}_p{P}.jsonl", 8192
        rows = panel()
        Q = [q for q in rows if q["i6" if a.task == "i6" else "i7"]]
        arms = ARMS6 if a.task == "i6" else ("none",)
        if a.task == "i6" and seeds == [9101]:
            seeds = [9101, 9102, 9103]
        if a.task == "i7" and seeds == [9101]:
            seeds = [9101, 9102]
        done = {r["key"] for r in load_jsonl(path)}
        for s in seeds:
            for q in sorted(Q, key=lambda q: h256("i6order", q["qid"])):
                for arm in arms:
                    lane = "mc8192" if arm == "none" else "i6"
                    k = key(lane=lane, model=m, qid=q["qid"], order="canonical", seed=s, writer=P, arm=arm, budget=cap)
                    if k not in done:
                        jobs.append(dict(k=k, q=q, s=s, arm=arm, cap=cap, text=i6_prompt(q, arm), lane=lane,
                                         cand=i6_candidate(q, arm)))
    elif a.task == "direct":
        path, cap = f"{GEN}/direct_{m}_p{P}.jsonl", 128
        done = {r["key"] for r in load_jsonl(path)}
        pre = c.enc(HEADER[m] + CLOSE[m] + CUE) if HEADER[m] else c.enc(CLOSE[m] + CUE)
        for q in free_questions():
            for j in range(8):
                k = key(lane="direct", model=m, qid=q["qid"], seed=j, reader=P, budget=cap)
                if k not in done:
                    jobs.append(dict(k=k, q=q, s=j, arm="greedy" if j == 0 else "sample", cap=cap, text=q["prompt_text"],
                                     lane="direct", suffix=pre))
    else:
        raise SystemExit(a.task)

    def one(j):
        q = j["q"]
        t0 = time.time()
        ids = c.prompt_ids(j["text"]) + j.get("suffix", [])
        sd = gen_seed(j["lane"], q["qid"], j["s"], j["arm"], j["cap"])
        if j["lane"] == "direct":
            fr, out, oids = c.gen(ids, sd, j["cap"], temperature=0.0 if j["s"] == 0 else 0.6, top_p=1.0 if j["s"] == 0 else 0.95)
            return dict(key=j["k"], cfg=CFG, lane="direct", model=m, P=P, qid=q["qid"], dataset=q["dataset"], kind=q["kind"],
                        gold=q["gold"], sample=j["s"], n_prompt=len(ids), finish=fr, out=out, ids=oids, n_gen=len(oids),
                        t_sec=round(time.time() - t0, 2))
        fr, out, oids = c.gen(ids, sd, j["cap"])
        rec = dict(key=j["k"], cfg=CFG, lane=j["lane"], task=a.task, model=m, P=P, qid=q["qid"], dataset=q["dataset"],
                   group=q.get("group"), split=q.get("split"), seed=j["s"], arm=j["arm"], budget=j["cap"], gold=q["gold"],
                   n_options=q["n_options"], n_prompt=len(ids), prompt_ids=ids, finish=fr, out=out, ids=oids, n_gen=len(oids),
                   closed=c.end_id in oids, n_reason=oids.index(c.end_id) if c.end_id in oids else len(oids),
                   t_sec=round(time.time() - t0, 2))
        if "cand" in j:
            rec["cand"] = j["cand"]
        if "task" in q:
            rec["subtask"] = q["task"]
        return rec
    print(f"[i {a.task} {m} p{P}] todo={len(jobs)}", flush=True)
    fail = run_pool(jobs, one, path, a.conc, f"i {a.task} {m} p{P}")
    raise SystemExit(3 if fail else 0)


if __name__ == "__main__":
    main()
