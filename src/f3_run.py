"""Phase F §5 (F3): prospective prevention / recovery interventions, text-mediated (fresh caches, text replay as in E1).

--calibrate (CPU, once, before any test generation): held-out test qids = 50 GPQA + 50 OlympiadBench per model, seed 42,
  excluding every qid in that model's E2 selections (legacy + Phase F) and the F2 unselected sample. Discovery data =
  existing D2 f = 0 shallow continuations (outputs/phase_d_v2/d2, replicate 0) on all OTHER GPQA/OlympiadBench qids.
  Saves thresholds and the discovery onset-time distribution (used for the random-timing arm) to
  outputs/phase_f/intervention/calibration_{m}.json and results/phase_f/intervention/ (frozen; refuses to overwrite).
Onset (token ids of the reasoning): windows of 128 tokens, non-overlapping from the start; repeated 8-gram fraction of a
  window = share of its positions j whose 8-gram ending at j occurred anywhere earlier in the reasoning; onset = end of
  the second of two consecutive windows with fraction >= 0.25 (alternative threshold 0.50 reported in analysis).
  Recovery = two consecutive windows < 0.10 after onset, or a valid correct answer.
Arms (prompt + opener, f = 0; 2 paired seeds; every arm has total budget 32768 generated tokens incl. windows):
  SS        shallow throughout                        DD        deep throughout (same seed as SS)
  EARLY     deep 128-token window at t = 0, then shallow
  RANDOM    SS up to t_r (drawn from the discovery onset distribution, seeded per qid/rep), deep 128, then shallow
  TRIGGER   SS up to its onset, deep 128, then shallow
  SHAM      SS up to its onset, fresh shallow 128 (new seed), then shallow
  SUSTAIN   SS up to its onset, then deep for the rest of the budget
  If the event time lies beyond the end of SS reasoning (no onset / ended earlier), the arm IS the SS trajectory.
Stages by server depth (each request a fresh text replay of the token ids so far):
  --stage s1 (depth 1): SS          --stage dd (depth D): DD + EARLY window
  --stage dw (depth D, after s1): RANDOM / TRIGGER windows and SUSTAIN continuation
  --stage s2 (depth 1, after dd + dw): shallow finishes of EARLY / RANDOM / TRIGGER, SHAM window + finish
Raw records (with ids, wall time, generated and replayed tokens per depth) -> outputs/phase_f/intervention/{m}_{stage}.jsonl
"""
import argparse
import collections
import concurrent.futures as cf
import glob
import json
import os
import random
import threading
import time

import requests
from transformers import AutoTokenizer

from c_run import sha
from force_answer import DEEP, prefix_text
from loops import MODELS

OUT = "outputs/phase_f/intervention"
RES = "results/phase_f/intervention"
CAP = 32768
W = 128
TH_ON, TH_ALT, TH_REC = 0.25, 0.50, 0.10
END = {"tml": "<|end_message|>", "dory": "</think>"}


def window_fracs(R, w=W):
    """repeated 8-gram fraction per non-overlapping w-token window, against all earlier reasoning"""
    seen, rep = set(), []
    for j in range(len(R)):
        g = tuple(R[j - 7:j + 1]) if j >= 7 else None
        rep.append(int(g is not None and g in seen))
        if g is not None:
            seen.add(g)
    return [sum(rep[i:i + w]) / len(rep[i:i + w]) for i in range(0, len(R) - w + 1, w)]


def onset(R, th=TH_ON):
    f = window_fracs(R)
    for i in range(1, len(f)):
        if f[i - 1] >= th and f[i] >= th:
            return (i + 1) * W
    return None


