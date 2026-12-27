"""Phase H generation lanes on synthetic state chains (one server = one model x depth).

Tasks (--task):
  pilot   8 pilot instances per family (length 8, excluded from analysis), natural CoT, seed 8101: throughput forecast
  h2      natural CoT, cap 8192.  --nmax N (first N per cell by frozen h2 order) --seeds 8101[,8102]
  h3      first 75 per cell by frozen h3 order; arms compact / prose (identical answer rule), seed 8101, cap 8192
  h4      first 50 per cell by frozen h4 order; canonical worked prefix through the midpoint, five arms
          (intact / deleted / neutral / incorrect / superseded), identical downstream request, seeds 8101/8102,
          cap 4096; plus the frozen 10% subset (h4 hash) at 8192 (--long)
Keys: sha([CFG, model, base, seed, depth, task, arm, budget]); restarts skip existing keys; partial lines are ignored.
Native template, temperature .6, top-p .95; sampler seed = hash(CFG, base, seed, task, arm, budget) shared across depths.
  bash script/run_v3.sh G PORT tml 5 h2w1_tml5 'h_gen.py --task h2 --nmax 50 --seeds 8101'
  -> outputs/phase_h/gen/{task}_{model}_p{depth}.jsonl
"""
import argparse
import hashlib
import json
import os
import time

import g2_tasks as G

CFG = "phase-h-v1"
OUT = "outputs/phase_h/gen"
MAN = "outputs/phase_h/manifest/h2_instances.jsonl"
HEAD = {"tml": "<|message_model|><|content_thinking|>", "dory": ""}


def sha(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True).encode()).hexdigest()[:16]


def load_jsonl(path):
    rows = []
    if os.path.exists(path):
        for l in open(path):
            try:
                rows.append(json.loads(l))
            except json.JSONDecodeError:
                pass  # a line cut by walltime / kill
    return rows


def instances():
    return [json.loads(l) for l in open(MAN)]


# ---------------- prompts ----------------
STATE_NAME = {"modaff": "the value of x", "swap": "the contents of all five boxes", "pointer": "the current key",
              "bool": "the truth value of the next variable"}
COMPACT_FMT = {"modaff": "x{i} = <number>", "swap": "S{i} = [box 1 object, box 2 object, box 3 object, box 4 object, box 5 object]",
               "pointer": "k{i} = <key>", "bool": "<variable name> = <true or false>"}


def prompt_for(r, arm):
    base = r["worlds"]["A"]["prompt_text"]
    if arm in ("natural", "pilot"):
        return base
    L, fam = r["length"], r["family"]
    head, rest = base.split("\n\n", 1)
    if arm == "compact":
        ins = (f"In your reasoning, write every intermediate state using compact equations only: after each of the {L} steps, "
               f"write one line of the form {COMPACT_FMT[fam].format(i='i')} (for i = 1 to {L}), with no other words.")
    else:
        ins = (f"In your reasoning, explain every intermediate state in prose: for each of the {L} steps, describe in full "
               f"sentences what the step does and state {STATE_NAME[fam]} afterwards.")
    return head + " " + ins + "\n\n" + rest


# ---------------- H4 canonical worked prefix ----------------
def step_line(r, i, value, prev):
    fam, inst = r["family"], r["inst"]
    if fam == "modaff":
        a, b = inst["ops"][i - 1]
        return f"Step {i}: x = ({a} * {prev} + {b}) mod 97 = {value}."
    if fam == "swap":
        p, q = inst["ops"][i - 1]
        return f"Step {i}: swap box {p + 1} and box {q + 1}; now {value}."
    if fam == "pointer":
        return f"Step {i}: {prev} -> {value}."
    n = inst["names"]
    return f"Rule {i}: {n[i - 1]} is {prev}, so {n[i]} is {value}."


FILL = "Let me keep the steps in order and read each rule carefully before moving on to the next one, without skipping anything here".split()


def neutral(tok, n_tokens):
    words = []
    for w in FILL * 4:
        words.append(w)
        if len(tok(" ".join(words) + ".", add_special_tokens=False)["input_ids"]) >= n_tokens:
            break
    return " ".join(words) + "."


