"""Phase N5 statistical lock: freeze design, eligibility counts, sample plan and analysis code hashes before any blind
suffix outcome exists -> results/phase_n/manifest/n5_manifest.json (no prompts, no ids). Refuses to overwrite.
  .venv/bin/python src/n5_manifest.py --plan '{"dory": {"core": 0}, "ouro": {"core": 160}}'
(0 = every eligible blind item; N = the first N of the frozen cell-interleaved order = balanced rounds.)
"""
import argparse
import collections
import hashlib
import json
import os
import time

from n5_common import (CAP, CAP_LONG, CAPS, CFG, MAN, N_SITES, NAT_PER_SET, PREFIX_TOK, RES5, ROW_SEEDS, WRITER_SEED,
                       arm_specs, cell_of, load_jsonl, sub10, sub25)

OUTP = "results/phase_n/manifest/n5_manifest_{m}.json"
CODE = ("src/n5_common.py", "src/n5_engine.py", "src/n5_run.py", "src/n5_stats.py", "src/i_boot.py")


def fsha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    plan = json.loads(a.plan)
    assert len(plan) == 1, "one model per manifest"
    OUT = OUTP.format(m=next(iter(plan)))
    if os.path.exists(OUT):
        raise SystemExit(f"{OUT} exists (frozen); never overwritten")
    models = {}
    for m, blocks in plan.items():
        p = f"{MAN}/n5_prefix_{m}_n.jsonl"
        X = load_jsonl(p)
        el = [x for x in X if x["eligible"]]
        cnt = collections.Counter((x["kind"], x["split"], cell_of(x)) for x in el)
        why = collections.Counter((x["kind"], x["split"], x.get("reason")) for x in X if not x["eligible"])
        det = json.load(open(f"{RES5}/det_{m}.json"))
        models[m] = dict(prefix_manifest=os.path.basename(p), prefix_sha=fsha(p), n_items=len(X), n_eligible=len(el),
                         src=sorted({x.get("src") for x in el}),
                         eligible_by_cell={f"{k[0]}|{k[1]}|{k[2]}": v for k, v in sorted(cnt.items())},
                         ineligible={f"{k[0]}|{k[1]}|{k[2]}": v for k, v in sorted(why.items())},
                         blind_synth_eligible=sum(1 for x in el if x["kind"] == "synth" and x["split"] == "blind"),
                         blind_synth_sub25=sum(1 for x in el if x["kind"] == "synth" and x["split"] == "blind" and sub25(x["qid"])),
                         blind_synth_sub10=sum(1 for x in el if x["kind"] == "synth" and x["split"] == "blind" and sub10(x["qid"])),
                         det_gate=det["gate_pass"], packed_pass=det["packed_pass"], mid_layer=det["mid_layer"], D=det["D"],
                         plan=blocks)
    arms = {b: [dict(arm=n, **{k: (sorted(v) if isinstance(v, frozenset) else v) for k, v in sp.items()
                               if k != "sites"}, n_sites=len(sp["sites"]),
                     sites=(sorted(sp["sites"])[:4] + ["..."] if len(sp["sites"]) > 4 else sorted(sp["sites"])))
                for n, sp in arm_specs(b, "blind")] for b in ("core", "dose", "nat", "long", "stress")}
    out = dict(cfg=CFG, frozen=time.strftime("%Y-%m-%dT%H:%M:%S%z"), note=a.note,
               design=dict(prefix_tokens=PREFIX_TOK, n_sites=N_SITES, site_convention="step 0 = forward of the last "
                           "prefix token (predicts suffix token 1); edits at steps 0-31", cap=CAP, cap_long=CAP_LONG,
                           caps_rescored=list(CAPS), writer_seed=WRITER_SEED, row_seeds=list(ROW_SEEDS),
                           sampler="T .6, top-p .95, one CPU generator per row seeded by (model, qid, seed): common random "
                                   "numbers across arms", stop="EOS only; edits stop on finish; early exits never replaced",
                           edit="h_last -> h_last - alpha * dir at the pass-D output of the middle physical core block, same "
                                "forward, downstream recomputed and cached", random="isotropic unit direction per (model, qid, "
                                "seed, site) scaled to ||u|| of that site", nat_per_set=NAT_PER_SET,
                           subsets="dose = frozen hash 25% (n5_sub25), long = frozen hash 10% (n5_sub10)"),
               arms=arms,
               primary=dict(test="N5-<model>", contrast="rollback32_minus_random32", measure="fp_suffix_tokens@2048",
                            sample="synthetic blind, block core", weighting="seeds within item, items within family x "
                            "length cell, cells equal", inference="cluster bootstrap over base problems, 10,000 draws, seed "
                            "417, centered plus-one two-sided p; Holm over the six Phase N primaries (lane A)",
                            secondary="rollback32 - native, random32 - native, identity - native; cost / success at 512 / "
                            "1024 / 2048, wrong, capped, parse failure, collapse; early finishes in window counted "
                            "separately with an exclusion sensitivity; BH within lane"),
               hold_rule="a model is held if identity - native exceeds repeat noise (identity is exactly 0 by construction; "
                         "checked in det and in every core block)",
               code_sha={c: fsha(c) for c in CODE}, models=models)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w"), indent=1)
    print(json.dumps({m: dict(n_eligible=v["n_eligible"], blind=v["blind_synth_eligible"], plan=v["plan"])
                      for m, v in models.items()}))


if __name__ == "__main__":
    main()