def calibrate(m, tok):
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(RES, exist_ok=True)
    path = f"{OUT}/calibration_{m}.json"
    assert not os.path.exists(path), "calibration is frozen"
    used = set()
    for f in (f"outputs/phase_d_v2/e2/selection_{m}.jsonl", f"outputs/phase_f/e2_expand/selection_{m}.jsonl"):
        used |= {(r["dataset"], r["qid"]) for r in map(json.loads, open(f))}
    f2 = {(r["dataset"], r["qid"]) for r in map(json.loads, open(f"outputs/phase_f/repeat_probability/items_{m}.jsonl"))
          if r["group"] == "unselected"}
    frame = [json.loads(l) for l in open("outputs/phase_d_v2/frame/frame_questions.jsonl")]
    rng = random.Random(42)
    test = []
    for ds in ("gpqa", "olympiad"):
        pool = sorted(r["qid"] for r in frame if r["dataset"] == ds and (ds, r["qid"]) not in used | f2)
        test += [(ds, q) for q in rng.sample(pool, min(50, len(pool)))]
    tset = set(test)
    on, n, n_alt = [], 0, 0
    for fn in sorted(glob.glob(f"outputs/phase_d_v2/d2/{m}_cont1.*.jsonl")):
        for l in open(fn):
            r = json.loads(l)
            if r["site"] != "frac_0" or r["replicate"] != 0 or r["dataset"] not in ("gpqa", "olympiad") \
                    or (r["dataset"], r["qid"]) in tset:
                continue
            R = tok(r["out"].split(END[m], 1)[0], add_special_tokens=False)["input_ids"]
            n += 1
            t = onset(R)
            n_alt += onset(R, TH_ALT) is not None
            if t is not None:
                on.append(t)
    cal = dict(model=m, test=[list(x) for x in test], n_test=len(test), excluded_e2=len(used), excluded_f2=len(f2),
               discovery_traces=n, discovery_onsets=len(on), discovery_onset_rate=round(len(on) / max(1, n), 4),
               discovery_onset_rate_alt=round(n_alt / max(1, n), 4), onset_times=sorted(on),
               thresholds=dict(window=W, onset=TH_ON, onset_alt=TH_ALT, recovery=TH_REC, ngram=8))
    json.dump(cal, open(path, "w"))
    json.dump({k: v for k, v in cal.items() if k not in ("test",)} | {"test_sha": sha(cal["test"])},
              open(f"{RES}/calibration_{m}.json", "w"), indent=1)
    print(f"[f3 calibrate {m}] test={len(test)} discovery={n} onsets={len(on)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--stage", choices=["s1", "dd", "dw", "s2"])
    ap.add_argument("--backend", default="sglang")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--depth", type=int, default=1)
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--concurrency", type=int, default=96)
    a = ap.parse_args()
    m, D = a.model, DEEP[a.model]
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    enc = lambda s: tok(s, add_special_tokens=False)["input_ids"]
    if a.calibrate:
        return calibrate(m, tok)
    want_depth = {"s1": 1, "dd": D, "dw": D, "s2": 1}[a.stage]
    assert a.depth == want_depth, f"stage {a.stage} needs depth {want_depth}"
    end_id = enc(END[m])[0]
    cal = json.load(open(f"{OUT}/calibration_{m}.json"))
    from data import load_questions
    pre = enc(prefix_text(m, "\x00").split("\x00")[0])
    need = {tuple(x) for x in cal["test"]}
    head = {}
    for ds in {d for d, _ in need}:
        for q in load_questions(ds, 10 ** 6):
            if (ds, q["qid"]) in need:
                head[(ds, q["qid"])] = enc(tok.apply_chat_template([{"role": "user", "content": q["prompt_text"]}],
                                                                   tokenize=False, add_generation_prompt=True)) + pre
    gold = {(r["dataset"], r["qid"]): r["gold"] for r in map(json.loads, open("outputs/phase_d_v2/frame/frame_questions.jsonl"))}
    rd = lambda st: {r["key"]: r for r in map(json.loads, open(f"{OUT}/{m}_{st}.jsonl"))} if os.path.exists(f"{OUT}/{m}_{st}.jsonl") else {}
    path = f"{OUT}/{m}_{a.stage}.jsonl"
    done = set(rd(a.stage))
    jobs = []  # (key, meta, input_ids, budget, seed)

    def add(arm, seg, ds, q, rep, ids, budget, seed, **kw):
        key = sha([m, arm, seg, ds, q, rep, sha(ids), budget, seed])
        if key not in done and budget > 0:
            jobs.append((key, dict(arm=arm, seg=seg, dataset=ds, qid=q, rep=rep, gold=gold[(ds, q)], n_input=len(ids),
                                   n_head=len(head[(ds, q)]), **kw), ids, budget, seed))

    sd = lambda *x: int(sha(["f3", m, *x])[:7], 16)
    if a.stage in ("s1", "dd"):
        for (ds, q) in sorted(need):
            for rep in range(a.seeds):
                h = head[(ds, q)]
                if a.stage == "s1":
                    add("SS", "full", ds, q, rep, h, CAP, sd(ds, q, rep))
                else:
                    add("DD", "full", ds, q, rep, h, CAP, sd(ds, q, rep))
                    add("EARLY", "win", ds, q, rep, h, W, sd(ds, q, rep, "EARLY", "win"), t=0)
    else:
        ss = {(r["dataset"], r["qid"], r["rep"]): r for r in rd("s1").values()}
        wins = {(x["arm"], x["dataset"], x["qid"], x["rep"]): x for x in list(rd("dd").values()) + list(rd("dw").values())
                if x["seg"] == "win"}
        rng_t = lambda ds, q, rep: random.Random(sd(ds, q, rep, "RANDOM")).choice(cal["onset_times"])
        for (ds, q, rep), r in sorted(ss.items()):
            h = head[(ds, q)]
            R = r["out_ids"][:r["n_reason"]]
            t_on = onset(R)
            t_r = rng_t(ds, q, rep)
            events = {"TRIGGER": t_on, "SHAM": t_on, "SUSTAIN": t_on, "RANDOM": t_r if t_r < len(R) else None}
            if a.stage == "dw":
                for arm in ("RANDOM", "TRIGGER"):
                    if events[arm] is not None:
                        t = events[arm]
                        add(arm, "win", ds, q, rep, h + R[:t], min(W, CAP - t), sd(ds, q, rep, arm, "win"), t=t)
                if t_on is not None:
                    add("SUSTAIN", "rest", ds, q, rep, h + R[:t_on], CAP - t_on, sd(ds, q, rep, "SUSTAIN", "rest"), t=t_on)
            else:
                for arm in ("EARLY", "RANDOM", "TRIGGER"):
                    w = wins.get((arm, ds, q, rep))
                    if w is None or w["finish"] != "length":  # no event, or reasoning/answer ended inside the window
                        continue
                    t = w["t"]
                    ids = h + R[:t] + w["out_ids"]
                    add(arm, "fin", ds, q, rep, ids, CAP - t - len(w["out_ids"]), sd(ds, q, rep, arm, "fin"), t=t)
                if t_on is not None:
                    add("SHAM", "win", ds, q, rep, h + R[:t_on], min(W, CAP - t_on), sd(ds, q, rep, "SHAM", "win"), t=t_on)
    # SHAM finish needs its own window first: run windows, then queue finishes in a second round within this stage
    url = f"http://127.0.0.1:{a.port}"
    served = requests.get(f"{url}/v1/models").json()["data"][0]["id"] if a.backend == "vllm" else None
    lock = threading.Lock()
    print(f"[f3 {m} {a.stage} p{a.depth}] todo={len(jobs)} done={len(done)}", flush=True)

    def gen(j):
        key, meta, ids, budget, seed = j
        t0 = time.time()
        for att in range(5):
            try:
                if a.backend == "sglang":
                    r = requests.post(f"{url}/generate", json={"input_ids": ids, "sampling_params": {
                        "temperature": 0.6, "top_p": 0.95, "max_new_tokens": budget, "skip_special_tokens": False,
                        "sampling_seed": seed}}, timeout=14400).json()
                    fr, out, oids = (r["meta_info"].get("finish_reason") or {}).get("type"), r["text"], r["output_ids"]
                    ttft = None
                else:
                    r = requests.post(f"{url}/v1/completions", json={
                        "model": served, "prompt": ids, "temperature": 0.6, "top_p": 0.95, "max_tokens": budget,
                        "seed": seed, "skip_special_tokens": False, "spaces_between_special_tokens": False,
                        "return_token_ids": True}, timeout=14400).json()
                    fr, out, oids = r["choices"][0]["finish_reason"], r["choices"][0]["text"], r["choices"][0]["token_ids"]
                    ttft = None
                if fr == "abort":
                    raise RuntimeError("abort")
                break
            except Exception:
                if att == 4:
                    raise
                time.sleep(5)
        n_reason = oids.index(end_id) if end_id in oids else len(oids)
        rec = dict(meta, key=key, depth=a.depth, seed=seed, budget=budget, finish=fr, out=out, out_ids=oids,
                   n_gen=len(oids), n_reason=n_reason, replay_tokens=len(ids), ttft=ttft, wall_sec=round(time.time() - t0, 2))
        with lock, open(path, "a") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return rec

    def run(js):
        k = fail = 0
        res = []
        with cf.ThreadPoolExecutor(a.concurrency) as ex:
            for fut in cf.as_completed([ex.submit(gen, j) for j in js]):
                try:
                    res.append(fut.result())
                except Exception as e:
                    fail += 1
                    if fail <= 5:
                        print(f"[f3 {m} {a.stage}] FAILED {e!r}", flush=True)
                k += 1
                if k % 25 == 0 or k == len(js):
                    print(f"[f3 {m} {a.stage}] {k}/{len(js)} failed={fail}", flush=True)
        return fail

    fail = run(jobs)
    if a.stage == "s2":  # second round: SHAM finishes after their windows
        done = set(rd("s2"))
        ss = {(r["dataset"], r["qid"], r["rep"]): r for r in rd("s1").values()}
        jobs = []
        for w in rd("s2").values():
            if w["arm"] == "SHAM" and w["seg"] == "win" and w["finish"] == "length":
                r = ss[(w["dataset"], w["qid"], w["rep"])]
                t = w["t"]
                ids = head[(w["dataset"], w["qid"])] + r["out_ids"][:t] + w["out_ids"]
                add("SHAM", "fin", w["dataset"], w["qid"], w["rep"], ids, CAP - t - len(w["out_ids"]),
                    sd(w["dataset"], w["qid"], w["rep"], "SHAM", "fin"), t=t)
        print(f"[f3 {m} s2] sham finishes todo={len(jobs)}", flush=True)
        fail += run(jobs)
    print(f"[f3 {m} {a.stage} p{a.depth}] done failed={fail}", flush=True)


if __name__ == "__main__":
    main()
