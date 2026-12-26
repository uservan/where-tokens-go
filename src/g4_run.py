"""Phase G §G4: restore / delete steps in natural solutions; continuations at one reader depth per server.

Candidates are frozen in outputs/phase_g/g3/pairs_{g0,g1}.jsonl (g3_align.py, before any continuation). Arms
(every inserted text is followed by "\\n\\n" when the cut is at a paragraph start, else by a space):
  D prefix (D reasoning up to the anchor):  D_intact | D_restored (+ missing S step) | D_neutral (+ length-matched
                                            restatement) | D_corrupt (+ the step with a minimally corrupted value)
  S prefix (S reasoning up to the step):    S_intact (+ the step) | S_deleted (nothing) | S_neutral (+ restatement)
                                            | S_retdel (step kept, an earlier verified retained step deleted; if any)
Reader depths S = 1 and D = 5 (TML) / 4 (Dory), seeds 2701-2703 (sampling seed hashed with qid, identical across arms
and readers), T .6, top-p .95, 2,048 new tokens for every arm (context checked). A frozen 20% subset (hash) reruns
all arms at 8,192 new tokens (--long). Outcome: final answer graded as in G0/G1; noncompletion (no final answer
inside the allowance) counts as failure and is reported separately. Immediate forced answers: g34_forced.py.
  bash script/run_v3.sh G PORT tml 1 g4_tml1 'g4_run.py' 'g4_run.py --long'
"""
import argparse
import json
import os

from c_run import sha
from g_gen_util import END, Client, run_pool

OUT = "outputs/phase_g/g4"
SEEDS = (2701, 2702, 2703)


def sep_for(prefix):
    """Boundary formatting: a paragraph break after the insert when the cut is at a paragraph start, else a space."""
    return "\n\n" if not prefix or prefix.endswith("\n") else " "


def variants(r):
    g = r["g4"]
    S, Dt = r["s_reason"], r["d_reason"]
    d0 = Dt[:g["d_anchor"]]
    s0 = S[:g["s_step_start"]]
    sd, ss = sep_for(d0), sep_for(s0)
    v = {"D_intact": d0, "D_restored": d0 + g["step_text"] + sd, "D_neutral": d0 + g["neutral_text"] + sd,
         "D_corrupt": d0 + g["corrupted_text"] + sd,
         "S_intact": s0 + g["step_text"] + ss, "S_deleted": s0, "S_neutral": s0 + g["neutral_text"] + ss}
    rc = g.get("retained_ctrl")
    if rc and rc["b"] <= g["s_step_start"]:
        v["S_retdel"] = S[:rc["a"]] + S[rc["b"]:g["s_step_start"]] + g["step_text"] + ss
    return v


def candidates(model):
    rows = []
    for which in ("g0", "g1"):
        fn = f"outputs/phase_g/g3/pairs_{which}.jsonl"
        if os.path.exists(fn):
            rows += [r for r in map(json.loads, open(fn)) if r["model"] == model and r["g4"]]
    return rows


def qtexts(rows):
    qt = {}
    if any(r["which"] == "g0" for r in rows):
        from data import load_questions
        for ds in {r["dataset"] for r in rows if r["which"] == "g0"}:
            for q in load_questions(ds, 12100 if ds == "mmlupro" else 10 ** 6):
                qt[q["qid"]] = q["prompt_text"]
    for q in map(json.loads, open("outputs/phase_g/manifest/g1_questions.jsonl")):
        qt[q["qid"]] = q["prompt_text"]
    return qt


def long_subset(qid):
    return int(sha(["g4long", qid])[:8], 16) % 5 == 0


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--long", action="store_true")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    c = Client(a.model, a.backend, a.port)
    rows = candidates(a.model)
    qt = qtexts(rows)
    allow = 8192 if a.long else 2048
    path = f"{OUT}/cont_{a.model}_r{a.depth}{'_long' if a.long else ''}.jsonl"
    done = {json.loads(l)["key"] for l in open(path)} if os.path.exists(path) else set()
    jobs = []
    for r in rows:
        if a.long and not long_subset(r["qid"]):
            continue
        p_ids = c.prompt_ids(qt[r["qid"]])
        for arm, text in variants(r).items():
            ids = p_ids + c.enc(text)
            if len(ids) + allow > 40000:
                continue
            for s in SEEDS:
                key = sha([a.model, a.depth, r["qid"], arm, s, allow])
                if key not in done:
                    jobs.append((r, arm, s, key, ids))

    def one(j):
        r, arm, s, key, ids = j
        fr, out, oids = c.gen(ids, int(sha(["g4", r["qid"], s])[:7], 16), allow)
        return dict(key=key, model=a.model, reader=a.depth, which=r["which"], dataset=r["dataset"], qid=r["qid"],
                    split=r["split"], arm=arm, seed=s, allow=allow, gold=r["gold"], qkind=r["qkind"], finish=fr, out=out,
                    n_gen=len(oids), closed=c.end_id in oids, n_prefix=len(ids), value=r["g4"]["value"],
                    corrupted_value=r["g4"]["corrupted_value"])
    print(f"[g4 {a.model} r{a.depth}{' long' if a.long else ''}] candidates={len(rows)} todo={len(jobs)}", flush=True)
    run_pool(jobs, one, path, 200, f"g4 {a.model} r{a.depth}")


if __name__ == "__main__":
    main()
