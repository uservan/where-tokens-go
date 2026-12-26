"""Phase G §G6 validation reference from the serving backend at maximum depth: greedy 16-token continuations of 100
fixed G2 development prompts (world A, no hint, assistant start). Label log-prob references come from G2 scores.
  bash script/run_v3.sh G PORT tml 5 g6ref_tml 'g6_ref.py'  -> outputs/phase_g/g6/ref_{m}.jsonl
"""
import argparse
import json
import os

from g_gen_util import Client

OUT = "outputs/phase_g/g6"


def fixed_prompts():
    inst = [json.loads(l) for l in open("outputs/phase_g/g2/instances.jsonl")]
    dev = [r for r in inst if r["split"] == "dev"]
    return dev[::max(1, len(dev) // 100)][:100]


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    c = Client(a.model, a.backend, a.port)
    with open(f"{OUT}/ref_{a.model}.jsonl", "w") as fh:
        for r in fixed_prompts():
            ids = c.prompt_ids(r["worlds"]["A"]["prompt_text"])
            fr, out, oids = c.gen(ids, 0, 16, temperature=0.0, top_p=1.0)
            fh.write(json.dumps(dict(base=r["base"], depth=a.depth, prompt_ids=ids, greedy=oids)) + "\n")
    print(f"[g6ref {a.model}] done")


if __name__ == "__main__":
    main()
