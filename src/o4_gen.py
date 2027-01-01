"""Phase O lane D, O4 native-serving runner (Dory vLLM / TML SGLang; one server = one model x depth). Raw ids in and
out; restarts skip keys already written (resume by key). Design in o4_common.

Tasks:
  w  writers at this server's depth, --which blind|dev|pilot [--per N]; seed 15100, cap 2048, native template, no hint.
  c  continuations, reader = this server's depth, writers S and D of the same model; --cuts 128[,256,512]
     --arms correct,neutral[,sham] (cuts other than 128 and the sham arm only on sub20); seeds 15101 / 15102.
     Writers that closed at or before the cut get no continuation (their outcome is carried by o4_stats).
  bash script/run_i.sh GPU PORT dory 4 o4w_dory4 'o4_gen.py --task w --which dev'
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from o4_common import (CFG, GEN, HEADER, MAIN_CUT, SD, SUFFIX_SEEDS, WRITER_CAP, WRITER_SEED, block, build_prefix,  # noqa: E402
                       cont_path, done_keys, items, key, live, plan, suffix_cap, suffix_seed, writer_path, writer_seed,
                       writers)


def writer_jobs(m, P, which, per):
    path = writer_path(m, P, which)
    done = done_keys(path)
    jobs = []
    for q in block(items(which), per):
        k = key("w", m, q["qid"], writer=P, seed=WRITER_SEED, budget=WRITER_CAP)
        if k not in done:
            jobs.append(dict(k=k, q=q))
    return path, jobs


def cont_jobs(m, R, which, per, cuts, arms, W=None, repeat=0):
    """Job list for reader R (shared by the Ouro runner). W: {writer depth: {qid: rec}}. repeat > 0: the first
    `repeat` jobs again (same keys / seeds) into a separate *_repeat.jsonl file (repeat-noise check on dev)."""
    S, D = SD[m]
    W = W or {P: writers(m, P, which) for P in (S, D)}
    path = cont_path(m, R, which)
    if repeat:
        path = path.replace(".jsonl", "_repeat.jsonl")
    done = done_keys(path)
    jobs, skip = [], dict(missing_writer=0, closed_before_cut=0)
    for q in block(items(which), per):
        if any(q["qid"] not in W[P] for P in (S, D)):
            skip["missing_writer"] += 1
            continue
        for cut, arm in plan(q, cuts, arms):
            for Pw in (S, D):
                w = W[Pw][q["qid"]]
                if not live(w, cut):
                    skip["closed_before_cut"] += 1
                    continue
                for s in SUFFIX_SEEDS:
                    k = key("c", m, q["qid"], writer=Pw, reader=R, seed=s, cut=cut, arm=arm, budget=suffix_cap(w, cut))
                    if k not in done:
                        jobs.append(dict(k=k, q=q, w=w, cut=cut, arm=arm, s=s, seed=suffix_seed(q["qid"], Pw, cut, s),
                                         cap=suffix_cap(w, cut)))
    if repeat:
        jobs = jobs[:max(0, repeat - len(done))]
    return path, jobs, skip


def wrec(m, P, which, q, ids, sd, fr, out, oids, nh, end_id, t0, **extra):
    return dict(key=key("w", m, q["qid"], writer=P, seed=WRITER_SEED, budget=WRITER_CAP), cfg=CFG, task="w", which=which,
                model=m, P=P, qid=q["qid"], dataset=q["dataset"], domain=q["domain"], group=q["group"], split=q["split"],
                sub20=q["sub20"], sub25=q["sub25"], rank=q["rank"], kind=q["kind"], seed=WRITER_SEED, sampler_seed=sd,
                budget=WRITER_CAP, gold=q["gold"], n_options=q["n_options"], n_prompt=len(ids), prompt_ids=ids, finish=fr,
                out=out, ids=oids, n_gen=len(oids), n_header=nh, closed=end_id in oids,
                n_reason=oids.index(end_id) if end_id in oids else len(oids), t_sec=round(time.time() - t0, 2), **extra)


def crec(m, R, which, j, ids, info, fr, out, oids, end_id, t0, **extra):
    q, w = j["q"], j["w"]
    return dict(key=j["k"], cfg=CFG, task="c", which=which, model=m, reader=R, writer=w["P"], qid=q["qid"],
                dataset=q["dataset"], domain=q["domain"], group=q["group"], split=q["split"], sub20=q["sub20"],
                rank=q["rank"], kind=q["kind"], cut=j["cut"], arm=j["arm"], seed=j["s"], sampler_seed=j["seed"],
                gold=q["gold"], n_options=q["n_options"], n_prefix=len(ids), n_header=w["n_header"], writer_key=w["key"],
                cap=j["cap"], finish=fr, out=out, ids=oids, n_gen=len(oids), closed=end_id in oids,
                n_reason=oids.index(end_id) if end_id in oids else len(oids), t_sec=round(time.time() - t0, 2), **info,
                **extra)


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend", "task"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--conc", type=int, default=192)
    ap.add_argument("--which", default="blind")
    ap.add_argument("--per", type=int, default=0, help="first N items per dataset (balanced block)")
    ap.add_argument("--cuts", default=str(MAIN_CUT))
    ap.add_argument("--arms", default="correct,neutral")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--repeat", type=int, default=0)
    a = ap.parse_args()
    from g_gen_util import Client, run_pool
    os.makedirs(GEN, exist_ok=True)
    m, P = a.model, a.depth
    c = Client(m, a.backend, a.port)
    hdr = c.enc(HEADER[m]) if HEADER[m] else []
    tag = f"o4 {a.task} {a.which} {m} p{P}"
    if a.task == "w":
        path, jobs = writer_jobs(m, P, a.which, a.per)

        def one(j):
            q, t0 = j["q"], time.time()
            ids = c.prompt_ids(q["prompt_text"])
            sd = writer_seed(q["qid"])
            fr, out, oids = c.gen(ids, sd, WRITER_CAP)
            nh = len(hdr) if hdr and oids[:len(hdr)] == hdr else 0
            return wrec(m, P, a.which, q, ids, sd, fr, out, oids, nh, c.end_id, t0)
    elif a.task == "c":
        path, jobs, skip = cont_jobs(m, P, a.which, a.per, [int(x) for x in a.cuts.split(",")], a.arms.split(","),
                                     repeat=a.repeat)
        print(f"[{tag}] skipped {skip}", flush=True)

        def one(j):
            t0 = time.time()
            ids, info = build_prefix(j["q"], j["arm"], j["w"], j["cut"], c.enc)
            fr, out, oids = c.gen(ids, j["seed"], j["cap"])
            return crec(m, P, a.which, j, ids, info, fr, out, oids, c.end_id, t0)
    else:
        raise SystemExit(a.task)
    if a.limit:
        jobs = jobs[:a.limit]
    print(f"[{tag}] todo={len(jobs)}", flush=True)
    t0 = time.time()
    fail = run_pool(jobs, one, path, a.conc, tag)
    print(f"[{tag}] wall_hours={(time.time() - t0) / 3600:.3f} jobs={len(jobs)}", flush=True)
    raise SystemExit(3 if fail else 0)


if __name__ == "__main__":
    main()
