"""Phase G §G2: exact answer-label scores under four prefix conditions, both worlds, one depth per server.

Input ids = chat-template prompt + assistant prefix built by force_answer.prefix_text(model, hint): the reasoning block
contains only the hint sentence (empty for "none"), is closed, and the answer opener "\\boxed{" follows - the identical
answer boundary for every condition. Next-token RAW log-probabilities (temperature 1) of the four labels:
  TML / SGLang: exact gather (token_ids_logprob);  Dory / vLLM: top-4096 list (server --max-logprobs 4096); a label
  outside the list is recorded as missing (never zero).
Token-boundary check at start-up: encode(prefix + label) == encode(prefix) + [label id] for all four labels on 50
instances per family; the run aborts otherwise.
  bash script/run_v3.sh G PORT tml 3 g2s_tml3 'g2_score.py'   -> outputs/phase_g/g2/scores_{m}_p{P}.jsonl
"""
import argparse
import concurrent.futures as cf
import json
import os
import threading
import time

import requests
from transformers import AutoTokenizer

from force_answer import prefix_text
from loops import MODELS

OUT = "outputs/phase_g/g2"
LAB = "ABCD"
CONDS = ("none", "correct", "counterfactual", "irrelevant")


def build(tok, m, prompt, hint):
    p = tok(tok.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True),
            add_special_tokens=False)["input_ids"]
    return p, tok(prefix_text(m, hint), add_special_tokens=False)["input_ids"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--backend", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--concurrency", type=int, default=128)
    a = ap.parse_args()
    m, P = a.model, a.depth
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    lab_ids = [tok(x, add_special_tokens=False)["input_ids"] for x in LAB]
    assert all(len(x) == 1 for x in lab_ids), lab_ids
    lab_ids = [x[0] for x in lab_ids]
    inst = [json.loads(l) for l in open(f"{OUT}/instances.jsonl")]
    per = {}
    for r in inst:  # token-boundary validation: first 50 instances per family, all conditions, world A and B
        if per.get(r["family"], 0) >= 50:
            continue
        per[r["family"]] = per.get(r["family"], 0) + 1
        for w in r["worlds"].values():
            for cond in CONDS:
                _, a_ids = build(tok, m, w["prompt_text"], w["hints"][cond])
                for x, i in zip(LAB, lab_ids):
                    full = tok(prefix_text(m, w["hints"][cond]) + x, add_special_tokens=False)["input_ids"]
                    assert full == a_ids + [i], (m, r["base"], cond, x)
    path = f"{OUT}/scores_{m}_p{P}.jsonl"
    done = {(x["base"], x["world"], x["cond"]) for x in map(json.loads, open(path))} if os.path.exists(path) else set()
    jobs = [(r, w, c) for r in inst for w in ("A", "B") for c in CONDS if (r["base"], w, c) not in done]
    print(f"[g2 {m} p{P}] boundary check ok; todo={len(jobs)} done={len(done)}", flush=True)
    url = f"http://127.0.0.1:{a.port}"
    served = requests.get(f"{url}/v1/models").json()["data"][0]["id"] if a.backend == "vllm" else None
    lock = threading.Lock()
    t0 = time.time()

    def one(j):
        r, w, c = j
        W = r["worlds"][w]
        p, s = build(tok, m, W["prompt_text"], W["hints"][c])
        x = p + s
        for att in range(5):
            try:
                if a.backend == "sglang":
                    resp = requests.post(f"{url}/generate", json={"input_ids": x, "sampling_params": {"temperature": 1.0, "max_new_tokens": 1},
                                                                  "return_logprob": True, "token_ids_logprob": lab_ids,
                                                                  "logprob_start_len": len(x) - 1}, timeout=600).json()
                    lp = {int(i): v for v, i, _ in resp["meta_info"]["output_token_ids_logprobs"][0]}
                    missing = []
                else:
                    resp = requests.post(f"{url}/v1/completions", json={"model": served, "prompt": x, "max_tokens": 1,
                                                                        "temperature": 1.0, "logprobs": 4096,
                                                                        "return_tokens_as_token_ids": True}, timeout=600).json()
                    tl = resp["choices"][0]["logprobs"]["top_logprobs"][0]
                    d = {int(k.split(":")[1]): v for k, v in tl.items()}
                    lp = {i: d[i] for i in lab_ids if i in d}
                    missing = [LAB[k] for k, i in enumerate(lab_ids) if i not in d]
                break
            except Exception:
                if att == 4:
                    raise
                time.sleep(3)
        rec = dict(base=r["base"], world=w, cond=c, P=P, model=m, family=r["family"], length=r["length"], split=r["split"],
                   gold=W["gold"], cf=r["cf_label"][w], lp={LAB[k]: lp.get(i) for k, i in enumerate(lab_ids)},
                   missing=missing, n_input=len(x))
        with lock, open(path, "a") as fh:
            fh.write(json.dumps(rec) + "\n")

    k = fail = 0
    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        for fut in cf.as_completed([ex.submit(one, j) for j in jobs]):
            try:
                fut.result()
            except Exception as e:
                fail += 1
                if fail <= 5:
                    print(f"[g2 {m} p{P}] FAILED {e!r}", flush=True)
            k += 1
            if k % 2000 == 0 or k == len(jobs):
                print(f"[g2 {m} p{P}] {k}/{len(jobs)} failed={fail} {(time.time() - t0) / 60:.1f}m", flush=True)
    print(f"[g2 {m} p{P}] done {k}/{len(jobs)} failed={fail} gpu_hours={(time.time() - t0) / 3600:.2f}", flush=True)


if __name__ == "__main__":
    main()
