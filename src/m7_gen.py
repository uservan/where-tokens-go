"""Phase M7 D-writer traces on the fresh panel (serving runtime = the validated writer runtime of every earlier phase).

One server = one model at its deepest native depth D. Native template / effort, T .6, top-p .95, writer seed 13100
(per-question sampler seed derived from it). Synthetic cap 8192; natural cap 1024 (natural sites sit at 256 reasoning
tokens, so the writer only has to pass that point). Raw ids in and out; restarts skip existing keys.
  bash script/run_i.sh GPU PORT dory 4 TAG 'm7_gen.py --limit 4' 'm7_gen.py'
"""
import argparse
import os
import time

from jkl_common import SD
from m7_common import CFG, GEN, NAT_WRITER_CAP, SYN_WRITER_CAP, WRITER_SEED, done_keys, gen_seed, h256, key, panel_natural, panel_synth


def questions():
    Q = [dict(qid=r["qid"], kind="synth", dataset=f"h2_{r['family']}_{r['length']}", family=r["family"], length=r["length"],
              split=r["split"], prompt_text=r["worlds"]["A"]["prompt_text"], gold=r["worlds"]["A"]["gold"], n_options=4,
              group=r["base"], cap=SYN_WRITER_CAP) for r in panel_synth()]
    Q += [dict(qid=r["qid"], kind="natural", dataset=r["dataset"], split=r["split"], prompt_text=r["prompt_text"],
               gold=r["gold"], n_options=r["n_options"], group=r["group"], cap=NAT_WRITER_CAP) for r in panel_natural()]
    return Q


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--conc", type=int, default=192)
    ap.add_argument("--limit", type=int, default=0, help="pilot: first N dev items per dataset / cell")
    a = ap.parse_args()
    from g_gen_util import Client, run_pool
    m, P = a.model, a.depth
    assert P == SD[m][1], "M7 writers are D writers"
    os.makedirs(GEN, exist_ok=True)
    c = Client(m, a.backend, a.port)
    path = f"{GEN}/m7w_{m}_p{P}.jsonl"
    Q = questions()
    if a.limit:
        per = {}
        Q = [q for q in Q if q["split"] == "dev" and per.setdefault(q["dataset"], []).append(1) is None
             and len(per[q["dataset"]]) <= a.limit]
    Q = sorted(Q, key=lambda q: h256("m7_order", q["qid"]))
    done = done_keys(path)
    jobs = []
    for q in Q:
        k = key(lane="m7w", model=m, qid=q["qid"], writer=P, seed=WRITER_SEED, config=q["cap"])
        if k not in done:
            jobs.append(dict(k=k, q=q))

    def one(j):
        q, t0 = j["q"], time.time()
        ids = c.prompt_ids(q["prompt_text"])
        sd = gen_seed("m7w", q["qid"], WRITER_SEED)
        fr, out, oids = c.gen(ids, sd, q["cap"])
        return dict(key=j["k"], cfg=CFG, task="m7w", model=m, P=P, qid=q["qid"], kind=q["kind"], dataset=q["dataset"],
                    family=q.get("family"), length=q.get("length"), group=q["group"], split=q["split"], seed=WRITER_SEED,
                    sampler_seed=sd, budget=q["cap"], gold=q["gold"], n_options=q["n_options"], n_prompt=len(ids),
                    prompt_ids=ids, finish=fr, out=out, ids=oids, n_gen=len(oids), closed=c.end_id in oids,
                    n_reason=oids.index(c.end_id) if c.end_id in oids else len(oids), t_sec=round(time.time() - t0, 2))
    tag = f"m7w {m} p{P}"
    print(f"[{tag}] todo={len(jobs)}", flush=True)
    fail = run_pool(jobs, one, path, a.conc, tag)
    raise SystemExit(3 if fail else 0)


if __name__ == "__main__":
    main()
