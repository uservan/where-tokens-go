"""Phase O0 Ouro N2 top-up runner (official checkpoint + remote code, envs/ouro; the validated Phase I static-cache
sampler ouro_hf.decode_pool, exactly as src/n2_ouro.py). Same keys, seeds (writer 14101 keyed per ID and shared across
depths; readers 14102/14103 keyed by ID x writer x cut x arm x seed, shared across readers), cut 512, caps (writer 8192,
continuation 4096), prefix construction (n2_gen.build_prefix) and record fields as N2. Writes ONLY to
outputs/phase_o/o0/gen/ and skips every key present in N2 (read-only) or O0 (resume by key; never regenerates a valid
pair). IDs come from the frozen manifest outputs/phase_o/o0/manifest_topup.json.
  w --block b1 --depth 4             writers for a block (b0 needs none)
  c --block b1 --depth 1 [--writers 1,4]   continuations; REFUSES (exit 4) while any writer of the block is missing,
                                     which is exactly the N2 block-2 ordering gap this lane repairs
  w --set pilot --depth 3            throughput pilot on the 64 excluded N2 pilot items (never analysed)
  bash script/run_hf_ouro.sh GPU o0w_b1_o4 'o0_ouro.py --task w --block b1 --depth 4'
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import o0_common as C0  # noqa: E402
from n2_common import CFG, MAIN_CUT, READER_SEEDS, SUFFIX, WRITER_CAP, WRITER_SEED, gen_seed, items  # noqa: E402


def plan_jobs(a, enc, dec, think, prompt_ids, skip=True):
    """-> (output path, jobs or None, rc). skip=False (tests only) also plans keys already present."""
    from n2_gen import build_prefix
    man = C0.load_manifest()
    Q = {q["qid"]: q for q in items("pilot" if a.set == "pilot" else "nat")}
    have = set()
    if a.task == "w":
        path = C0.wpath(C0.GEN0, a.depth, a.set)
        have = C0.keys_in(C0.wpath(C0.N2GEN, a.depth, a.set), path)
        ids = sorted(Q) if a.set == "pilot" else man["blocks"][a.block]
        jobs = []
        for qid in ids:
            k = C0.wkey(qid, a.depth)
            if skip and k in have:
                continue
            q = Q[qid]
            jobs.append(dict(k=k, q=q, prompt=prompt_ids(q["prompt_text"]) + think,
                             seed=gen_seed("w", qid, WRITER_SEED), cap=WRITER_CAP))
        return path, jobs, 0
    path = C0.cpath(C0.GEN0, a.depth)
    have = C0.keys_in(C0.cpath(C0.N2GEN, a.depth), path)
    wl = [int(x) for x in a.writers.split(",")] if a.writers else ([C0.MIDW] if a.block == "s20" else [C0.S, C0.D])
    W = {P: C0.writers_union(P) for P in wl}
    ids = man["blocks"][a.block]
    missing = [(q, P) for q in ids for P in wl if q not in W[P]]
    if missing:
        print(f"[o0 c {a.block} r{a.depth}] REFUSED: {len(missing)} writer traces of this block are missing "
              f"(e.g. depth {missing[0][1]}); run the writer lanes first", flush=True)
        return path, None, 4
    jobs = []
    for qid in ids:
        q = Q[qid]
        for P in wl:
            w = W[P][qid]
            if not C0.live(w, MAIN_CUT):
                continue
            for s in READER_SEEDS:
                k = C0.ckey(qid, P, a.depth, s)
                if skip and k in have:
                    continue
                pid, info = build_prefix("clean", w, 0, MAIN_CUT, enc, dec, qid)
                jobs.append(dict(k=k, q=q, w=w, cut=MAIN_CUT, arm="clean", s=s, prompt=pid, info=info, cap=SUFFIX,
                                 seed=gen_seed("c", qid, P, MAIN_CUT, "clean", s)))
    return path, jobs, 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True, choices=("w", "c"))
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--block", default="")
    ap.add_argument("--set", default="nat")
    ap.add_argument("--writers", default="")
    ap.add_argument("--blk", type=int, default=512)
    ap.add_argument("--bmax", type=int, default=96)
    ap.add_argument("--kv_gb", type=float, default=0)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    import torch
    import ouro_hf as O
    P = a.depth
    gate = json.load(open("results/phase_i/i1/validation.json")).get(str(P), {})
    if not gate.get("gate_pass"):
        print(f"[o0 ouro p{P}] REFUSED: Phase I gate failed {gate}", flush=True)
        return 3
    model, tok = O.load(P)
    eos = {tok.convert_tokens_to_ids("<|im_end|>")}
    think = tok("<think>\n", add_special_tokens=False)["input_ids"]
    end_id = tok.convert_tokens_to_ids("</think>")
    enc = lambda t: tok(t, add_special_tokens=False)["input_ids"]
    dec = lambda ids: tok.decode(ids, skip_special_tokens=False)
    path, jobs, rc = plan_jobs(a, enc, dec, think, lambda t: O.prompt_ids(tok, t))
    if jobs is None:
        return rc
    if a.limit:
        jobs = jobs[:a.limit]
    tag = f"o0 {a.task} {a.block or a.set} ouro p{P}"
    os.makedirs(C0.GEN0, exist_ok=True)
    print(f"[{tag}] todo={len(jobs)}", flush=True)
    t_all, ntok = time.time(), 0
    for b0 in range(0, len(jobs), a.blk):
        part = jobs[b0:b0 + a.blk]
        t0 = time.time()
        kv = (a.kv_gb or max(8.0, torch.cuda.mem_get_info()[0] / 1e9 - 14)) * 1e9
        with open(path, "a") as fh:
            for i, o, f in O.decode_pool(model, P, [j["prompt"] for j in part], [j["seed"] for j in part], part[0]["cap"],
                                         eos, kv, a.bmax, log=lambda s: print(f"[{tag}] {s}", flush=True)):
                j, q = part[i], part[i]["q"]
                ntok += len(o)
                base = dict(key=j["k"], cfg=CFG, phase="o0", block=a.block or a.set, model="ouro", qid=q["qid"],
                            dataset=q["dataset"], domain=q["domain"], group=q["group"], split=q["split"], sub20=q["sub20"],
                            kind=q["kind"], gold=q["gold"], n_options=q["n_options"], finish=f, out=dec(o), ids=o,
                            n_gen=len(o), closed=end_id in o, n_reason=o.index(end_id) if end_id in o else len(o),
                            batch="pool", t_sec=round(time.time() - t0, 2))
                if a.task == "w":
                    rec = dict(base, task="w", set=a.set, P=P, family=q.get("family"), length=q.get("length"),
                               seed=WRITER_SEED, sampler_seed=j["seed"], budget=WRITER_CAP, n_prompt=len(j["prompt"]),
                               prompt_ids=j["prompt"], n_header=0)
                else:
                    rec = dict(base, task="c", reader=P, writer=j["w"]["P"], cut=j["cut"], arm=j["arm"], seed=j["s"],
                               sampler_seed=j["seed"], n_prefix=len(j["prompt"]), n_header=0, writer_key=j["w"]["key"],
                               **j["info"])
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                fh.flush()
        print(f"[{tag}] block {b0 // a.blk + 1}: {len(part)} jobs {time.time() - t0:.0f}s left={len(jobs) - b0 - len(part)}",
              flush=True)
    print(f"[{tag}] done wall_hours={(time.time() - t_all) / 3600:.3f} tokens={ntok} jobs={len(jobs)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
