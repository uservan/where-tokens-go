"""Phase G §G2: exact answer-label scores under four prefix conditions, both worlds, one depth per server.

Input ids = chat-template prompt + assistant prefix built by force_answer.prefix_text(model, hint): the reasoning block
contains only the hint sentence (empty for "none"), is closed, and the answer opener "\\boxed{" follows - the identical
answer boundary for every condition. Next-token RAW log-probabilities (temperature 1) of the four labels:
  TML / SGLang: exact gather (token_ids_logprob);  Dory / vLLM: top-4096 list (server --max-logprobs 4096); a label
  outside the list is recorded as missing (never zero).
Token-boundary check at start-up: the canonical encodings of prefix + label for the four labels share all ids but one
final token (TML: the label; Dory: the label merged with the opener's brace, e.g. '{A'), identical across 50 instances
per family and all conditions; the run aborts otherwise. Scores are thus full-sequence log-likelihoods of the
canonical label encodings.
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
    inst = [json.loads(l) for l in open(f"{OUT}/instances.jsonl")]

    def canon(prompt, hint):
        """Canonical encodings of prefix+label for the four labels -> (shared ids, [label token id] x 4).
        Labels must differ in exactly one final token after the shared ids (TML: 'A'; Dory: '{A' merges the opener's
        brace); otherwise the run aborts (sequence scoring would be needed)."""
        p, _ = build(tok, m, prompt, hint)
        encs = [p + tok(prefix_text(m, hint) + x, add_special_tokens=False)["input_ids"] for x in LAB]
        c = 0
        while all(len(e) > c for e in encs) and len({e[c] for e in encs}) == 1:
            c += 1
        assert all(len(e) == c + 1 for e in encs), (m, [e[c:] for e in encs])
        return encs[0][:c], [e[c] for e in encs]

    per, lab_set = {}, set()
    for r in inst:  # token-boundary validation: first 50 instances per family, all conditions, both worlds
        if per.get(r["family"], 0) >= 50:
            continue
        per[r["family"]] = per.get(r["family"], 0) + 1
        for w in r["worlds"].values():
            for cond in CONDS:
                lab_set.add(tuple(canon(w["prompt_text"], w["hints"][cond])[1]))
    assert len(lab_set) == 1, lab_set  # identical label tokens across instances and conditions
    lab_ids = list(lab_set.pop())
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
        x, _ = canon(W["prompt_text"], W["hints"][c])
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
