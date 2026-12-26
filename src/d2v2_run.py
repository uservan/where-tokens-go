"""Phase D expansion, D2 (docs/phase-d-expansion.md §3.3): shared-prefix continuation on the frozen v2 frame.

Same generation protocol as src/d2_run.py (prefix = prompt + reasoning opener + source reasoning ids[:k], reasoning left
open, T=0.6 top-p 0.95, budget 32768 - k, seed shared by both continuation depths), plus:
  * explicit question manifest: outputs/phase_d_v2/frame/frame_questions.jsonl, ordered by d2_prio
    (--select w1 = wave-1 items, full = every frame item, smoke = first 5 per dataset)
  * sites: f=0 once (source 1) + .25/.75 from each source, one seed ("core"); for d2_prio < 50 also
    .10/.50/.90 and offsets 128/512/1024 ("dense"); for d2_prio < 20 replicates 0-2
  * versioned resume key over (model, revision, dataset, qid, exact prefix hash, source, continuation depth, actual seed,
    budget, decoding config, backend); old pilot rows (outputs/phase_d/d2) are reused ONLY when this key matches exactly
  * resumable shards by qid hash.

  python src/d2v2_run.py --model tml --backend sglang --port P --depth 5 --datasets gpqa,olympiad,math500 \
      --select w1 --shard 0 --nshard 2 --out outputs/phase_d_v2/d2
"""
import argparse
import concurrent.futures as cf
import glob
import hashlib
import json
import os
import threading
import time

import requests
from transformers import AutoTokenizer

from c_run import sha
from force_answer import DEEP, prefix_text
from loops import MODELS
from v3_frame import RAW_DIRS, reasoning_of

CORE = [0.0, 0.25, 0.75]
DENSE = [0.1, 0.5, 0.9]
OFFSETS = [128, 512, 1024]
CAP = 32768
DECODE = "T0.6_p0.95_topk-none"
OLD = "outputs/phase_d/d2"


def v2key(m, rev, ds, q, prefix_hash, s, P, seed, budget, backend):
    return sha([m, rev, ds, q, prefix_hash, s, P, seed, budget, DECODE, backend])


def qshard(q, n):
    return int(hashlib.sha1(q.encode()).hexdigest(), 16) % n


def select(frame, datasets, mode):
    out = []
    for ds in datasets:
        rows = sorted((r for r in frame if r["dataset"] == ds), key=lambda r: r["d2_prio"])
        if mode == "w1":
            rows = [r for r in rows if r["d2_w1"]]
        elif mode == "w1seeds":  # extra replicates 1-2 at core sites on wave-1 NEW items (after full coverage)
            rows = [r for r in rows if r["d2_w1"] and not r["d2_pilot"]]
        elif mode == "full3":  # Phase F: every frame item, core sites, replicates 0-2 (rep 0 normally reused)
            pass
        elif mode == "smoke":
            rows = rows[:5]
        out += rows
    return out