def h4_variants(r, tok):
    """-> {arm: reasoning text}, meta. Steps 1..k with k = L // 2; request identical across arms."""
    L, k = r["length"], r["length"] // 2
    A, B = r["worlds"]["A"]["states"], r["worlds"]["B"]["states"]
    lines = [step_line(r, i, A[i], A[i - 1]) for i in range(1, k + 1)]
    wrong = step_line(r, k, B[k], A[k - 1])
    req = f"\nNow continue with step {k + 1}."
    intro = "Let me work through the steps one at a time.\n"
    n_mid = len(tok(lines[-1], add_special_tokens=False)["input_ids"])
    v = {"intact": lines, "deleted": lines[:-1], "neutral": lines[:-1] + [neutral(tok, n_mid)],
         "incorrect": lines[:-1] + [wrong], "superseded": lines[1:]}
    out = {a: intro + "\n".join(ls) + req for a, ls in v.items()}
    ans = r["worlds"]["A"]["answer"]
    leak = r["family"] != "bool" and any(ans == s for s in A[:k + 1])
    meta = dict(k=k, mid=A[k], wrong_mid=B[k], wrong_answer=r["worlds"]["B"]["answer"], leak=leak,
                wrong_changes_answer=r["worlds"]["B"]["answer"] != ans and r["worlds"]["B"]["answer"] in r["options"])
    return out, meta


def long_subset(r):
    return int(sha(["h4long", r["base"]]), 16) % 10 == 0


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend", "task"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--nmax", type=int, default=300)
    ap.add_argument("--nmin", type=int, default=0)
    ap.add_argument("--seeds", default="8101")
    ap.add_argument("--long", action="store_true")
    ap.add_argument("--conc", type=int, default=192)
    ap.add_argument("--outdir", default=OUT, help="Phase I writes its new depths elsewhere (H outputs stay immutable)")
    a = ap.parse_args()
    from g_gen_util import Client, run_pool
    os.makedirs(a.outdir, exist_ok=True)
    c = Client(a.model, a.backend, a.port)
    seeds = [int(s) for s in a.seeds.split(",")]
    path = f"{a.outdir}/{a.task}_{a.model}_p{a.depth}.jsonl"
    done = {r["key"] for r in load_jsonl(path)}
    rows = instances()
    jobs = []
    if a.task in ("pilot", "h2", "h3"):
        if a.task == "pilot":
            sel, arms, cap = [r for r in rows if r["pilot"]], ["pilot"], 8192
        elif a.task == "h2":
            sel, arms, cap = [r for r in rows if not r["pilot"] and a.nmin <= r["h2_idx"] < a.nmax], ["natural"], 8192
        else:
            sel, arms, cap = [r for r in rows if not r["pilot"] and r["h3_idx"] < 75], ["compact", "prose"], 8192
        # balanced order: interleave cells so a partial run stays balanced
        sel = sorted(sel, key=lambda r: (r.get(f"{a.task}_idx", 0), r["family"], r["length"]))
        for s in seeds:
            for r in sel:
                for arm in arms:
                    key = sha([CFG, a.model, r["base"], s, a.depth, a.task, arm, cap])
                    if key not in done:
                        jobs.append((r, s, arm, cap, key, c.prompt_ids(prompt_for(r, arm)), None))
    elif a.task == "h4":
        cap = 8192 if a.long else 4096
        sel = sorted([r for r in rows if not r["pilot"] and r["h4_idx"] < 50 and (not a.long or long_subset(r))],
                     key=lambda r: (r["h4_idx"], r["family"], r["length"]))
        seeds = seeds if a.seeds != "8101" else [8101, 8102]
        for s in seeds:
            for r in sel:
                vs, meta = h4_variants(r, c.tok)
                p_ids = c.prompt_ids(r["worlds"]["A"]["prompt_text"])
                for arm, text in vs.items():
                    key = sha([CFG, a.model, r["base"], s, a.depth, a.task, arm, cap])
                    if key not in done:
                        jobs.append((r, s, arm, cap, key, p_ids + c.enc(HEAD[a.model] + text), dict(meta, prefix=text)))
    else:
        raise SystemExit(a.task)

    def one(j):
        r, s, arm, cap, key, ids, meta = j
        t0 = time.time()
        fr, out, oids = c.gen(ids, int(sha([CFG, r["base"], s, a.task, arm, cap])[:7], 16), cap)
        rec = dict(key=key, cfg=CFG, task=a.task, model=a.model, P=a.depth, base=r["base"], family=r["family"], length=r["length"],
                   split=r["split"], seed=s, arm=arm, budget=cap, gold=r["worlds"]["A"]["gold"], n_prompt=len(ids),
                   finish=fr, out=out, ids=oids, n_gen=len(oids), closed=c.end_id in oids,
                   n_reason=oids.index(c.end_id) if c.end_id in oids else len(oids), t_sec=round(time.time() - t0, 2))
        if meta:
            rec["h4"] = meta
        return rec
    print(f"[h {a.task} {a.model} p{a.depth}] todo={len(jobs)}", flush=True)
    run_pool(jobs, one, path, a.conc, f"h {a.task} {a.model} p{a.depth}")


if __name__ == "__main__":
    main()
