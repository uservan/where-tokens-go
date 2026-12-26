"""Phase G §G1: natural free generation on the frozen six-new-set manifest (one server = one model/depth).

Prompt = native chat template with generation prompt (as in the Phase B/D generators); T 0.6, top-p 0.95, cap 32768
generated tokens. Seeds 1701/1702/1703: sampling seed = hash(qid, seed), identical across depths and models (paired).
Raw generated ids are stored; reasoning tokens are counted from ids (index of the reasoning delimiter, else censored).
--pilot: 10 items per dataset that are NOT in the manifest (next eligible by hash), seed 1701 only, separate output.
Resume by exact key. Shards by qid hash.
  bash script/run_v3.sh G PORT tml 3 g1tml3_0 'g1_gen.py --shard 0 --nshard 2'
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import threading
import time

import requests
from transformers import AutoTokenizer

from c_run import sha
from loops import MODELS

MAN = "outputs/phase_g/manifest/g1_questions.jsonl"
OUT = "outputs/phase_g/g1"
CAP = 32768
SEEDS = (1701, 1702, 1703)
END = {"tml": "<|end_message|>", "dory": "</think>"}


def pilot_rows():
    import g_data
    items = g_data.raw_items()
    man = {(r["dataset"], r["native_id"]) for r in map(json.loads, open(MAN))}
    over = {(r["dataset"], r["native_id"]) for r in map(json.loads, open("outputs/phase_g/manifest/g1_overlap.jsonl"))}
    rows = []
    for ds in g_data.TARGET:
        pool = sorted((it for it in items if it["dataset"] == ds and (ds, it["native_id"]) not in man | over),
                      key=lambda it: g_data.h("phase_g", ds, it["native_id"]))[:10]
        for k, it in enumerate(pool):
            if it["options"] is not None:
                K = len(it["options"])
                t = k % K
                others = [j for j in range(K) if j != it["gold_idx"]]
                perm = others[:t] + [it["gold_idx"]] + others[t:]
                body = it["stem"].strip() + "\n\n" + "\n".join(f"({g_data.LET[j]}) {it['options'][p].strip()}" for j, p in enumerate(perm))
                rows.append(dict(dataset=ds, qid=f"g1pilot-{ds}-{it['native_id']}", kind="mc", gold=g_data.LET[t],
                                 n_options=K, prompt_text=f"{g_data.INSTR['mc']}\n\n{body}", split="pilot"))
            else:
                rows.append(dict(dataset=ds, qid=f"g1pilot-{ds}-{it['native_id']}", kind=ds, gold=it["gold"],
                                 prompt_text=f"{g_data.INSTR[ds]}\n\n{it['stem'].strip()}", split="pilot"))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--backend", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--nshard", type=int, default=1)
    ap.add_argument("--seeds", default="1701,1702,1703")
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--concurrency", type=int, default=160)
    a = ap.parse_args()
    m, P = a.model, a.depth
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    end_id = tok(END[m], add_special_tokens=False)["input_ids"]
    assert len(end_id) == 1
    end_id = end_id[0]
    rows = pilot_rows() if a.pilot else [json.loads(l) for l in open(MAN)]
    seeds = [1701] if a.pilot else [int(s) for s in a.seeds.split(",")]
    rows = [r for r in rows if int(hashlib.sha1(r["qid"].encode()).hexdigest(), 16) % a.nshard == a.shard]
    os.makedirs(OUT, exist_ok=True)
    path = f"{OUT}/{'pilot_' if a.pilot else ''}{m}_p{P}.s{a.shard}of{a.nshard}.jsonl"
    done = {json.loads(l)["key"] for l in open(path)} if os.path.exists(path) else set()
    jobs = []
    for r in rows:
        ids = tok(tok.apply_chat_template([{"role": "user", "content": r["prompt_text"]}], tokenize=False,
                                          add_generation_prompt=True), add_special_tokens=False)["input_ids"]
        for s in seeds:
            ss = int(sha(["g1", r["qid"], s])[:7], 16)
            key = sha([m, P, r["qid"], r["prompt_hash"] if "prompt_hash" in r else sha(r["prompt_text"]), s, CAP])
            if key not in done:
                jobs.append((dict(model=m, depth=P, dataset=r["dataset"], qid=r["qid"], split=r["split"], kind=r["kind"],
                                  gold=r["gold"], seed=s, sampling_seed=ss, key=key, n_prompt=len(ids)), ids))
    jobs.sort(key=lambda j: (seeds.index(j[0]["seed"]), j[0]["n_prompt"]))  # first seed across all sets first
    print(f"[g1 {m} p{P} s{a.shard}/{a.nshard}] todo={len(jobs)} done={len(done)}", flush=True)
    url = f"http://127.0.0.1:{a.port}"
    served = requests.get(f"{url}/v1/models").json()["data"][0]["id"] if a.backend == "vllm" else None
    lock = threading.Lock()
    t0 = time.time()
    stat = {"tok": 0}

    def one(j):
        meta, ids = j
        ts = time.time()
        for att in range(5):
            try:
                if a.backend == "sglang":
                    r = requests.post(f"{url}/generate", json={"input_ids": ids, "sampling_params": {
                        "temperature": 0.6, "top_p": 0.95, "max_new_tokens": CAP, "skip_special_tokens": False,
                        "sampling_seed": meta["sampling_seed"]}}, timeout=14400).json()
                    fr, out, oids = (r["meta_info"].get("finish_reason") or {}).get("type"), r["text"], r["output_ids"]
                else:
                    r = requests.post(f"{url}/v1/completions", json={
                        "model": served, "prompt": ids, "temperature": 0.6, "top_p": 0.95, "max_tokens": CAP,
                        "seed": meta["sampling_seed"], "skip_special_tokens": False, "spaces_between_special_tokens": False,
                        "return_token_ids": True}, timeout=14400).json()
                    fr, out, oids = r["choices"][0]["finish_reason"], r["choices"][0]["text"], r["choices"][0]["token_ids"]
                if fr == "abort":
                    raise RuntimeError("abort")
                break
            except Exception:
                if att == 4:
                    raise
                time.sleep(5)
        rec = dict(meta, finish=fr, out=out, out_ids=oids, n_gen=len(oids),
                   n_reason=oids.index(end_id) if end_id in oids else len(oids), closed=end_id in oids,
                   wall_sec=round(time.time() - ts, 2))
        with lock:
            stat["tok"] += len(oids)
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
                    print(f"[g1 {m} p{P}] FAILED {e!r}", flush=True)
            k += 1
            if k % 100 == 0 or k == len(jobs):
                el = time.time() - t0
                print(f"[g1 {m} p{P}] {k}/{len(jobs)} failed={fail} {stat['tok'] / el:.0f} tok/s {el / 60:.1f}m", flush=True)
    print(f"[g1 {m} p{P}] done {k}/{len(jobs)} failed={fail} gpu_hours={(time.time() - t0) / 3600:.2f}", flush=True)


if __name__ == "__main__":
    main()
