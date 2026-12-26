"""E1 text-only timing intervention (docs/phase-d-expansion.md §4), TML.

An internal mid-decode depth switch would need synthesized KV for the passes that were not run on earlier tokens
(unvalidated), so this is the text-mediated variant. At fixed saved prefixes of the SHALLOW source trace
(k = 0 / 256 / 512 reasoning tokens) a 128-token window is generated at depth 1 or 5 (same seed), then the resulting
ids are replayed and the trace is finished:
  arm SS : shallow window, shallow reader       (always shallow)
  arm DS : deep window,    shallow reader       (intervention: one deep 128-token window)
  arm DD : deep window,    deep reader          (always deep reference)
The reader re-encodes prompt + prefix + window with its own cache, so DS is a text-mediated effect that includes
prefix re-encoding, not an isolated internal depth switch. Window tokens count toward length; a window that ends
the whole answer is kept as an early ending of its arm. Cap: 32768 - k for window + finish.
Questions: v2 frame e1_w1 (30 GPQA + 30 OlympiadBench, held out from D2/D1 wave 1, chosen before outcomes);
eligible if the shallow source has > 512 + 128 reasoning tokens. Two paired seeds.
Phases follow the server depth: at depth 5 -> deep windows, then DD finishes; at depth 1 -> shallow windows, then
SS and DS finishes.

  bash script/run_v3.sh G P tml 5 e1d5 'e1_text.py --out outputs/phase_d_v2/e1'   (then the same at depth 1)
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
from force_answer import prefix_text
from loops import MODELS
from v3_frame import RAW_DIRS, reasoning_of

SITES = [0, 256, 512]
W = 128
CAP = 32768
ARMS = {"SS": (1, 1), "DS": (5, 1), "DD": (5, 5)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="tml")
    ap.add_argument("--backend", default="sglang")
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--frame", default="outputs/phase_d_v2/frame/frame_questions.jsonl")
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--select", default="w1", choices=["w1", "w2"])
    ap.add_argument("--concurrency", type=int, default=96)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    assert a.model == "tml" and a.depth in (1, 5)
    tok = AutoTokenizer.from_pretrained(MODELS["tml"]["repo"], trust_remote_code=True)
    enc = lambda s: tok(s, add_special_tokens=False)["input_ids"]
    from data import load_questions
    pre = enc(prefix_text("tml", "\x00").split("\x00")[0])
    frame = [json.loads(l) for l in open(a.frame)]
    if a.select == "w1":
        frame = [r for r in frame if r["e1_w1"]]
    else:  # w2: next 60 OlympiadBench items unused by D2/D1/E1 wave 1 (frame order) + all 60 AIME items
        oly = [r for r in sorted(frame, key=lambda r: r["order"]) if r["dataset"] == "olympiad"
               and not (r["d2_w1"] or r["d1_w1"] or r["e1_w1"])][:60]
        frame = oly + [r for r in frame if r["dataset"] == "aime"]
    sel = {(r["dataset"], r["qid"]): r for r in frame}
    prompts = {}
    for ds in {d for d, _ in sel}:
        for q in load_questions(ds, 10 ** 6):
            if (ds, q["qid"]) in sel:
                assert q["prompt_hash"] == sel[(ds, q["qid"])]["prompt_hash"]
                prompts[(ds, q["qid"])] = enc(tok.apply_chat_template([{"role": "user", "content": q["prompt_text"]}],
                                                                      tokenize=False, add_generation_prompt=True))
    src = {}
    for d in RAW_DIRS:
        for fn in sorted(os.listdir(d)):
            if fn.startswith("tml_"):
                for l in open(os.path.join(d, fn)):
                    r = json.loads(l)
                    k = (r["dataset"], r["qid"])
                    if r["seed"] == 42 and r["passes"] == 1 and k in sel and k not in src:
                        src[k] = enc(reasoning_of("tml", r["raw"])[0])
    os.makedirs(a.out, exist_ok=True)
    wpath, fpath = f"{a.out}/windows.jsonl", f"{a.out}/finish.jsonl"
    url = f"http://127.0.0.1:{a.port}"
    lock = threading.Lock()

    def gen(ids, n, seed):
        for attempt in range(5):
            try:
                r = requests.post(f"{url}/generate", json={"input_ids": ids, "sampling_params": {
                    "temperature": 0.6, "top_p": 0.95, "max_new_tokens": n, "skip_special_tokens": False,
                    "sampling_seed": seed}}, timeout=14400).json()
                fr = (r["meta_info"].get("finish_reason") or {}).get("type")
                if fr == "abort":
                    raise RuntimeError("abort")
                out_ids = r.get("output_ids")
                return r["text"], out_ids if out_ids is not None else enc(r["text"]), fr, out_ids is not None
            except Exception:
                if attempt == 4:
                    raise
                time.sleep(5)

    def run(jobs, fn, path, label):
        k = fail = 0
        t0 = time.time()
        with cf.ThreadPoolExecutor(a.concurrency) as ex:
            for fut in cf.as_completed([ex.submit(fn, j) for j in jobs]):
                try:
                    rec = fut.result()
                    with lock, open(path, "a") as fh:
                        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                except Exception as e:
                    fail += 1
                    if fail <= 5:
                        print(f"[e1 {label}] FAILED {e!r}", flush=True)
                k += 1
                if k % 50 == 0 or k == len(jobs):
                    print(f"[e1 {label}] {k}/{len(jobs)} failed={fail} {(time.time() - t0) / 60:.1f}m", flush=True)

    items = []
    excl = 0
    for (ds, q), r in sorted(sel.items()):
        if len(src.get((ds, q), [])) <= SITES[-1] + W:
            excl += 1
            continue
        for k in SITES:
            for rep in range(a.seeds):
                items.append(dict(dataset=ds, qid=q, k=k, rep=rep, gold=r["gold"],
                                  wseed=int(sha(["e1w", ds, q, k, rep])[:7], 16),
                                  fseed=int(sha(["e1f", ds, q, k, rep])[:7], 16),
                                  prefix=prompts[(ds, q)] + pre + src[(ds, q)][:k]))
    print(f"[e1 p{a.depth}] questions={len(sel)} ineligible={excl} items={len(items)}", flush=True)
    # phase 1: windows at this depth
    wdone = {}
    if os.path.exists(wpath):
        for l in open(wpath):
            w = json.loads(l)
            wdone[(w["dataset"], w["qid"], w["k"], w["rep"], w["w_depth"])] = w

    def window(it):
        t = time.time()
        text, ids, fr, exact = gen(it["prefix"], W, it["wseed"])
        return dict({k: v for k, v in it.items() if k != "prefix"}, w_depth=a.depth, w_ids=ids, w_text=text,
                    w_finish=fr, w_n=len(ids), ids_exact=exact, prefix_hash=sha(it["prefix"]), w_sec=round(time.time() - t, 2))

    todo = [it for it in items if (it["dataset"], it["qid"], it["k"], it["rep"], a.depth) not in wdone]
    run(todo, window, wpath, f"window p{a.depth}")
    for l in open(wpath):
        w = json.loads(l)
        wdone[(w["dataset"], w["qid"], w["k"], w["rep"], w["w_depth"])] = w
    # phase 2: finishes whose reader runs at this depth
    fdone = set()
    if os.path.exists(fpath):
        fdone = {(f["dataset"], f["qid"], f["k"], f["rep"], f["arm"]) for f in map(json.loads, open(fpath))}
    eos = {tok.convert_tokens_to_ids("<|content_model_end_sampling|>"), tok.eos_token_id}
    jobs = []
    for it in items:
        for arm, (wd, rd) in ARMS.items():
            key = (it["dataset"], it["qid"], it["k"], it["rep"], wd)
            if rd != a.depth or key not in wdone or (it["dataset"], it["qid"], it["k"], it["rep"], arm) in fdone:
                continue
            jobs.append((it, arm, wdone[key]))

    def finish(j):
        it, arm, w = j
        wd, rd = ARMS[arm]
        meta = dict({k: v for k, v in it.items() if k != "prefix"}, arm=arm, w_depth=wd, r_depth=rd, w_n=w["w_n"],
                    w_finish=w["w_finish"], w_text=w["w_text"])
        if w["w_finish"] == "stop" or (w["w_ids"] and w["w_ids"][-1] in eos):  # early ending kept in its arm
            return dict(meta, f_text="", f_n=0, f_finish="ended_in_window", f_sec=0.0,
                        passes_executed=w["w_n"] * wd, budget_unused=CAP - it["k"] - w["w_n"])
        t = time.time()
        budget = CAP - it["k"] - w["w_n"]
        text, ids, fr, _ = gen(it["prefix"] + w["w_ids"], budget, it["fseed"])
        return dict(meta, f_text=text, f_n=len(ids), f_finish=fr, f_sec=round(time.time() - t, 2),
                    passes_executed=w["w_n"] * wd + len(ids) * rd, budget_unused=budget - len(ids))

    run(jobs, finish, fpath, f"finish p{a.depth}")
    print(f"[e1 p{a.depth}] done", flush=True)


if __name__ == "__main__":
    main()
