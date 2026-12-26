"""Phase G §G5: how much depth is needed? Windows of deep decoding after a shared shallow prefix (staged servers).

Items: 40 questions per natural set (6 original + 6 new), preselected by hash independent of correctness, identical
for both models; seeds 1701/1702. Stages (one server each):
  s1 (S server)  shared 256-token shallow prefix; ALL_S continuation (to 4,096 new tokens after the prefix);
                 sham windows: W in 128/512/2048 tokens at S from the prefix
  dd (D server)  ALL_D continuation; deep windows W in 128/512/2048 from the prefix
  s2 (S server)  finish every window and sham: re-encode prefix + window ids (identical replay boundary for a window
                 and its sham) and continue at S with the remaining 4,096 - W tokens
Seeds: hash(qid, seed, segment) - the window/sham segment seed is shared by W, and the finishing segment seed is shared
by a window and its sham. Early finishes (the prefix or a window reaches the end of the answer) keep their outcome for
every later arm (policy denominator unchanged). Interpretation: effects are mediated through generated text after
re-encoding. Realized compute (core passes, replay prefill included) is computed in g5_stats.py.
  bash script/run_v3.sh G PORT tml 1 g5s1_tml 'g5_run.py --stage s1'
"""
import argparse
import json
import os

from c_run import sha
from g_gen_util import Client, run_pool

OUT = "outputs/phase_g/g5"
WINDOWS = (128, 512, 2048)
CAP = 4096
PREFIX = 256
SEEDS = (1701, 1702)
SETS0 = ("gsm8k", "math500", "mmlupro", "olympiad", "aime", "gpqa")


def items():
    rows = []
    from data import load_questions
    for ds in SETS0:
        qs = load_questions(ds, 12100 if ds == "mmlupro" else 10 ** 6)
        for q in sorted(qs, key=lambda q: sha(["g5", q["qid"]]))[:40]:
            rows.append(dict(qid=q["qid"], dataset=ds, prompt_text=q["prompt_text"], gold=q["answer"], which="g0"))
    man = [json.loads(l) for l in open("outputs/phase_g/manifest/g1_questions.jsonl")]
    for ds in sorted({r["dataset"] for r in man}):
        for q in sorted((r for r in man if r["dataset"] == ds), key=lambda q: sha(["g5", q["qid"]]))[:40]:
            rows.append(dict(qid=q["qid"], dataset=ds, prompt_text=q["prompt_text"], gold=q["gold"], which="g1", kind=q["kind"],
                             n_options=q.get("n_options", 10)))
    return rows


def finished(c, oids, fr):
    """generation ended inside the segment (stop token), not by the length limit."""
    return fr != "length"


def load(path):
    return {r["key"]: r for r in map(json.loads, open(path))} if os.path.exists(path) else {}


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--stage", required=True, choices=["s1", "dd", "s2"])
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    c = Client(a.model, a.backend, a.port)
    m = a.model
    its = items()
    pre = load(f"{OUT}/prefix_{m}.jsonl")
    path = f"{OUT}/{a.stage}_{m}.jsonl"
    done = load(path)
    jobs = []
    seed = lambda q, s, seg: int(sha(["g5", q, s, seg])[:7], 16)
    if a.stage == "s1":
        # the prefix first (separate file), then segments
        todo = [(it, s) for it in its for s in SEEDS if sha([m, it["qid"], s, "prefix"]) not in pre]
        def mk_prefix(j):
            it, s = j
            ids = c.prompt_ids(it["prompt_text"])
            fr, out, oids = c.gen(ids, seed(it["qid"], s, "prefix"), PREFIX)
            return dict(key=sha([m, it["qid"], s, "prefix"]), qid=it["qid"], seed=s, prompt_ids=ids, ids=oids, text=out,
                        finish=fr, early=finished(c, oids, fr))
        run_pool(todo, mk_prefix, f"{OUT}/prefix_{m}.jsonl", 200, f"g5 {m} prefix")
        pre = load(f"{OUT}/prefix_{m}.jsonl")
    for it in its:
        for s in SEEDS:
            p = pre.get(sha([m, it["qid"], s, "prefix"]))
            if p is None or p["early"]:
                continue
            ctx = p["prompt_ids"] + p["ids"]
            if a.stage == "s1":
                segs = [("all_S", CAP - PREFIX, "cont_all")] + [(f"sham{W}_win", W, f"win{W}") for W in WINDOWS]
            elif a.stage == "dd":
                segs = [("all_D", CAP - PREFIX, "cont_all")] + [(f"deep{W}_win", W, f"win{W}") for W in WINDOWS]
            else:
                segs = []
                win = load(f"{OUT}/dd_{m}.jsonl")
                sham = load(f"{OUT}/s1_{m}.jsonl")
                for W in WINDOWS:
                    for arm, src in ((f"deep{W}", win), (f"sham{W}", sham)):
                        w = src.get(sha([m, it["qid"], s, f"{arm}_win"]))
                        if w is None or w["early"]:
                            continue
                        segs.append((arm, CAP - PREFIX - W, f"fin{W}", w["ids"]))
            for sg in segs:
                arm, budget, segname = sg[:3]
                key = sha([m, it["qid"], s, arm])
                if key in done:
                    continue
                ids = ctx + (sg[3] if len(sg) > 3 else [])
                jobs.append((it, s, arm, budget, segname, key, ids))

    def one(j):
        it, s, arm, budget, segname, key, ids = j
        fr, out, oids = c.gen(ids, seed(it["qid"], s, segname), budget)
        return dict(key=key, model=m, depth=a.depth, stage=a.stage, qid=it["qid"], dataset=it["dataset"], seed=s, arm=arm,
                    n_ctx=len(ids), ids=oids, text=out, finish=fr, early=finished(c, oids, fr), n_gen=len(oids))
    print(f"[g5 {m} {a.stage}] todo={len(jobs)}", flush=True)
    run_pool(jobs, one, path, 200, f"g5 {m} {a.stage}")


if __name__ == "__main__":
    main()
