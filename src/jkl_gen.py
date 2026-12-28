"""Phases J-L server lanes (one server = one model x depth). Raw ids in and out; restarts skip existing keys.

Tasks (--task):
  l1w    L1 writer traces on the fresh natural cohort (dev + blind), seed 12101, cap 16384, native template / effort.
  l2w    writer traces on the fresh synthetic cohort (L2 anchors use D-writer text; S kept for native comparisons),
         seed 12101, cap 8192.
  l1c    L1 common-reader continuations. Reader = this server's depth. For every fresh natural item and BOTH writers'
         seed-12101 traces: prefix = prompt ids + writer ids[: n_header + cut] (exact ids, re-prefilled per reader, no
         hidden state carried across the switch), suffix seeds 12102 / 12103, up to 4096 new tokens. Cut 512 on all
         items, 128 / 2048 on the frozen 25% subset. A writer that closed reasoning at or before the cut gets no
         continuation (its natural answer is carried at actual cost in the analysis). Dev only (--arms): 'filler'
         (length-matched neutral filler in place of the writer reasoning) and 'shuffle' (within-question shuffled
         step order, steps split on blank lines; re-encoded length logged).
  j1s    J1 server-side token scoring on the discovery panel: every stored trace (S, D, seed-2, middle writers) is
         teacher-forced at this reader depth with identical prompt + generated ids; per position the log-prob of the
         emitted token (raw logits, T = 1) and the top-20 alternatives. For y_t the score comes from position t-1.
         -> npz shards under outputs/phase_jkl/j1s/ (private).
  bash script/run_jkl.sh GPU PORT tml 5 TAG 'jkl_gen.py --task l1w'
"""
import argparse
import json
import os
import random
import time

import numpy as np

from jkl_common import (CFG, GEN, L1_CUTS, L1_MAIN_CUT, L1_SUFFIX, MAN, OUT, SD, SEEDS, WRITER_CAP, done_keys, gen_seed,
                        h256, key, ledger, load_jsonl)

FILLER = "Let me keep thinking about this carefully. "


def fresh_natural():
    return [json.loads(l) for l in open(f"{MAN}/fresh_natural.jsonl")]


def fresh_synth():
    return [json.loads(l) for l in open(f"{MAN}/fresh_synth.jsonl")]


def sub25(qid):
    return int(h256("jkl_l1_sub25", qid)[:8], 16) % 4 == 0


