"""Phase G §G2 natural CoT: 50 base items per family x length (world A, fixed hash order) at S/D, seeds 1701/1702.
Free generation (native template, T .6, top-p .95, cap 32768). Midpoint mentions are parsed by g2_stats.
  bash script/run_v3.sh G PORT tml 5 g2cot_tml5 'g2_cot.py'  -> outputs/phase_g/g2/cot_{m}_p{P}.jsonl
"""
import argparse
import json
import os

from c_run import sha
from g_gen_util import Client, run_pool

OUT = "outputs/phase_g/g2"


def items():
    inst = [json.loads(l) for l in open(f"{OUT}/instances.jsonl")]
    cells = {}
    for r in sorted(inst, key=lambda r: sha(["g2cot", r["base"]])):
        cells.setdefault((r["family"], r["length"]), [])
        if len(cells[(r["family"], r["length"])]) < 50:
            cells[(r["family"], r["length"])].append(r)
    return [r for v in cells.values() for r in v]


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    a = ap.parse_args()
    c = Client(a.model, a.backend, a.port)
    path = f"{OUT}/cot_{a.model}_p{a.depth}.jsonl"
    done = {json.loads(l)["key"] for l in open(path)} if os.path.exists(path) else set()
    jobs = []
    for r in items():
        for s in (1701, 1702):
            key = sha([a.model, a.depth, r["base"], s])
            if key not in done:
                jobs.append((r, s, key))

    def one(j):
        r, s, key = j
        W = r["worlds"]["A"]
        ids = c.prompt_ids(W["prompt_text"])
        fr, out, oids = c.gen(ids, int(sha(["g2cot", r["base"], s])[:7], 16), 32768)
        return dict(key=key, model=a.model, P=a.depth, base=r["base"], family=r["family"], length=r["length"], split=r["split"],
                    seed=s, gold=W["gold"], finish=fr, out=out, n_gen=len(oids), closed=c.end_id in oids,
                    n_reason=oids.index(c.end_id) if c.end_id in oids else len(oids))
    print(f"[g2cot {a.model} p{a.depth}] todo={len(jobs)}", flush=True)
    run_pool(jobs, one, path, 200, f"g2cot {a.model} p{a.depth}")


if __name__ == "__main__":
    main()
