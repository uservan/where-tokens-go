"""Phase N1 serving-side work (one native server = one model at one depth; run through script/run_i.sh).

--task gen     writer traces of the 160 N1 pool items at this depth (native template, T .6, top-p .95, cap 8192,
               writer seed 14191, per-item sampler seed). -> outputs/phase_n/n1/gen/{m}_p{P}.jsonl
--task select  deterministic prefix selection (n1_common.select_prefixes; outcome-free) -> prefixes/{m}_p{P}.jsonl
--task score   teacher-forced serving reference of every prefix: log p of each generated prefix token and the top-20
               at its predicting position (T = 1, raw). --rep a (concurrency 32) and --rep b (concurrency 1) give the
               reference's own same-path noise. -> ref/{m}_p{P}_{rep}/{key}.npz + index.jsonl
  bash script/run_i.sh GPU PORT dory 4 TAG 'n1_serve.py --task gen' 'n1_serve.py --task select' 'n1_serve.py --task score --rep a'
"""
import argparse
import json
import os
import sys
import time

import numpy as np

from n1_common import (GEN_CAP, OUT, WRITER_SEED, append_jsonl, done_keys, gen_path, gen_seed, key, load_jsonl, panel,
                       prefix_ids, prefix_path, select_prefixes, wjson)


def task_gen(c, a):
    m, P = a.model, a.depth
    path = gen_path(m, P)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    done = done_keys(path)
    Q = panel()
    if a.limit:
        Q = Q[:a.limit]
    jobs = []
    for q in Q:
        k = key(lane="n1w", model=m, depth=P, qid=q["qid"], seed=WRITER_SEED, cap=GEN_CAP)
        if k not in done:
            jobs.append(dict(k=k, q=q))
    from g_gen_util import run_pool

    def one(j):
        q, t0 = j["q"], time.time()
        ids = c.prompt_ids(q["prompt_text"])
        sd = gen_seed("n1w", m, P, q["qid"], WRITER_SEED)
        fr, out, oids = c.gen(ids, sd, GEN_CAP)
        return dict(key=j["k"], model=m, P=P, qid=q["qid"], task=q["task"], seed=WRITER_SEED, sampler_seed=sd,
                    prompt_ids=ids, finish=fr, ids=oids, n_gen=len(oids), closed=c.end_id in oids,
                    t_sec=round(time.time() - t0, 2))
    print(f"[n1 gen {m} p{P}] todo={len(jobs)}", flush=True)
    t0 = time.time()
    fail = run_pool(jobs, one, path, a.conc, f"n1 gen {m} p{P}")
    print(f"[n1 gen {m} p{P}] done in {(time.time() - t0) / 60:.1f} min", flush=True)
    return 3 if fail else 0


def task_select(a):
    m, P = a.model, a.depth
    rows = load_jsonl(gen_path(m, P))
    byq = {}
    for r in rows:
        byq.setdefault(r["qid"], r)
    if len(byq) < len(panel()) and not a.limit:
        print(f"[n1 select {m} p{P}] only {len(byq)} traces - refusing to freeze", flush=True)
        return 3
    p = prefix_path(m, P)
    if os.path.exists(p):
        print(f"[n1 select {m} p{P}] frozen already", flush=True)
        return 0
    out, short = select_prefixes(m, P, list(byq.values()))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w") as fh:
        for r in out:
            r["key"] = key(lane="n1pref", model=m, depth=P, qid=r["qid"], cut=r["cut"])
            fh.write(json.dumps(r) + "\n")
    os.replace(p + ".tmp", p)
    wjson(f"{OUT}/prefixes/{m}_p{P}_summary.json", dict(n=len(out), shortfall=short,
                                                        n_gen_hist={b: sum(r["bin"] == b for r in out) for b in sorted({r["bin"] for r in out})}))
    print(f"[n1 select {m} p{P}] {len(out)} prefixes shortfall={short}", flush=True)
    return 0


def task_score(c, a):
    from g_gen_util import run_pool
    m, P = a.model, a.depth
    G = {r["qid"]: r for r in load_jsonl(gen_path(m, P))}
    Pf = load_jsonl(prefix_path(m, P))
    od = f"{OUT}/ref/{m}_p{P}_{a.rep}"
    os.makedirs(od, exist_ok=True)
    path = f"{od}/index.jsonl"
    done = done_keys(path)
    jobs = [dict(k=p["key"], p=p) for p in Pf if p["key"] not in done]
    conc = 32 if a.rep == "a" else 1

    def one(j):
        p = j["p"]
        g = G[p["qid"]]
        ids = prefix_ids(g, p)
        n0 = len(g["prompt_ids"])
        lp, top = c.seq_lp_top(ids, n0, 20)
        np.savez_compressed(f"{od}/{j['k']}.npz", lp=np.asarray(lp, np.float32),
                            top_ids=np.asarray([[i for i, _ in r] + [-1] * (20 - len(r)) for r in top], np.int32),
                            top_lp=np.asarray([[v for _, v in r] + [np.nan] * (20 - len(r)) for r in top], np.float32))
        return dict(key=j["k"], qid=p["qid"], n=len(lp), rep=a.rep, conc=conc)
    print(f"[n1 score {m} p{P} {a.rep}] todo={len(jobs)}", flush=True)
    fail = run_pool(jobs, one, path, conc, f"n1 score {m} p{P} {a.rep}")
    return 3 if fail else 0


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend", "task"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--conc", type=int, default=160)
    ap.add_argument("--rep", default="a")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    if a.task == "select":
        return task_select(a)
    from g_gen_util import Client
    c = Client(a.model, a.backend, a.port)
    return {"gen": task_gen, "score": task_score}[a.task](c, a)


if __name__ == "__main__":
    sys.exit(main())
