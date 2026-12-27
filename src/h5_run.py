"""Phase H §H5: extend the G5 paths to a 16,384-token continuation deadline (same paths, longer allowance).

Paths: all 480 G5 questions x 2 seeds x arms all_S, all_D, deep512, sham512, deep2048, sham2048 (11,520 over both
models). Each G5 path is reassembled from outputs/phase_g/g5 (prefix + window + finishing segment, identical ids and
boundaries). A path that already ended (stop) is kept as is. An unfinished path (its last segment hit the length limit)
is continued from its exact token ids with the arm's final reader (S for all_S / windows / shams, D for all_D) up to
16,384 continuation tokens in total. The original sampler state cannot be restored, so the extension uses a fresh
seed hash(qid, seed, 'h5ext') shared across arms (common random numbers); this is labelled 'continued'.
4096 reproduction check (--repro N): for N unfinished paths per reader, regenerate the final G5 segment from its
exact context and seed and record token-level agreement with the stored segment.
  bash script/run_v3.sh G PORT tml 1 h5_tml1 'h5_run.py'      (S reader)
  bash script/run_v3.sh G PORT tml 5 h5_tml5 'h5_run.py'      (D reader: all_D only)
  -> outputs/phase_h/gen/h5_{m}_p{P}.jsonl, h5repro_{m}_p{P}.jsonl
"""
import argparse
import json
import os

from c_run import sha as csha
from h_gen import CFG, load_jsonl, sha

G5 = "outputs/phase_g/g5"
OUT = "outputs/phase_h/gen"
DEEP = {"tml": 5, "dory": 4}
ARMS = ("all_S", "all_D", "deep512", "sham512", "deep2048", "sham2048")
TOTAL = 16384


def paths(m):
    """-> list of dict(qid, seed, arm, ctx_ids (prompt + all generated), n_cont, finished, segs, last)"""
    ld = lambda n: {r["key"]: r for r in load_jsonl(f"{G5}/{n}_{m}.jsonl")}
    pre, s1, dd, s2 = ld("prefix"), ld("s1"), ld("dd"), ld("s2")
    out = []
    for p in pre.values():
        s = p["seed"]
        k = lambda arm: csha([m, p["qid"], s, arm])
        for arm in ARMS:
            parts = None
            if p["early"]:
                parts = [p]
            elif arm in ("all_S", "all_D"):
                r = (s1 if arm == "all_S" else dd).get(k(arm))
                parts = [p, r] if r else None
            else:
                x, W = ("deep", arm[4:]) if arm.startswith("deep") else ("sham", arm[4:])
                w = (dd if x == "deep" else s1).get(k(f"{x}{W}_win"))
                if w is not None:
                    if w["early"]:
                        parts = [p, w]
                    else:
                        f = s2.get(k(f"{x}{W}"))
                        parts = [p, w, f] if f else None
            if parts is None:
                continue
            gen = [t for x in parts for t in x["ids"]]
            out.append(dict(qid=p["qid"], seed=s, arm=arm, prompt_ids=p["prompt_ids"], gen_ids=gen, n_cont=len(gen),
                            finished=parts[-1]["finish"] != "length", last=parts[-1], n_parts=len(parts)))
    return out


def main():
    ap = argparse.ArgumentParser()
    for k in ("model", "backend"):
        ap.add_argument(f"--{k}", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--repro", type=int, default=40)
    ap.add_argument("--conc", type=int, default=128)
    a = ap.parse_args()
    from g_gen_util import Client, run_pool
    m = a.model
    c = Client(m, a.backend, a.port)
    deep = a.depth == DEEP[m]
    P = [x for x in paths(m) if (x["arm"] == "all_D") == deep]
    path = f"{OUT}/h5_{m}_p{a.depth}.jsonl"
    done = {r["key"] for r in load_jsonl(path)}
    jobs = []
    for x in P:
        key = sha([CFG, "h5", m, x["qid"], x["seed"], x["arm"], TOTAL])
        if key in done:
            continue
        jobs.append((x, key))

    def one(j):
        x, key = j
        rec = dict(key=key, task="h5", model=m, P=a.depth, qid=x["qid"], seed=x["seed"], arm=x["arm"], n_cont_g5=x["n_cont"],
                   finished_g5=x["finished"], n_parts=x["n_parts"])
        if x["finished"] or x["n_cont"] >= TOTAL:
            return dict(rec, ext_ids=[], ext_text="", ext_finish=None, status="finished_in_g5")
        ids = x["prompt_ids"] + x["gen_ids"]
        fr, out, oids = c.gen(ids, int(sha([CFG, "h5ext", x["qid"], x["seed"]])[:7], 16), TOTAL - x["n_cont"])
        return dict(rec, ext_ids=oids, ext_text=out, ext_finish=fr, status="continued", n_ext=len(oids))
    print(f"[h5 {m} p{a.depth}] paths={len(P)} todo={len(jobs)} unfinished={sum(not x['finished'] for x, _ in jobs)}", flush=True)
    run_pool(jobs, one, path, a.conc, f"h5 {m} p{a.depth}")

    # reproduction of the final G5 segment (same context, same seed) for a hash-chosen sample of unfinished paths
    rp = f"{OUT}/h5repro_{m}_p{a.depth}.jsonl"
    if os.path.exists(rp):
        return
    unf = sorted([x for x in P if not x["finished"]], key=lambda x: sha(["h5repro", x["qid"], x["seed"], x["arm"]]))[:a.repro]
    from g5_run import SEEDS  # noqa: F401  (documents the seed source)
    seg_seed = lambda q, s, seg: int(csha(["g5", q, s, seg])[:7], 16)

    def rep(x):
        L = x["last"]
        ctx = x["prompt_ids"] + x["gen_ids"][:x["n_cont"] - L["n_gen"]] if "n_gen" in L else None
        if ctx is None:
            return None
        seg = {"all_S": "cont_all", "all_D": "cont_all"}.get(x["arm"], f"fin{x['arm'][4:]}" if x["n_parts"] == 3 else f"win{x['arm'][4:]}")
        fr, out, oids = c.gen(ctx, seg_seed(x["qid"], x["seed"], seg), len(L["ids"]))
        same = sum(a_ == b_ for a_, b_ in zip(oids, L["ids"]))
        first_div = next((i for i, (a_, b_) in enumerate(zip(oids, L["ids"])) if a_ != b_), min(len(oids), len(L["ids"])))
        return dict(model=m, P=a.depth, qid=x["qid"], seed=x["seed"], arm=x["arm"], n=len(L["ids"]), n_same_pos=same,
                    exact=oids == L["ids"], first_divergence=first_div)
    run_pool(unf, rep, rp, 40, f"h5repro {m} p{a.depth}")


if __name__ == "__main__":
    main()
