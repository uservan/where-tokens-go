"""Shared generation helpers for Phase G lanes (SGLang /generate or vLLM /v1/completions, raw ids in and out)."""
import concurrent.futures as cf
import threading
import time

import requests
from transformers import AutoTokenizer

from loops import MODELS

END = {"tml": "<|end_message|>", "dory": "</think>", "ouro": "</think>"}


class Client:
    def __init__(self, model, backend, port):
        self.m, self.backend, self.url = model, backend, f"http://127.0.0.1:{port}"
        self.tok = AutoTokenizer.from_pretrained(MODELS[model]["repo"], trust_remote_code=True)
        self.end_id = self.tok(END[model], add_special_tokens=False)["input_ids"][0]
        self.served = requests.get(f"{self.url}/v1/models").json()["data"][0]["id"] if backend == "vllm" else None

    def prompt_ids(self, text):
        return self.tok(self.tok.apply_chat_template([{"role": "user", "content": text}], tokenize=False,
                                                     add_generation_prompt=True), add_special_tokens=False)["input_ids"]

    def enc(self, text):
        return self.tok(text, add_special_tokens=False)["input_ids"]

    def gen(self, ids, seed, max_new, temperature=0.6, top_p=0.95, stop_ids=None):
        """-> (finish, text, out_ids). stop_ids: extra token ids that end generation (kept in the output)."""
        for att in range(5):
            try:
                if self.backend == "sglang":
                    sp = {"temperature": temperature, "top_p": top_p, "max_new_tokens": max_new, "skip_special_tokens": False,
                          "sampling_seed": seed}
                    if stop_ids:
                        sp["stop_token_ids"] = stop_ids
                    r = requests.post(f"{self.url}/generate", json={"input_ids": ids, "sampling_params": sp}, timeout=14400).json()
                    fr = (r["meta_info"].get("finish_reason") or {}).get("type")
                    out, oids = r["text"], r["output_ids"]
                else:
                    body = {"model": self.served, "prompt": ids, "temperature": temperature, "top_p": top_p, "max_tokens": max_new,
                            "seed": seed, "skip_special_tokens": False, "spaces_between_special_tokens": False,
                            "return_token_ids": True}
                    if stop_ids:
                        body["stop_token_ids"] = stop_ids
                        body["include_stop_str_in_output"] = True
                    r = requests.post(f"{self.url}/v1/completions", json=body, timeout=14400).json()
                    fr, out, oids = r["choices"][0]["finish_reason"], r["choices"][0]["text"], r["choices"][0]["token_ids"]
                if fr == "abort":
                    raise RuntimeError("abort")
                return fr, out, oids
            except Exception:
                if att == 4:
                    raise
                time.sleep(5)

    def label_lp(self, ids, cand):
        """Raw next-token log-probs (T = 1) of candidate token ids. vLLM: top-4096 list, missing -> None."""
        for att in range(5):
            try:
                if self.backend == "sglang":
                    r = requests.post(f"{self.url}/generate", json={"input_ids": ids, "sampling_params": {"temperature": 1.0, "max_new_tokens": 1},
                                                                  "return_logprob": True, "token_ids_logprob": cand,
                                                                  "logprob_start_len": len(ids) - 1}, timeout=600).json()
                    d = {int(i): v for v, i, _ in r["meta_info"]["output_token_ids_logprobs"][0]}
                else:
                    r = requests.post(f"{self.url}/v1/completions", json={"model": self.served, "prompt": ids, "max_tokens": 1,
                                                                        "temperature": 1.0, "logprobs": 4096,
                                                                        "return_tokens_as_token_ids": True}, timeout=600).json()
                    d = {int(k.split(":")[1]): v for k, v in r["choices"][0]["logprobs"]["top_logprobs"][0].items()}
                return [d.get(c) for c in cand]
            except Exception:
                if att == 4:
                    raise
                time.sleep(3)

    def seq_lp(self, ids, start):
        """Raw (T = 1) log-probs of ids[start:] given the preceding ids."""
        for att in range(5):
            try:
                if self.backend == "sglang":
                    r = requests.post(f"{self.url}/generate", json={"input_ids": ids, "sampling_params": {"temperature": 1.0, "max_new_tokens": 1},
                                                                  "return_logprob": True, "logprob_start_len": start - 1}, timeout=1200).json()
                    rows = r["meta_info"]["input_token_logprobs"][-(len(ids) - start):]
                    assert [x[1] for x in rows] == ids[start:]
                    return [x[0] for x in rows]
                r = requests.post(f"{self.url}/v1/completions", json={"model": self.served, "prompt": ids, "max_tokens": 1, "temperature": 1.0,
                                                                    "prompt_logprobs": 1}, timeout=1200).json()
                pl = r["choices"][0]["prompt_logprobs"][start:]
                return [d[str(t)]["logprob"] for t, d in zip(ids[start:], pl)]
            except Exception:
                if att == 4:
                    raise
                time.sleep(3)


def _seq_lp_top(self, ids, start, k):
    """Raw (T = 1) log-probs of ids[start:] given the preceding ids, plus the top-k (id, lp) at each of those
    positions (the distribution that predicted that token). Phase J-L addition; existing methods unchanged."""
    n = len(ids) - start
    for att in range(5):
        try:
            if self.backend == "sglang":
                r = requests.post(f"{self.url}/generate", json={"input_ids": ids, "sampling_params": {"temperature": 1.0, "max_new_tokens": 1},
                                                              "return_logprob": True, "logprob_start_len": start - 1,
                                                              "top_logprobs_num": k}, timeout=3600).json()
                rows = r["meta_info"]["input_token_logprobs"][-n:]
                tops = r["meta_info"]["input_top_logprobs"][-n:]
                assert [x[1] for x in rows] == ids[start:]
                return [x[0] for x in rows], [[(int(t[1]), float(t[0])) for t in (tp or [])] for tp in tops]
            r = requests.post(f"{self.url}/v1/completions", json={"model": self.served, "prompt": ids, "max_tokens": 1, "temperature": 1.0,
                                                                "prompt_logprobs": k}, timeout=3600).json()
            pl = r["choices"][0]["prompt_logprobs"][start:]
            lp = [d[str(t)]["logprob"] for t, d in zip(ids[start:], pl)]
            top = [sorted(((int(i), v["logprob"]) for i, v in d.items() if v.get("rank", 1) <= k), key=lambda x: -x[1])[:k] for d in pl]
            return lp, top
        except Exception:
            if att == 4:
                raise
            time.sleep(3)


Client.seq_lp_top = _seq_lp_top


def run_pool(jobs, fn, path, conc, tag, every=200):
    """Run fn(job) -> record dict in a thread pool, appending JSON lines to path."""
    import json
    lock = threading.Lock()
    t0 = time.time()
    k = fail = 0
    with cf.ThreadPoolExecutor(conc) as ex:
        futs = [ex.submit(fn, j) for j in jobs]
        for fut in cf.as_completed(futs):
            try:
                rec = fut.result()
                if rec is not None:
                    with lock, open(path, "a") as fh:
                        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            except Exception as e:
                fail += 1
                if fail <= 5:
                    print(f"[{tag}] FAILED {e!r}", flush=True)
            k += 1
            if k % every == 0 or k == len(jobs):
                print(f"[{tag}] {k}/{len(jobs)} failed={fail} {(time.time() - t0) / 60:.1f}m", flush=True)
    print(f"[{tag}] done {k}/{len(jobs)} failed={fail} gpu_hours={(time.time() - t0) / 3600:.2f}", flush=True)
    return fail