def writer_rows(m, P, task="l1w"):
    return {r["qid"]: r for r in load_jsonl(f"{GEN}/{task}_{m}_p{P}.jsonl") if r["seed"] == SEEDS[0]}


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend", "task"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--conc", type=int, default=192)
    ap.add_argument("--limit", type=int, default=0, help="pilot: first N dev items per dataset / cell")
    ap.add_argument("--arms", default="clean")
    ap.add_argument("--cuts", default="")
    ap.add_argument("--split", default="", help="restrict to dev or blind")
    ap.add_argument("--roles", default="main,seed2,middle")
    a = ap.parse_args()
    from g_gen_util import Client, run_pool
    os.makedirs(GEN, exist_ok=True)
    m, P = a.model, a.depth
    c = Client(m, a.backend, a.port)
    tag = f"jkl {a.task} {m} p{P}"
    jobs = []
    ledger("start", a.task, model=m, depth=P, limit=a.limit)

    def pilot_filter(Q, cellf):
        if not a.limit:
            return Q
        per = {}
        return [q for q in Q if q["split"] == "dev" and per.setdefault(cellf(q), []).append(1) is None
                and len(per[cellf(q)]) <= a.limit]

    if a.task in ("l1w", "l2w"):
        path = f"{GEN}/{a.task}_{m}_p{P}.jsonl"
        cap = WRITER_CAP if a.task == "l1w" else 8192
        if a.task == "l1w":
            Q = fresh_natural()
            Q = pilot_filter(Q, lambda q: q["dataset"])
        else:
            Q = [dict(qid=r["qid"], dataset=f"h2_{r['family']}_{r['length']}", family=r["family"], length=r["length"],
                      split=r["split"], prompt_text=r["worlds"]["A"]["prompt_text"], gold=r["worlds"]["A"]["gold"],
                      n_options=4, kind="mc", group=r["base"]) for r in fresh_synth()]
            Q = pilot_filter(Q, lambda q: q["dataset"])
        if a.split:
            Q = [q for q in Q if q["split"] == a.split]
        Q = sorted(Q, key=lambda q: h256("jkl_order", q["qid"]))  # interleave sets: partial runs stay balanced
        done = done_keys(path)
        for q in Q:
            k = key(lane=a.task, model=m, dataset=q["dataset"], qid=q["qid"], order="canonical", writer=P, seed=SEEDS[0],
                    config=cap)
            if k not in done:
                jobs.append(dict(k=k, q=q, cap=cap))

        def one(j):
            q, t0 = j["q"], time.time()
            ids = c.prompt_ids(q["prompt_text"])
            sd = gen_seed(a.task, q["qid"], SEEDS[0])   # shared across depths (paired by question)
            fr, out, oids = c.gen(ids, sd, j["cap"])
            return dict(key=j["k"], cfg=CFG, task=a.task, model=m, P=P, qid=q["qid"], dataset=q["dataset"],
                        group=q.get("group"), split=q.get("split"), seed=SEEDS[0], sampler_seed=sd, budget=j["cap"],
                        gold=q["gold"], n_options=q["n_options"], n_prompt=len(ids), prompt_ids=ids, finish=fr, out=out,
                        ids=oids, n_gen=len(oids), closed=c.end_id in oids,
                        n_reason=oids.index(c.end_id) if c.end_id in oids else len(oids), t_sec=round(time.time() - t0, 2))
    elif a.task == "l1c":
        path = f"{GEN}/l1c_{m}_r{P}.jsonl"
        from jkl_common import HEADER
        hdr = c.enc(HEADER[m]) if HEADER[m] else []
        Q = {q["qid"]: q for q in fresh_natural()}
        W = {Pw: writer_rows(m, Pw) for Pw in SD[m]}
        cuts = [int(x) for x in a.cuts.split(",")] if a.cuts else list(L1_CUTS)
        arms = a.arms.split(",")
        done = done_keys(path)
        skipped = dict(closed_before_cut=0, missing_writer=0)
        for qid, q in sorted(Q.items(), key=lambda kv: h256("jkl_order", kv[0])):
            if a.split and q["split"] != a.split:
                continue
            for Pw in SD[m]:
                w = W[Pw].get(qid)
                if w is None:
                    skipped["missing_writer"] += 1
                    continue
                nh = len(hdr) if hdr and w["ids"][:len(hdr)] == hdr else 0
                for cut in cuts:
                    if cut != L1_MAIN_CUT and not sub25(qid):
                        continue
                    if w["n_reason"] - nh <= cut:
                        skipped["closed_before_cut"] += 1
                        continue
                    for arm in arms:
                        if arm != "clean" and (q["split"] != "dev" or cut != L1_MAIN_CUT):
                            continue
                        for s in SEEDS[1:]:
                            k = key(lane="l1c", model=m, dataset=q["dataset"], qid=qid, writer=Pw, reader=P, seed=s, cut=cut,
                                    arm=arm, config=L1_SUFFIX)
                            if k not in done:
                                jobs.append(dict(k=k, q=q, w=w, nh=nh, cut=cut, arm=arm, s=s))
        print(f"[{tag}] skipped {skipped}", flush=True)

        def prefix(j):
            w, nh, cut = j["w"], j["nh"], j["cut"]
            body = w["ids"][nh:nh + cut]
            if j["arm"] == "clean":
                return w["prompt_ids"] + w["ids"][:nh] + body, None
            if j["arm"] == "filler":
                f = c.enc(FILLER * (cut // 4 + 8))[:cut]
                return w["prompt_ids"] + w["ids"][:nh] + f, dict(n_arm_tokens=len(f))
            if j["arm"] == "shuffle":
                txt = c.tok.decode(body, skip_special_tokens=False)
                steps = [s for s in txt.split("\n\n")]
                tail = steps.pop() if len(steps) > 1 else ""
                rng = random.Random(int(h256("jkl_shuffle", j["q"]["qid"], w["P"])[:8], 16))
                rng.shuffle(steps)
                t2 = "\n\n".join(steps + ([tail] if tail else []))
                b2 = c.enc(t2)
                return w["prompt_ids"] + w["ids"][:nh] + b2, dict(n_arm_tokens=len(b2), n_steps=len(steps) + bool(tail))
            raise ValueError(j["arm"])

        def one(j):
            q, w, t0 = j["q"], j["w"], time.time()
            ids, extra = prefix(j)
            sd = gen_seed("l1c", q["qid"], w["P"], j["cut"], j["arm"], j["s"])  # shared across readers
            fr, out, oids = c.gen(ids, sd, L1_SUFFIX)
            rec = dict(key=j["k"], cfg=CFG, task="l1c", model=m, reader=P, writer=w["P"], qid=q["qid"], dataset=q["dataset"],
                       group=q.get("group"), split=q["split"], cut=j["cut"], arm=j["arm"], seed=j["s"], sampler_seed=sd,
                       gold=q["gold"], n_options=q["n_options"], n_prefix=len(ids), n_header=j["nh"],
                       writer_key=w["key"], finish=fr, out=out, ids=oids, n_gen=len(oids), closed=c.end_id in oids,
                       n_reason=oids.index(c.end_id) if c.end_id in oids else len(oids), t_sec=round(time.time() - t0, 2))
            if extra:
                rec.update(extra)
            return rec
    elif a.task == "j1s":
        outdir = f"{OUT}/j1s/{m}_r{P}"
        os.makedirs(outdir, exist_ok=True)
        path = f"{outdir}/index.jsonl"
        roles = set(a.roles.split(","))
        T = [t for t in load_jsonl(f"{MAN}/discovery_traces_{m}.jsonl") if t["role"] in roles]
        if a.limit:
            T = T[:a.limit]
        done = done_keys(path)
        for t in T:
            k = key(lane="j1s", model=m, dataset=t["dataset"], qid=t["qid"], writer=t["writer"], reader=P, seed=t["seed"],
                    arm=t["role"])
            if k not in done:
                jobs.append(dict(k=k, t=t))
        topk = 20

        def one(j):
            t, t0 = j["t"], time.time()
            ids = t["prompt_ids"] + t["ids"]
            start = len(t["prompt_ids"])
            lp, top = c.seq_lp_top(ids, start, topk)
            fn = f"{outdir}/{j['k']}.npz"
            np.savez_compressed(fn, lp=np.asarray(lp, np.float32),
                                top_ids=np.asarray([[i for i, _ in r] + [-1] * (topk - len(r)) for r in top], np.int32),
                                top_lp=np.asarray([[v for _, v in r] + [np.nan] * (topk - len(r)) for r in top], np.float16))
            return dict(key=j["k"], cfg=CFG, task="j1s", model=m, reader=P, writer=t["writer"], role=t["role"], seed=t["seed"],
                        qid=t["qid"], dataset=t["dataset"], n_prompt=start, n=len(lp), file=os.path.basename(fn),
                        sum_lp=float(np.sum(lp)), t_sec=round(time.time() - t0, 2))
    else:
        raise SystemExit(a.task)

    print(f"[{tag}] todo={len(jobs)}", flush=True)
    fail = run_pool(jobs, one, path, a.conc, tag)
    ledger("done" if not fail else "error", a.task, model=m, depth=P, n=len(jobs), failed=fail)
    raise SystemExit(3 if fail else 0)


if __name__ == "__main__":
    main()
