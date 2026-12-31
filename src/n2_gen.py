"""Phase N2 native-serving runner (Dory vLLM / TML SGLang; one server = one model x depth). Raw ids in and out;
restarts skip keys already written (resume by key). See n2_common for the design.

Tasks:
  w   writer traces, --set nat|syn|stress|pilot [--per N: first N per dataset in round-robin order] [--sub20: sub20 only]
      seed 14101, cap 8192, native template.
  c   continuations: reader = this server's depth; writers --writers (default S,D) of the same model; cut 512 on every
      item, --cuts 128,2048 restricted to sub20; --arms mask,shuffle,replay restricted to sub20 at cut 512; seeds
      14102 / 14103; 4096 new tokens. Writers that closed at or before the cut get no continuation (carried later).
  bash script/run_i.sh GPU PORT dory 4 n2w_dory4 'n2_gen.py --task w --set pilot' 'n2_gen.py --task w --set nat'
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n2_common import (CFG, GEN, HEADER, MAIN_CUT, READER_SEEDS, SD, SUFFIX, WRITER_CAP, WRITER_SEED, done_keys,  # noqa: E402
                       gen_seed, items, key, load_jsonl, mask_proposals, round_robin, shuffle_steps)


def writer_path(m, P, which):
    return f"{GEN}/w_{which}_{m}_p{P}.jsonl"


def cont_path(m, R):
    return f"{GEN}/c_{m}_r{R}.jsonl"


def writers(m, P, which="nat"):
    return {r["qid"]: r for r in load_jsonl(writer_path(m, P, which)) if r["seed"] == WRITER_SEED}


def build_prefix(arm, w, nh, cut, enc, dec, qid):
    """-> (prefix ids, info). clean: prompt + header + first `cut` reasoning ids. mask: same text with every explicit
    proposal masked (re-encoded). shuffle: blank-line steps shuffled (re-encoded). replay: clean ids truncated / extended
    to the masked arm's length (same-length clean replay; capped at the writer's reasoning end)."""
    body = w["ids"][nh:nh + cut]
    head = w["prompt_ids"] + w["ids"][:nh]
    if arm == "clean":
        return head + body, dict(n_body=len(body))
    txt = dec(body)
    if arm == "mask":
        t2, n = mask_proposals(txt)
        b2 = enc(t2) if n else body
        return head + b2, dict(n_body=len(b2), n_masked=n, len_mismatch=len(b2) - len(body))
    if arm == "shuffle":
        t2, nst, _ = shuffle_steps(txt, f"{qid}|{w['P']}")
        b2 = enc(t2)
        return head + b2, dict(n_body=len(b2), n_steps=nst, len_mismatch=len(b2) - len(body))
    if arm == "replay":
        t2, n = mask_proposals(txt)
        L = len(enc(t2)) if n else len(body)
        L = min(L, w["n_reason"] - nh)
        b2 = w["ids"][nh:nh + L]
        return head + b2, dict(n_body=len(b2), len_mismatch=len(b2) - len(body), n_masked_ref=n)
    raise ValueError(arm)


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend", "task"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--conc", type=int, default=192)
    ap.add_argument("--set", default="nat")
    ap.add_argument("--per", type=int, default=0, help="first N items per dataset (round-robin block)")
    ap.add_argument("--sub20", action="store_true")
    ap.add_argument("--writers", default="")
    ap.add_argument("--cuts", default=str(MAIN_CUT))
    ap.add_argument("--arms", default="clean")
    a = ap.parse_args()
    from g_gen_util import Client, run_pool
    os.makedirs(GEN, exist_ok=True)
    m, P = a.model, a.depth
    c = Client(m, a.backend, a.port)
    hdr = c.enc(HEADER[m]) if HEADER[m] else []
    tag = f"n2 {a.task} {a.set} {m} p{P}"
    jobs = []
    if a.task == "w":
        path = writer_path(m, P, a.set)
        Q = round_robin(items(a.set), a.per)
        if a.sub20:
            Q = [q for q in Q if q["sub20"]]
        done = done_keys(path)
        for q in Q:
            k = key("w", m, q["qid"], writer=P, seed=WRITER_SEED, budget=WRITER_CAP)
            if k not in done:
                jobs.append(dict(k=k, q=q))

        def one(j):
            q, t0 = j["q"], time.time()
            ids = c.prompt_ids(q["prompt_text"])
            sd = gen_seed("w", q["qid"], WRITER_SEED)     # shared across depths (paired by question)
            fr, out, oids = c.gen(ids, sd, WRITER_CAP)
            nh = len(hdr) if hdr and oids[:len(hdr)] == hdr else 0
            return dict(key=j["k"], cfg=CFG, task="w", set=a.set, model=m, P=P, qid=q["qid"], dataset=q["dataset"],
                        domain=q["domain"], group=q["group"], split=q["split"], sub20=q["sub20"], kind=q["kind"],
                        family=q.get("family"), length=q.get("length"), seed=WRITER_SEED, sampler_seed=sd,
                        budget=WRITER_CAP, gold=q["gold"], n_options=q["n_options"], n_prompt=len(ids), prompt_ids=ids,
                        finish=fr, out=out, ids=oids, n_gen=len(oids), n_header=nh, closed=c.end_id in oids,
                        n_reason=oids.index(c.end_id) if c.end_id in oids else len(oids), t_sec=round(time.time() - t0, 2))
    elif a.task == "c":
        path = cont_path(m, P)
        S, D = SD[m]
        wl = [int(x) for x in a.writers.split(",")] if a.writers else [S, D]
        W = {Pw: writers(m, Pw) for Pw in wl}
        cuts = [int(x) for x in a.cuts.split(",")]
        arms = a.arms.split(",")
        Q = round_robin(items("nat"), a.per)
        done = done_keys(path)
        skip = dict(closed_before_cut=0, missing_writer=0)
        for q in Q:
            for Pw in wl:
                w = W[Pw].get(q["qid"])
                if w is None:
                    skip["missing_writer"] += 1
                    continue
                nh = w["n_header"]
                for cut in cuts:
                    if cut != MAIN_CUT and not q["sub20"]:
                        continue
                    if w["n_reason"] - nh <= cut:
                        skip["closed_before_cut"] += 1
                        continue
                    for arm in arms:
                        if arm != "clean" and (not q["sub20"] or cut != MAIN_CUT):
                            continue
                        for s in READER_SEEDS:
                            k = key("c", m, q["qid"], writer=Pw, reader=P, seed=s, cut=cut, arm=arm, budget=SUFFIX)
                            if k not in done:
                                jobs.append(dict(k=k, q=q, w=w, nh=nh, cut=cut, arm=arm, s=s))
        print(f"[{tag}] skipped {skip}", flush=True)
        dec = lambda ids: c.tok.decode(ids, skip_special_tokens=False)

        def one(j):
            q, w, t0 = j["q"], j["w"], time.time()
            ids, info = build_prefix(j["arm"], w, j["nh"], j["cut"], c.enc, dec, q["qid"])
            sd = gen_seed("c", q["qid"], w["P"], j["cut"], j["arm"], j["s"])   # shared across readers
            fr, out, oids = c.gen(ids, sd, SUFFIX)
            return dict(key=j["k"], cfg=CFG, task="c", model=m, reader=P, writer=w["P"], qid=q["qid"], dataset=q["dataset"],
                        domain=q["domain"], group=q["group"], split=q["split"], sub20=q["sub20"], kind=q["kind"],
                        cut=j["cut"], arm=j["arm"], seed=j["s"], sampler_seed=sd, gold=q["gold"], n_options=q["n_options"],
                        n_prefix=len(ids), n_header=j["nh"], writer_key=w["key"], finish=fr, out=out, ids=oids,
                        n_gen=len(oids), closed=c.end_id in oids,
                        n_reason=oids.index(c.end_id) if c.end_id in oids else len(oids), t_sec=round(time.time() - t0, 2),
                        **info)
    else:
        raise SystemExit(a.task)
    print(f"[{tag}] todo={len(jobs)}", flush=True)
    t0 = time.time()
    fail = run_pool(jobs, one, path, a.conc, tag)
    print(f"[{tag}] wall_hours={(time.time() - t0) / 3600:.3f} jobs={len(jobs)}", flush=True)
    raise SystemExit(3 if fail else 0)


if __name__ == "__main__":
    main()
