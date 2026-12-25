"""Phase C expansion C1/C2 scoring on one server (one depth) over the frozen v3 frame.

Same measurements as c_run.py (validated in the C pilot), generalised to both source depths and all datasets:
  stop  : exact logprob of the end-of-thinking marker appended right after the prefix (no cue)
  ans   : answer cue; multiple choice scores every option label actually offered (GPQA A-D, MMLU-Pro A-J by
          n_options); free-form scores the canonical gold + the \\boxed closing brace (closed-gold, C pilot fix)
  greedy: greedy forced answer (48 tokens) at the cue, only for the frozen greedy subset (first 50 per cell)
Prefix ids come from the local reasoning ids; returned token ids are checked (SGLang) or prompt-logprob
lengths (vLLM); missing target logprobs raise. --shard/--nshard split sites by key for parallel GPUs.

  python src/v3_score.py --model tml --backend sglang --port P --depth 5 --frame outputs/prob_v3/frame_tml.jsonl \
      --out outputs/prob_v3/raw --shard 0 --nshard 2
"""
import argparse
import concurrent.futures as cf
import json
import os
import threading

import requests
from transformers import AutoTokenizer

from c_run import END, candidates_tail, generate, sha, tail_score
from force_answer import DEEP, prefix_text
from loops import MODELS
from v3_frame import RAW_DIRS, reasoning_of

MC = {"gpqa", "mmlupro"}


def canon_gold(ds, g):
    if ds == "aime":
        return str(int(g)) if g.strip().isdigit() else g
    return g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--backend", choices=["sglang", "vllm"], required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--frame", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--nshard", type=int, default=1)
    ap.add_argument("--concurrency", type=int, default=64)
    ap.add_argument("--limit", type=int, default=0, help="debug: only the first N sites")
    a = ap.parse_args()
    m = a.model
    D = DEEP[m]
    man = [json.loads(l) for l in open(a.frame)]
    man = [r for r in man if int(r["site_key"], 16) % a.nshard == a.shard]
    if a.limit:
        man = man[:a.limit]
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    enc = lambda s: tok(s, add_special_tokens=False)["input_ids"]
    from data import load_questions
    prompts, nopt = {}, {}
    for ds in {r["dataset"] for r in man}:
        for q in load_questions(ds, 1000 if ds == "mmlupro" else 10 ** 6):
            prompts[q["qid"]] = tok.apply_chat_template([{"role": "user", "content": q["prompt_text"]}], tokenize=False,
                                                        add_generation_prompt=True)
            nopt[q["qid"]] = q["meta"]["n_options"] if ds == "mmlupro" else 4
    need = {(r["dataset"], r["qid"], r["source_passes"]) for r in man}
    trace = {}
    for d in RAW_DIRS:
        for fn in os.listdir(d):
            if fn.startswith(f"{m}_"):
                for l in open(os.path.join(d, fn)):
                    r = json.loads(l)
                    k = (r["dataset"], r["qid"], r["passes"])
                    if r["seed"] == 42 and k in need and k not in trace:
                        trace[k] = enc(reasoning_of(m, r["raw"])[0])
    pre, closer = prefix_text(m, "\x00").split("\x00")
    pre_ids, end_ids, cue_ids = enc(pre), enc(END[m]), enc(closer)
    os.makedirs(a.out, exist_ok=True)
    url = f"http://127.0.0.1:{a.port}"
    served = requests.get(f"{url}/v1/models").json()["data"][0]["id"] if a.backend == "vllm" else None
    path = f"{a.out}/{m}_d{a.depth}_score.s{a.shard}of{a.nshard}.jsonl"
    done = {json.loads(l)["key"] for l in open(path)} if os.path.exists(path) else set()
    tails = {}
    jobs = []
    for r in man:
        rid = trace[(r["dataset"], r["qid"], r["source_passes"])]
        if sha(rid) != r["ids_hash"]:
            raise SystemExit(f"reasoning ids differ from frame for {r['qid']} src{r['source_passes']}")
        prefix = enc(prompts[r["qid"]]) + pre_ids + rid[:r["k"]]
        ds = r["dataset"]
        meta = dict(model=m, dataset=ds, qid=r["qid"], source_passes=r["source_passes"], depth=a.depth, site=r["site"],
                    k=r["k"], site_key=r["site_key"], prefix_hash=sha(prefix), backend=a.backend)
        key = sha([r["site_key"], a.depth, "stop"])
        if key not in done:
            jobs.append(("stop", key, meta, prefix + end_ids, len(prefix)))
        if ds in MC:
            cands = list("ABCDEFGHIJ"[:nopt[r["qid"]]])
        else:
            cands = [canon_gold(ds, r["gold"]) + "}"]
        tk = (ds, tuple(cands))
        if tk not in tails:
            tails[tk] = candidates_tail(enc, closer, cands)
        common, tl = tails[tk]
        for c, t in zip(cands, tl):
            key = sha([r["site_key"], a.depth, "ans", c])
            if key not in done:
                jobs.append(("ans", key, dict(meta, cand=c.rstrip("}") if ds not in MC else c, gold=r["gold"]),
                             prefix + common + t, len(prefix) + len(common)))
        if r["greedy"]:
            key = sha([r["site_key"], a.depth, "greedy"])
            if key not in done:
                jobs.append(("greedy", key, dict(meta, gold=r["gold"]), prefix + cue_ids, None))
    print(f"[v3_score {m} d{a.depth} s{a.shard}/{a.nshard}] sites={len(man)} todo={len(jobs)}", flush=True)
    lock = threading.Lock()

    def one(j):
        kind, key, meta, ids, start = j
        rec = dict(meta, kind=kind, key=key)
        for attempt in range(3):
            try:
                if kind == "greedy":
                    text, fin, _ = generate(a, url, served, ids, 48, 0)
                    rec.update(out=text, finish=fin)
                else:
                    lps = tail_score(a, url, served, ids, start)
                    rec.update(target_ids=ids[start:], lps=lps, lp=sum(lps))
                break
            except requests.exceptions.RequestException:
                if attempt == 2:
                    raise
        with lock:
            with open(path, "a") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    n = fail = 0
    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        for fut in cf.as_completed([ex.submit(one, j) for j in jobs]):
            try:
                fut.result()
            except Exception as e:
                fail += 1
                if fail <= 5:
                    print(f"[v3_score {m} d{a.depth}] FAILED {e!r}", flush=True)
            n += 1
            if n % 5000 == 0:
                print(f"[v3_score {m} d{a.depth} s{a.shard}] {n}/{len(jobs)} failed={fail}", flush=True)
    print(f"[v3_score {m} d{a.depth} s{a.shard}/{a.nshard}] done {n}/{len(jobs)} failed={fail}", flush=True)


if __name__ == "__main__":
    main()
