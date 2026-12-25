"""Phase C GPU runs on one server (one loop depth), over the frozen C0 manifest.

  python src/c_run.py --model tml --backend sglang --port P --depth 5 --manifest M --out outputs/prob_v2/raw --what score,sample

score (C2 + C1, score-only file {m}_d{P}_score.jsonl):
  C2 stop   : logprob of the actual end-of-thinking marker appended right after prefix (no answer cue).
  C1 answer : prefix + answer cue (reasoning closed, \\boxed{); GPQA scores each option label, MATH the
              canonical gold string, both WITHOUT the closing brace. Candidates are scored as the token tail
              after the common prefix of all candidate tokenizations (handles '{A' merges).
  C1 greedy : greedy forced answer (48 tokens) at the same cue; graded later in the main thread.
sample (C3, separate file {m}_d{P}_sample.jsonl): at C3 sites, 4 paired seeds, T=0.6, top_p=0.95, 128 new
  tokens, reasoning left open; the recorded continuation is discarded.
Every request is built from local token ids; score alignment is checked by returned token ids (SGLang)
or prompt_logprobs length (vLLM); missing target logprobs raise instead of being treated as zero.
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import threading

import requests
from transformers import AutoTokenizer

from analyze import split_trace
from force_answer import DEEP, prefix_text
from loops import MODELS
from tf_analysis import load_raw

END = {"tml": "<|end_message|>", "dory": "</think>"}
C3_SITES = ("explore_onset", "control_matched", "control_epstart")
SEEDS = (0, 1, 2, 3)


def sha(x):
    return hashlib.sha1(json.dumps(x).encode()).hexdigest()[:16]


def tail_score(a, url, served, ids, start):
    """Exact logprobs of ids[start:] given ids[:start]."""
    if a.backend == "sglang":
        r = requests.post(f"{url}/generate", json={"input_ids": ids, "sampling_params": {"max_new_tokens": 1, "temperature": 0},
                                                   "return_logprob": True, "logprob_start_len": start - 1}, timeout=3600).json()
        n = len(ids) - start
        rows = r["meta_info"]["input_token_logprobs"][-n:]
        if [x[1] for x in rows] != ids[start:]:
            raise RuntimeError("token-id mismatch")
        lps = [x[0] for x in rows]
    else:
        r = requests.post(f"{url}/v1/completions", json={"model": served, "prompt": ids, "max_tokens": 1, "temperature": 0,
                                                          "prompt_logprobs": 1}, timeout=3600).json()
        pl = r["choices"][0]["prompt_logprobs"][start:]
        if len(pl) != len(ids) - start:
            raise RuntimeError("prompt_logprobs length mismatch")
        lps = [(d or {}).get(str(t), {}).get("logprob") for t, d in zip(ids[start:], pl)]
    if any(x is None for x in lps):
        raise RuntimeError("missing target logprob")
    return lps


def generate(a, url, served, ids, max_new, temperature, seed=None):
    if a.backend == "sglang":
        sp = {"max_new_tokens": max_new, "temperature": temperature, "skip_special_tokens": False}
        if temperature > 0:
            sp.update(top_p=0.95, sampling_seed=seed)
        r = requests.post(f"{url}/generate", json={"input_ids": ids, "sampling_params": sp}, timeout=3600).json()
        return r["text"], r["meta_info"]["finish_reason"]["type"], r["meta_info"].get("completion_tokens")
    body = {"model": served, "prompt": ids, "max_tokens": max_new, "temperature": temperature, "skip_special_tokens": False}
    if temperature > 0:
        body.update(top_p=0.95, seed=seed)
    r = requests.post(f"{url}/v1/completions", json=body, timeout=3600).json()
    c = r["choices"][0]
    return c["text"], c["finish_reason"], r.get("usage", {}).get("completion_tokens")


def candidates_tail(enc, base_text, cands):
    """Tokenize base+cand jointly; return common-prefix ids and each candidate's tail ids."""
    toks = [enc(base_text + c) for c in cands]
    ref = toks + [enc(base_text)]  # the bare cue bounds the common prefix (single-candidate MATH case)
    L = min(len(t) for t in ref)
    j = 0
    while j < L and all(t[j] == ref[0][j] for t in ref):
        j += 1
    assert all(len(t) > j for t in toks), "empty candidate tail"
    return toks[0][:j], [t[j:] for t in toks]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--backend", choices=["sglang", "vllm"], required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--what", default="score,sample")
    ap.add_argument("--concurrency", type=int, default=32)
    ap.add_argument("--raw-dirs", nargs="+", default=[
        "/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/merged_32k",
        "/scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/newds"])
    a = ap.parse_args()
    m = a.model
    man = [json.loads(l) for l in open(a.manifest)]
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    enc = lambda s: tok(s, add_special_tokens=False)["input_ids"]
    from data import load_questions
    prompts = {}
    for ds in {r["dataset"] for r in man}:
        for q in load_questions(ds, 10 ** 6):
            prompts[q["qid"]] = tok.apply_chat_template([{"role": "user", "content": q["prompt_text"]}], tokenize=False,
                                                        add_generation_prompt=True)
    raw = load_raw(m, DEEP[m], {(r["dataset"], r["qid"], 42, 1) for r in man}, a.raw_dirs)
    pre, closer = prefix_text(m, "\x00").split("\x00")
    end_ids = enc(END[m])
    trace = {}
    for key, text in raw.items():
        reasoning, _, _ = split_trace(m, text)
        trace[key[1]] = enc(reasoning)
    os.makedirs(a.out, exist_ok=True)
    url = f"http://127.0.0.1:{a.port}"
    served = requests.get(f"{url}/v1/models").json()["data"][0]["id"] if a.backend == "vllm" else None
    lock = threading.Lock()

    def done_keys(path):
        if not os.path.exists(path):
            return set()
        return {json.loads(l)["key"] for l in open(path)}

    jobs = []
    spath, gpath = f"{a.out}/{m}_d{a.depth}_score.jsonl", f"{a.out}/{m}_d{a.depth}_sample.jsonl"
    sdone, gdone = done_keys(spath), done_keys(gpath)
    for r in man:
        rid = trace[r["qid"]]
        if sha(rid) != r["ids_hash"]:
            raise SystemExit(f"reasoning ids differ from manifest for {r['qid']}")
        prompt_text = prompts[r["qid"]]
        pid = enc(prompt_text) + enc(pre)
        prefix = pid + rid[:r["k"]]
        meta = dict(model=m, dataset=r["dataset"], qid=r["qid"], seed=r["seed"], source_passes=1, depth=a.depth,
                    site=r["site"], k=r["k"], site_key=r["site_key"], prefix_hash=sha(prefix), backend=a.backend)
        if "score" in a.what and r["site"] in ("frac_0", "frac_25", "frac_50", "frac_75", "frac_90", "end"):
            key = sha([r["site_key"], a.depth, "stop"])
            if key not in sdone:
                jobs.append(("stop", key, meta, prefix + end_ids, len(prefix), None))
            # answer cue text is appended to the decoded prefix boundary via ids to keep the prefix exact
            cue_ids = enc(closer)
            if r["dataset"] == "gpqa":
                common, tails = candidates_tail(enc, closer, list("ABCD"))
                cands = list("ABCD")
            else:
                common, tails = candidates_tail(enc, closer, [r["gold"]])
                cands = [r["gold"]]
            for c, t in zip(cands, tails):
                key = sha([r["site_key"], a.depth, "ans", c])
                if key not in sdone:
                    jobs.append(("ans", key, dict(meta, cand=c, gold=r["gold"]), prefix + common + t, len(prefix) + len(common), None))
            if r["dataset"] != "gpqa":
                # closed variant: gold + the \boxed closing brace, so a trailing '}' that the tokenizer
                # merges with the box close ('}}') is scored as the model would emit it
                common_c, (tail_c,) = candidates_tail(enc, closer, [r["gold"] + "}"])
                key = sha([r["site_key"], a.depth, "ansc", r["gold"]])
                if key not in sdone:
                    jobs.append(("ansc", key, dict(meta, cand=r["gold"], gold=r["gold"]), prefix + common_c + tail_c,
                                 len(prefix) + len(common_c), None))
            key = sha([r["site_key"], a.depth, "greedy"])
            if key not in sdone:
                jobs.append(("greedy", key, dict(meta, gold=r["gold"]), prefix + cue_ids, None, None))
        if "sample" in a.what and r["site"] in C3_SITES:
            for s in SEEDS:
                key = sha([r["site_key"], a.depth, "c3", s])
                if key not in gdone:
                    jobs.append(("c3", key, dict(meta, replicate=s), prefix, None, 9_000_000 + s * 100_000 + int(r["site_key"][:4], 16)))
    print(f"[c_run {m} d{a.depth}] todo={len(jobs)}", flush=True)

    def one(j):
        kind, key, meta, ids, start, seed = j
        rec = dict(meta, kind=kind, key=key)
        if kind in ("stop", "ans", "ansc"):
            lps = tail_score(a, url, served, ids, start)
            rec.update(target_ids=ids[start:], lps=lps, lp=sum(lps))
            path = spath
        elif kind == "greedy":
            text, fin, n = generate(a, url, served, ids, 48, 0)
            rec.update(out=text, finish=fin)
            path = spath
        else:
            text, fin, n = generate(a, url, served, ids, 128, 0.6, seed)
            rec.update(out=text, finish=fin, n_new=n, sampling_seed=seed)
            path = gpath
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
                    print(f"[c_run {m} d{a.depth}] FAILED {e!r}", flush=True)
            n += 1
            if n % 500 == 0:
                print(f"[c_run {m} d{a.depth}] {n}/{len(jobs)} failed={fail}", flush=True)
    print(f"[c_run {m} d{a.depth}] done {n}/{len(jobs)} failed={fail}", flush=True)


if __name__ == "__main__":
    main()
