"""Phase N2 Ouro runner (official checkpoint + remote code in envs/ouro, the validated Phase I static-cache sampler
ouro_hf.decode_pool; no server). Same tasks, keys, seeds, cuts and arms as n2_gen.py:
  w  --set nat|syn|pilot [--per N] [--sub20]        writer at --depth, seed 14101, cap 8192
  c  [--writers 1,4] [--cuts 512] [--arms clean]    reader at --depth, seeds 14102/14103, 4096 new tokens
The depth's Phase I gate (results/phase_i/i1/validation.json gate_pass) must hold, else the task is skipped.
Jobs are pooled in large blocks so the continuous batch stays full (Ouro throughput is the N2 budget bottleneck).
  JKL_DTYPE= bash script/run_hf_ouro.sh GPU n2w_ouro4 'n2_ouro.py --task w --depth 4 --set pilot'
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n2_common import (CFG, GEN, MAIN_CUT, READER_SEEDS, SD, SUFFIX, WRITER_CAP, WRITER_SEED, done_keys, gen_seed,  # noqa: E402
                       items, key, round_robin)
from n2_gen import build_prefix, cont_path, writer_path, writers  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--set", default="nat")
    ap.add_argument("--per", type=int, default=0)
    ap.add_argument("--sub20", action="store_true")
    ap.add_argument("--writers", default="")
    ap.add_argument("--cuts", default=str(MAIN_CUT))
    ap.add_argument("--arms", default="clean")
    ap.add_argument("--blk", type=int, default=512)
    ap.add_argument("--bmax", type=int, default=96)
    ap.add_argument("--kv_gb", type=float, default=0)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    import torch
    import ouro_hf as O
    m, P = "ouro", a.depth
    gate = json.load(open("results/phase_i/i1/validation.json")).get(str(P), {})
    if not gate.get("gate_pass"):
        print(f"[n2 ouro p{P}] SKIPPED: Phase I gate failed {gate}", flush=True)
        return
    os.makedirs(GEN, exist_ok=True)
    model, tok = O.load(P)
    eos = {tok.convert_tokens_to_ids("<|im_end|>")}
    think = tok("<think>\n", add_special_tokens=False)["input_ids"]
    end_id = tok.convert_tokens_to_ids("</think>")
    enc = lambda t: tok(t, add_special_tokens=False)["input_ids"]
    dec = lambda ids: tok.decode(ids, skip_special_tokens=False)
    tag = f"n2 {a.task} {a.set} ouro p{P}"
    jobs = []
    if a.task == "w":
        path = writer_path(m, P, a.set)
        Q = round_robin(items(a.set), a.per)
        if a.sub20:
            Q = [q for q in Q if q["sub20"]]
        done = done_keys(path)
        for q in Q:
            k = key("w", m, q["qid"], writer=P, seed=WRITER_SEED, budget=WRITER_CAP)
            if k not in done:
                p = O.prompt_ids(tok, q["prompt_text"]) + think
                jobs.append(dict(k=k, q=q, prompt=p, seed=gen_seed("w", q["qid"], WRITER_SEED), cap=WRITER_CAP))
    elif a.task == "c":
        path = cont_path(m, P)
        S, D = SD[m]
        wl = [int(x) for x in a.writers.split(",")] if a.writers else [S, D]
        W = {Pw: writers(m, Pw) for Pw in wl}
        cuts = [int(x) for x in a.cuts.split(",")]
        arms = a.arms.split(",")
        done = done_keys(path)
        for q in round_robin(items("nat"), a.per):
            for Pw in wl:
                w = W[Pw].get(q["qid"])
                if w is None:
                    continue
                for cut in cuts:
                    if (cut != MAIN_CUT and not q["sub20"]) or w["n_reason"] <= cut:
                        continue
                    for arm in arms:
                        if arm != "clean" and (not q["sub20"] or cut != MAIN_CUT):
                            continue
                        for s in READER_SEEDS:
                            k = key("c", m, q["qid"], writer=Pw, reader=P, seed=s, cut=cut, arm=arm, budget=SUFFIX)
                            if k in done:
                                continue
                            ids, info = build_prefix(arm, w, 0, cut, enc, dec, q["qid"])
                            jobs.append(dict(k=k, q=q, w=w, cut=cut, arm=arm, s=s, prompt=ids, info=info, cap=SUFFIX,
                                             seed=gen_seed("c", q["qid"], Pw, cut, arm, s)))
    else:
        raise SystemExit(a.task)
    if a.limit:
        jobs = jobs[:a.limit]
    print(f"[{tag}] todo={len(jobs)}", flush=True)
    t_all, ntok = time.time(), 0
    for b0 in range(0, len(jobs), a.blk):
        part = jobs[b0:b0 + a.blk]
        t0 = time.time()
        kv = (a.kv_gb or max(8.0, torch.cuda.mem_get_info()[0] / 1e9 - 14)) * 1e9
        with open(path, "a") as fh:
            for i, o, f in O.decode_pool(model, P, [j["prompt"] for j in part], [j["seed"] for j in part], part[0]["cap"], eos, kv,
                                         a.bmax, log=lambda s: print(f"[{tag}] {s}", flush=True)):
                j, q = part[i], part[i]["q"]
                ntok += len(o)
                base = dict(key=j["k"], cfg=CFG, model=m, qid=q["qid"], dataset=q["dataset"], domain=q["domain"],
                            group=q["group"], split=q["split"], sub20=q["sub20"], kind=q["kind"], gold=q["gold"],
                            n_options=q["n_options"], finish=f, out=dec(o), ids=o, n_gen=len(o), closed=end_id in o,
                            n_reason=o.index(end_id) if end_id in o else len(o), batch="pool", t_sec=round(time.time() - t0, 2))
                if a.task == "w":
                    rec = dict(base, task="w", set=a.set, P=P, family=q.get("family"), length=q.get("length"), seed=WRITER_SEED,
                               sampler_seed=j["seed"], budget=WRITER_CAP, n_prompt=len(j["prompt"]), prompt_ids=j["prompt"],
                               n_header=0)
                else:
                    rec = dict(base, task="c", reader=P, writer=j["w"]["P"], cut=j["cut"], arm=j["arm"], seed=j["s"],
                               sampler_seed=j["seed"], n_prefix=len(j["prompt"]), n_header=0, writer_key=j["w"]["key"], **j["info"])
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                fh.flush()
        print(f"[{tag}] block {b0 // a.blk + 1}: {len(part)} jobs {time.time() - t0:.0f}s left={len(jobs) - b0 - len(part)}", flush=True)
    print(f"[{tag}] done wall_hours={(time.time() - t_all) / 3600:.3f} tokens={ntok} jobs={len(jobs)}", flush=True)


if __name__ == "__main__":
    main()
