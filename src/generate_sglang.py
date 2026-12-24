"""Paired trace generation against a running SGLang or vLLM server (one loop setting per server).

--backend sglang uses SGLang's native /generate; --backend vllm uses the OpenAI-compatible
/v1/completions (also served by vllm-rlt). The server must already run the requested loop count
(SGLang reports it; for vLLM it is set via --hf-overrides when the server starts).

The prompt string is built with the HF chat template (same as generate_hf.py) and sent
to /generate, so only the backend differs. Resumable across files in --out.

Example:
  python src/generate_sglang.py --model tml --passes 3 --dataset gsm8k math500 --n 100 \
      --port 30000 --out /scratch/pioneer/jobs/wxy320/save/where-tokens-go/exp1/pilot_sglang
"""
import argparse
import concurrent.futures as cf
import glob
import json
import os
import threading
import time

import requests

from data import load_questions
from loops import MODELS, load_tokenizer


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="tml")
    ap.add_argument("--passes", type=int, required=True)
    ap.add_argument("--dataset", nargs="+", default=["gsm8k"])
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--max-new-tokens", type=int, default=16384)
    ap.add_argument("--temperature", type=float, default=0.6)
    ap.add_argument("--top-p", type=float, default=0.95)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--port", type=int, default=30000)
    ap.add_argument("--concurrency", type=int, default=128)
    ap.add_argument("--out", required=True)
    ap.add_argument("--backend", choices=["sglang", "vllm"], default="sglang")
    ap.add_argument("--retry-from", default=None,
                    help="dir of an earlier run: regenerate only its truncated (stop_reason=length) "
                         "records for this model/dataset/passes, reusing their sampling_seed")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    url = f"http://127.0.0.1:{a.port}"
    if a.backend == "sglang":
        info = requests.get(f"{url}/get_server_info", timeout=30).json()
        srv_passes = info.get("inkling2_loop_num_passes")
    else:
        info = requests.get(f"{url}/v1/models", timeout=30).json()
        served = info["data"][0]["id"]
        srv_passes = None
    assert srv_passes in (None, a.passes), f"server runs {srv_passes} passes, asked {a.passes}"
    tok = load_tokenizer(a.model)
    lock = threading.Lock()

    for ds in a.dataset:
        path = os.path.join(a.out, f"{a.model}_{ds}_p{a.passes}.jsonl")
        done = set()
        for f in glob.glob(os.path.join(a.out, f"{a.model}_{ds}_p*.jsonl")):
            for line in open(f):
                r = json.loads(line)
                done.add((r["qid"], r["passes"], r["seed"]))
        idx = {q["qid"]: i for i, q in enumerate(load_questions(ds, a.n))}
        if a.retry_from:
            prev = {}
            for line in open(os.path.join(a.retry_from, f"{a.model}_{ds}_p{a.passes}.jsonl")):
                r = json.loads(line)
                prev.setdefault(r["qid"], r)  # keep the first, as analyze.py does
            trunc = {qid: r for qid, r in prev.items() if r["stop_reason"] == "length"}
            idx = {qid: r["sampling_seed"] - a.seed for qid, r in trunc.items()}
            todo = [q for q in load_questions(ds, a.n) if q["qid"] in trunc
                    and (q["qid"], a.passes, a.seed) not in done]
        else:
            todo = [q for q in load_questions(ds, a.n) if (q["qid"], a.passes, a.seed) not in done]
        print(f"[{ds}] passes={a.passes} todo={len(todo)}", flush=True)
        if not todo:
            continue
        t0 = time.time()
        ntok = [0]

        def one(i_q):
            i, q = i_q
            prompt = tok.apply_chat_template([{"role": "user", "content": q["prompt_text"]}],
                                             tokenize=False, add_generation_prompt=True)
            if a.backend == "sglang":
                endpoint = "/generate"
                body = {"text": prompt, "sampling_params": {
                    "temperature": a.temperature, "top_p": a.top_p, "max_new_tokens": a.max_new_tokens,
                    "skip_special_tokens": False, "sampling_seed": a.seed + i}}
            else:
                endpoint = "/v1/completions"
                body = {"model": served, "prompt": prompt, "temperature": a.temperature,
                        "top_p": a.top_p, "max_tokens": a.max_new_tokens, "seed": a.seed + i,
                        "skip_special_tokens": False, "spaces_between_special_tokens": False}
            for attempt in range(5):
                try:
                    r = requests.post(f"{url}{endpoint}", json=body, timeout=7200).json()
                    fr0 = (r.get("meta_info", {}).get("finish_reason") or {}) if a.backend == "sglang" else \
                        {"type": r["choices"][0].get("finish_reason")}
                    if fr0.get("type") == "abort":  # server-side abort (e.g. shutdown): not a real completion
                        raise RuntimeError("aborted generation")
                    break
                except Exception as e:  # transient server hiccup
                    if attempt == 4:
                        raise
                    time.sleep(10)
            if a.backend == "sglang":
                meta = r["meta_info"]
                fr = meta.get("finish_reason") or {}
                stop = "length" if fr.get("type") == "length" else "eos"
                text, ncomp = r["text"], meta["completion_tokens"]
            else:
                ch = r["choices"][0]
                fr = {"type": ch.get("finish_reason")}
                stop = "length" if ch.get("finish_reason") == "length" else "eos"
                text, ncomp = ch["text"], r["usage"]["completion_tokens"]
            rec = {
                "model": a.model, "repo": MODELS[a.model]["repo"], "passes": a.passes,
                "qid": q["qid"], "dataset": q["dataset"], "revision": q["revision"],
                "prompt_hash": q["prompt_hash"], "meta": q["meta"], "gold": q["answer"],
                "seed": a.seed, "sampling_seed": a.seed + i, "temperature": a.temperature,
                "top_p": a.top_p, "max_new_tokens": a.max_new_tokens, "backend": a.backend,
                "server_passes": srv_passes, "n_gen_tokens": ncomp,
                "stop_reason": stop, "finish_reason": fr, "raw": text,
            }
            with lock:
                with open(path, "a") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                ntok[0] += ncomp
            return 1

        with cf.ThreadPoolExecutor(a.concurrency) as ex:
            for k, _ in enumerate(ex.map(one, [(idx[q["qid"]], q) for q in todo]), 1):
                if k % 50 == 0 or k == len(todo):
                    dt = time.time() - t0
                    print(f"[{ds}] passes={a.passes} {k}/{len(todo)} {ntok[0] / dt:.0f} tok/s {dt:.0f}s", flush=True)


if __name__ == "__main__":
    main()
