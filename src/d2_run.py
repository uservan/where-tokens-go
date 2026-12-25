"""Phase D2: shared-prefix continuation (docs/probability-analysis.md, Active instructions §2).

At the same observed prefix (prompt + source reasoning ids[:k], reasoning left open), the server at the
continuation depth recomputes the prefix with its own cache (no KV is transferred between depths) and
samples the rest: T=0.6, top-p 0.95, remaining budget = 32768 - k for BOTH continuation depths.
Questions come from the frozen v3 frame (built before any label / effect filter), excluding the old C pilot
and confirmation questions, in frame order. Sites per source trace (1 and D):
  fractions 0 (shared once), .1, .25, .5, .75, .9   offsets 128 / 512 / 1024 where BOTH traces exceed them
The sampling seed depends on (question, site, replicate) only, so both continuation depths share it.

  python src/d2_run.py --model tml --backend sglang --port P --depth 5 --datasets math500 --nq 20 --seeds 1 \
      --out outputs/phase_d/d2
"""
import argparse
import concurrent.futures as cf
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

FRACS = [0.0, 0.1, 0.25, 0.5, 0.75, 0.9]
OFFSETS = [128, 512, 1024]
CAP = 32768


def d2_questions(m, ds, nq):
    qs = [json.loads(l) for l in open(f"outputs/prob_v3/frame_{m}_questions.jsonl")]
    qs = sorted((q for q in qs if q["dataset"] == ds and not q["c3_old"]), key=lambda q: q["rank"])
    return qs[:nq]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--backend", choices=["sglang", "vllm"], required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--datasets", default="math500")
    ap.add_argument("--nq", type=int, default=20)
    ap.add_argument("--q-from", type=int, default=0, help="skip the first N frame questions (batching)")
    ap.add_argument("--seeds", type=int, default=1)
    ap.add_argument("--seed-nq", type=int, default=0, help="extra seeds only on the first N questions (0 = all)")
    ap.add_argument("--offsets", type=int, default=1)
    ap.add_argument("--concurrency", type=int, default=128)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    m, D, P = a.model, DEEP[a.model], a.depth
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    enc = lambda s: tok(s, add_special_tokens=False)["input_ids"]
    from data import load_questions
    pre, _ = prefix_text(m, "\x00").split("\x00")
    pre_ids = enc(pre)
    sel = {}
    for ds in a.datasets.split(","):
        for i, q in enumerate(d2_questions(m, ds, a.nq)):
            if i >= a.q_from:
                sel[(ds, q["qid"])] = dict(q, qi=i)
    prompts = {}
    for ds in {d for d, _ in sel}:
        for q in load_questions(ds, 1000 if ds == "mmlupro" else 10 ** 6):
            if (ds, q["qid"]) in sel:
                prompts[q["qid"]] = enc(tok.apply_chat_template([{"role": "user", "content": q["prompt_text"]}],
                                                                tokenize=False, add_generation_prompt=True))
    trace = {}
    for d in RAW_DIRS:
        for fn in os.listdir(d):
            if fn.startswith(f"{m}_"):
                for l in open(os.path.join(d, fn)):
                    r = json.loads(l)
                    k = (r["dataset"], r["qid"])
                    if r["seed"] == 42 and k in sel and r["passes"] in (1, D) and (k, r["passes"]) not in trace:
                        trace[(k, r["passes"])] = enc(reasoning_of(m, r["raw"])[0])
    os.makedirs(a.out, exist_ok=True)
    path = f"{a.out}/{m}_cont{P}.jsonl"
    done = {json.loads(l)["key"] for l in open(path)} if os.path.exists(path) else set()
    jobs = []
    for (ds, q), qr in sel.items():
        ids = {s: trace[((ds, q), s)] for s in (1, D)}
        for s in (1, D):
            assert sha(ids[s]) == qr[f"ids_hash_{s}"], (q, s)
        sites = []
        for s in (1, D):
            n = len(ids[s])
            for f in FRACS:
                if f == 0 and s != 1:
                    continue
                sites.append((s, f"frac_{int(f * 100)}", int(round(f * n))))
            if a.offsets:
                for o in OFFSETS:
                    if len(ids[1]) > o and len(ids[D]) > o:
                        sites.append((s, f"off_{o}", o))
        nrep = a.seeds if (not a.seed_nq or qr["qi"] < a.seed_nq) else 1
        for s, site, k in sites:
            for rep in range(nrep):
                key = sha([m, ds, q, s, site, k, rep, P])
                if key in done:
                    continue
                prefix = prompts[q] + pre_ids + ids[s][:k]
                seed = int(sha([m, ds, q, s, site, k, rep])[:7], 16)  # shared by both continuation depths
                meta = dict(model=m, dataset=ds, qid=q, qi=qr["qi"], src_passes=s, cont_passes=P, site=site, k=k,
                            replicate=rep, n_src_reason=len(ids[s]), src_trunc=qr[f"trunc_{s}"], cc_eos=qr["cc_eos"],
                            gold=qr["gold"], prefix_hash=sha(prefix), n_prefix=len(prefix), budget=CAP - k,
                            sampling_seed=seed, key=key)
                jobs.append((meta, prefix))
    # longest prefixes first keeps the tail of the run short
    jobs.sort(key=lambda j: -j[0]["budget"])
    print(f"[d2 {m} p{P}] questions={len(sel)} todo={len(jobs)}", flush=True)
    url = f"http://127.0.0.1:{a.port}"
    served = requests.get(f"{url}/v1/models").json()["data"][0]["id"] if a.backend == "vllm" else None
    lock = threading.Lock()
    t0 = time.time()
    stats = {"tok": 0}

    def one(j):
        meta, prefix = j
        for attempt in range(5):
            try:
                if a.backend == "sglang":
                    r = requests.post(f"{url}/generate", json={"input_ids": prefix, "sampling_params": {
                        "temperature": 0.6, "top_p": 0.95, "max_new_tokens": meta["budget"], "skip_special_tokens": False,
                        "sampling_seed": meta["sampling_seed"]}}, timeout=14400).json()
                    fr = (r["meta_info"].get("finish_reason") or {}).get("type")
                    out, n = r["text"], r["meta_info"]["completion_tokens"]
                else:
                    r = requests.post(f"{url}/v1/completions", json={
                        "model": served, "prompt": prefix, "temperature": 0.6, "top_p": 0.95, "max_tokens": meta["budget"],
                        "seed": meta["sampling_seed"], "skip_special_tokens": False,
                        "spaces_between_special_tokens": False}, timeout=14400).json()
                    fr, out, n = r["choices"][0]["finish_reason"], r["choices"][0]["text"], r["usage"]["completion_tokens"]
                if fr == "abort":
                    raise RuntimeError("aborted")
                break
            except Exception:
                if attempt == 4:
                    raise
                time.sleep(5)
        rec = dict(meta, n_cont=n, finish=fr, out=out)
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
                    print(f"[d2 {m} p{P}] FAILED {e!r}", flush=True)
            k += 1
            if k % 50 == 0 or k == len(jobs):
                el = time.time() - t0
                print(f"[d2 {m} p{P}] {k}/{len(jobs)} failed={fail} gen_tok={stats['tok']} {stats['tok'] / el:.0f} tok/s "
                      f"elapsed={el / 60:.1f}m", flush=True)
    print(f"[d2 {m} p{P}] done {k}/{len(jobs)} failed={fail}", flush=True)


if __name__ == "__main__":
    main()