def sites_for(r, n1, nD, D, core_only=False):
    dense = r["d2_prio"] < 50 and r["d2_w1"] and not core_only
    nrep = 3 if (r["d2_prio"] < 20 and r["d2_w1"]) or core_only else 1
    out = []
    for s, n in ((1, n1), (D, nD)):
        for f in CORE + (DENSE if dense else []):
            if f == 0 and s != 1:
                continue
            out.append((s, f"frac_{int(f * 100)}", int(round(f * n))))
        if dense:
            for o in OFFSETS:
                if n1 > o and nD > o:
                    out.append((s, f"off_{o}", o))
    seen, uniq = set(), []
    for s, site, k in out:  # site deduplication: an identical (source, k) prefix is generated once
        if (s, k) not in seen:
            seen.add((s, k))
            uniq.append((s, site, k))
    return uniq, nrep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--backend", choices=["sglang", "vllm"], required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--datasets", default="gpqa,olympiad,math500")
    ap.add_argument("--select", default="w1", choices=["w1", "full", "smoke", "w1seeds", "full3"])
    ap.add_argument("--frame", default="outputs/phase_d_v2/frame/frame_questions.jsonl")
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--nshard", type=int, default=1)
    ap.add_argument("--concurrency", type=int, default=128)
    ap.add_argument("--sub", type=int, default=0)
    ap.add_argument("--nsub", type=int, default=1)
    ap.add_argument("--done_dirs", default="", help="comma list of earlier v2 output dirs whose exact keys are skipped")
    ap.add_argument("--dry", action="store_true", help="count jobs and reuse only")
    ap.add_argument("--out", required=True)
    ap.add_argument("--save_ids", action="store_true", help="store raw generated token ids (Phase F runs)")
    a = ap.parse_args()
    m, D, P = a.model, DEEP[a.model], a.depth
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    enc = lambda s: tok(s, add_special_tokens=False)["input_ids"]
    from data import load_questions
    pre, _ = prefix_text(m, "\x00").split("\x00")
    pre_ids = enc(pre)
    frame = [json.loads(l) for l in open(a.frame)]
    rows = [r for r in select(frame, a.datasets.split(","), a.select) if qshard(r["qid"], a.nshard) == a.shard]
    sel = {(r["dataset"], r["qid"]): r for r in rows}
    prompts = {}
    for ds in {d for d, _ in sel}:
        for q in load_questions(ds, 1000 if ds == "mmlupro" else 10 ** 6):
            if (ds, q["qid"]) in sel:
                assert q["prompt_hash"] == sel[(ds, q["qid"])]["prompt_hash"], q["qid"]
                prompts[(ds, q["qid"])] = enc(tok.apply_chat_template([{"role": "user", "content": q["prompt_text"]}],
                                                                      tokenize=False, add_generation_prompt=True))
    trace, src_trunc = {}, {}
    for d in RAW_DIRS:
        for fn in sorted(os.listdir(d)):
            if fn.startswith(f"{m}_"):
                for l in open(os.path.join(d, fn)):
                    r = json.loads(l)
                    k = (r["dataset"], r["qid"])
                    if r["seed"] == 42 and k in sel and r["passes"] in (1, D) and (k, r["passes"]) not in trace:
                        txt, tr = reasoning_of(m, r["raw"])
                        trace[(k, r["passes"])] = enc(txt)
                        src_trunc[(k, r["passes"])] = tr
    v3 = {}
    if os.path.exists(f"outputs/prob_v3/frame_{m}_questions.jsonl"):
        v3 = {(r["dataset"], r["qid"]): r for r in map(json.loads, open(f"outputs/prob_v3/frame_{m}_questions.jsonl"))}
    os.makedirs(a.out, exist_ok=True)
    path = f"{a.out}/{m}_cont{P}.s{a.shard}of{a.nshard}.jsonl"
    if a.nsub > 1:  # split a shard further (e.g. to move work off a throttled GPU); keys stay identical
        rows_sub = {k for k in sel if int(hashlib.sha1(("sub" + k[1]).encode()).hexdigest(), 16) % a.nsub == a.sub}
        sel = {k: v for k, v in sel.items() if k in rows_sub}
        path = f"{a.out}/{m}_cont{P}.s{a.shard}of{a.nshard}.sub{a.sub}of{a.nsub}.jsonl"
    done = {json.loads(l)["key2"] for l in open(path)} if os.path.exists(path) else set()
    prior = set()  # exact keys already generated in earlier v2 runs (not copied: the analysis reads those dirs directly)
    for d in a.done_dirs.split(",") if a.done_dirs else []:
        for f in sorted(glob.glob(f"{d}/{m}_cont{P}.*jsonl")):
            prior |= {json.loads(l)["key2"] for l in open(f)}
    done |= prior
    jobs, missing = {}, 0
    for (ds, q), qr in sel.items():
        if ((ds, q), 1) not in trace or ((ds, q), D) not in trace:
            missing += 1
            continue
        ids = {s: trace[((ds, q), s)] for s in (1, D)}
        if (ds, q) in v3:
            for s in (1, D):
                assert sha(ids[s]) == v3[(ds, q)][f"ids_hash_{s}"], (q, s)
        sites, nrep = sites_for(qr, len(ids[1]), len(ids[D]), D, core_only=a.select == "full3")
        reps = range(1, 3) if a.select == "w1seeds" else range(nrep)
        for s, site, k in sites:
            for rep in reps:
                prefix = prompts[(ds, q)] + pre_ids + ids[s][:k]
                seed = int(sha([m, ds, q, s, site, k, rep])[:7], 16)  # identical to the pilot seed rule
                ph = sha(prefix)
                key2 = v2key(m, qr["revision"], ds, q, ph, s, P, seed, CAP - k, a.backend)
                if key2 in done or key2 in jobs:
                    continue
                meta = dict(model=m, revision=qr["revision"], dataset=ds, qid=q, d2_prio=qr["d2_prio"],
                            d2_w1=qr["d2_w1"], d2_pilot=qr["d2_pilot"], previously_studied=qr["previously_studied"],
                            src_passes=s, cont_passes=P, site=site, k=k, replicate=rep, n_src_reason=len(ids[s]),
                            src_trunc=src_trunc[((ds, q), s)], gold=qr["gold"], prefix_hash=ph, n_prefix=len(prefix),
                            budget=CAP - k, sampling_seed=seed, decode=DECODE, backend=a.backend, key2=key2)
                jobs[key2] = (meta, prefix)
    # exact-match reuse of pilot trajectories
    reused = 0
    old = f"{OLD}/{m}_cont{P}.jsonl"
    if os.path.exists(old) and jobs:
        with open(path, "a") as fh:
            for l in open(old):
                r = json.loads(l)
                k2 = v2key(m, sel.get((r["dataset"], r["qid"]), {}).get("revision"), r["dataset"], r["qid"],
                           r["prefix_hash"], r["src_passes"], r["cont_passes"], r["sampling_seed"], r["budget"], a.backend)
                if k2 in jobs:
                    meta, _ = jobs.pop(k2)
                    fh.write(json.dumps(dict(meta, n_cont=r["n_cont"], finish=r["finish"], out=r["out"],
                                             reused_from=old), ensure_ascii=False) + "\n")
                    reused += 1
    jobs = list(jobs.values())
    if a.select == "full3":  # balanced: all of replicate 1 before replicate 2, datasets interleaved by key hash
        jobs.sort(key=lambda j: (j[0]["replicate"], j[0]["key2"]))
    else:
        jobs.sort(key=lambda j: (not j[0]["d2_w1"], -j[0]["budget"]))
    print(f"[d2v2 {m} p{P} s{a.shard}/{a.nshard}] select={a.select} questions={len(sel)} missing_trace={missing} "
          f"reused={reused} done_before={len(done)} prior_runs={len(prior)} todo={len(jobs)}", flush=True)
    if a.dry or not jobs:
        print(f"[d2v2 {m} p{P}] done 0/0 failed=0", flush=True)
        return
    url = f"http://127.0.0.1:{a.port}"
    served = requests.get(f"{url}/v1/models").json()["data"][0]["id"] if a.backend == "vllm" else None
    lock = threading.Lock()
    t0 = time.time()
    stats = {"tok": 0}

    def one(j):
        meta, prefix = j
        ts = time.time()
        for attempt in range(5):
            try:
                if a.backend == "sglang":
                    r = requests.post(f"{url}/generate", json={"input_ids": prefix, "sampling_params": {
                        "temperature": 0.6, "top_p": 0.95, "max_new_tokens": meta["budget"], "skip_special_tokens": False,
                        "sampling_seed": meta["sampling_seed"]}}, timeout=14400).json()
                    fr = (r["meta_info"].get("finish_reason") or {}).get("type")
                    out, n = r["text"], r["meta_info"]["completion_tokens"]
                    oids = r.get("output_ids")
                else:
                    r = requests.post(f"{url}/v1/completions", json={
                        "model": served, "prompt": prefix, "temperature": 0.6, "top_p": 0.95, "max_tokens": meta["budget"],
                        "seed": meta["sampling_seed"], "skip_special_tokens": False,
                        "spaces_between_special_tokens": False, "return_token_ids": True}, timeout=14400).json()
                    fr, out, n = r["choices"][0]["finish_reason"], r["choices"][0]["text"], r["usage"]["completion_tokens"]
                    oids = r["choices"][0].get("token_ids")
                if fr == "abort":
                    raise RuntimeError("aborted")
                break
            except Exception:
                if attempt == 4:
                    raise
                time.sleep(5)
        rec = dict(meta, n_cont=n, finish=fr, out=out, out_ids=oids if a.save_ids else None, wall_sec=round(time.time() - ts, 1))
        with lock:
            stats["tok"] += n
            with open(path, "a") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    k = fail = 0
    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        for fut in cf.as_completed([ex.submit(one, j) for j in jobs]):
            try:
                fut.result()
            except Exception as e:
                fail += 1
                if fail <= 5:
                    print(f"[d2v2 {m} p{P}] FAILED {e!r}", flush=True)
            k += 1
            if k % 50 == 0 or k == len(jobs):
                el = time.time() - t0
                print(f"[d2v2 {m} p{P}] {k}/{len(jobs)} failed={fail} gen_tok={stats['tok']} {stats['tok'] / el:.0f} tok/s "
                      f"elapsed={el / 60:.1f}m", flush=True)
    print(f"[d2v2 {m} p{P}] done {k}/{len(jobs)} failed={fail} gpu_hours={(time.time() - t0) / 3600:.2f}", flush=True)


if __name__ == "__main__":
    main()
