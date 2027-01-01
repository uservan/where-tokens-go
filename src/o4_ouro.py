"""Phase O lane D, O4 Ouro runner (official checkpoint + remote code in envs/ouro; the validated Phase I / N2 static-cache
sampler ouro_hf.decode_pool; no server). Same tasks, keys, seeds, cuts, arms and records as o4_gen.py:
  w  --which blind|dev|pilot [--per N]                  writer at --depth, seed 15100, cap 2048
  c  [--cuts 128] [--arms correct,neutral] [--per N]     reader at --depth, writers 1 and 4, seeds 15101/15102
The depth's Phase I gate (results/phase_i/i1/validation.json gate_pass) must hold, else the task is skipped.
  JKL_DTYPE= bash script/run_hf_ouro.sh GPU o4w_ouro4 'o4_ouro.py --task w --depth 4 --which dev'
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from o4_common import GEN, MAIN_CUT, WRITER_CAP, build_prefix, writer_seed  # noqa: E402
from o4_gen import cont_jobs, crec, writer_jobs, wrec  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--which", default="blind")
    ap.add_argument("--per", type=int, default=0)
    ap.add_argument("--cuts", default=str(MAIN_CUT))
    ap.add_argument("--arms", default="correct,neutral")
    ap.add_argument("--blk", type=int, default=512)
    ap.add_argument("--bmax", type=int, default=96)
    ap.add_argument("--kv_gb", type=float, default=0)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--repeat", type=int, default=0)
    a = ap.parse_args()
    import torch
    import ouro_hf as O
    m, P = "ouro", a.depth
    gate = json.load(open("results/phase_i/i1/validation.json")).get(str(P), {})
    if not gate.get("gate_pass"):
        print(f"[o4 ouro p{P}] SKIPPED: Phase I gate failed {gate}", flush=True)
        return
    os.makedirs(GEN, exist_ok=True)
    model, tok = O.load(P)
    eos = {tok.convert_tokens_to_ids("<|im_end|>")}
    think = tok("<think>\n", add_special_tokens=False)["input_ids"]
    end_id = tok.convert_tokens_to_ids("</think>")
    enc = lambda t: tok(t, add_special_tokens=False)["input_ids"]
    dec = lambda ids: tok.decode(ids, skip_special_tokens=False)
    tag = f"o4 {a.task} {a.which} ouro p{P}"
    if a.task == "w":
        path, jobs = writer_jobs(m, P, a.which, a.per)
        for j in jobs:
            j["prompt"] = O.prompt_ids(tok, j["q"]["prompt_text"]) + think
            j["seed"], j["cap"] = writer_seed(j["q"]["qid"]), WRITER_CAP
    elif a.task == "c":
        path, jobs, skip = cont_jobs(m, P, a.which, a.per, [int(x) for x in a.cuts.split(",")], a.arms.split(","),
                                     repeat=a.repeat)
        print(f"[{tag}] skipped {skip}", flush=True)
        for j in jobs:
            j["prompt"], j["info"] = build_prefix(j["q"], j["arm"], j["w"], j["cut"], enc)
    else:
        raise SystemExit(a.task)
    if a.limit:
        jobs = jobs[:a.limit]
    print(f"[{tag}] todo={len(jobs)}", flush=True)
    t_all, ntok = time.time(), 0
    # group equal caps so one decode_pool call serves a block (caps differ only by cut)
    jobs.sort(key=lambda j: -j["cap"])
    b0 = 0
    while b0 < len(jobs):
        cap = jobs[b0]["cap"]
        part = [j for j in jobs[b0:b0 + a.blk] if j["cap"] == cap]
        t0 = time.time()
        kv = (a.kv_gb or max(8.0, torch.cuda.mem_get_info()[0] / 1e9 - 14)) * 1e9
        with open(path, "a") as fh:
            for i, o, f in O.decode_pool(model, P, [j["prompt"] for j in part], [j["seed"] for j in part], cap, eos, kv,
                                         a.bmax, log=lambda s: print(f"[{tag}] {s}", flush=True)):
                j = part[i]
                ntok += len(o)
                if a.task == "w":
                    rec = wrec(m, P, a.which, j["q"], j["prompt"], j["seed"], f, dec(o), o, 0, end_id, t0, batch="pool")
                else:
                    rec = crec(m, P, a.which, j, j["prompt"], j["info"], f, dec(o), o, end_id, t0, batch="pool")
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                fh.flush()
        b0 += len(part)
        print(f"[{tag}] block: {len(part)} jobs cap {cap} {time.time() - t0:.0f}s left={len(jobs) - b0}", flush=True)
    print(f"[{tag}] done wall_hours={(time.time() - t_all) / 3600:.3f} tokens={ntok} jobs={len(jobs)}", flush=True)


if __name__ == "__main__":
    main()
