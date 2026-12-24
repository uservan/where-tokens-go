"""Audit A3: check teacher-forced logprobs against next-token logprobs from the exact preceding prefix.

For a few scored trace rows, rebuild prompt+reasoning ids, cut at the first / middle / last reasoning
position t, ask the server to generate one token from ids[:start+t] with top-20 logprobs, and compare
the logprob of the recorded token ids[start+t] with the stored teacher-forced value.

  python src/tf_sanity.py --model tml --backend sglang --port P --score-file F --n 5
"""
import argparse
import json

import requests
from transformers import AutoTokenizer

from force_answer import prefix_text
from loops import MODELS


def next_token_lp(a, url, served, prefix, target):
    if a.backend == "sglang":
        r = requests.post(f"{url}/generate", json={"input_ids": prefix, "sampling_params": {
            "max_new_tokens": 1, "temperature": 0}, "return_logprob": True, "top_logprobs_num": 20}, timeout=3600).json()
        top = {t[1]: t[0] for t in r["meta_info"]["output_top_logprobs"][0]}
    else:
        r = requests.post(f"{url}/v1/completions", json={"model": served, "prompt": prefix, "max_tokens": 1,
                                                          "temperature": 0, "logprobs": 20,
                                                          "return_tokens_as_token_ids": True}, timeout=3600).json()
        top = {int(k.split(":")[1]): v for k, v in r["choices"][0]["logprobs"]["top_logprobs"][0].items()}
    return top.get(target)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--backend", choices=["sglang", "vllm"], required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--score-file", required=True)
    ap.add_argument("--n", type=int, default=5)
    a = ap.parse_args()
    m = a.model
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    from data import load_questions
    rows = []
    for l in open(a.score_file):
        r = json.loads(l)
        if r["kind"] == "trace" and r["n_reason"] < 3000:
            rows.append(r)
        if len(rows) >= a.n:
            break
    qs = {}
    for ds in {r["dataset"] for r in rows}:
        for q in load_questions(ds, 10 ** 6):
            qs[q["qid"]] = q["prompt_text"]
    enc = lambda s: tok(s, add_special_tokens=False)["input_ids"]
    pre = prefix_text(m, "\x00").split("\x00")[0]
    url = f"http://127.0.0.1:{a.port}"
    served = requests.get(f"{url}/v1/models").json()["data"][0]["id"] if a.backend == "vllm" else None
    worst = 0.0
    for r in rows:
        pid = enc(tok.apply_chat_template([{"role": "user", "content": qs[r["qid"]]}], tokenize=False,
                                          add_generation_prompt=True)) + enc(pre)
        if "start" in r and r["start"] != len(pid):
            print(f"  boundary mismatch {r['qid']}: stored start {r['start']} vs rebuilt {len(pid)}")
        ids = pid + r["ids"]
        for t in (0, len(r["ids"]) // 2, len(r["ids"]) - 1):
            lp_gen = next_token_lp(a, url, served, ids[:len(pid) + t], r["ids"][t])
            lp_tf = r["lp"][t]
            d = None if (lp_gen is None or lp_tf is None) else abs(lp_gen - lp_tf)
            worst = max(worst, d or 0)
            print(f"  {r['dataset']} {r['qid'][:40]:40s} src{r['trace_passes']} t={t:5d} tf={lp_tf} gen={lp_gen}"
                  f" |d|={'NA' if d is None else f'{d:.4f}'}")
    print(f"[sanity {m} score{rows[0]['score_passes']}] max |d| = {worst:.4f}")


if __name__ == "__main__":
    main()
