"""Phase O3 (lane C): randomized note intervention. One runner = one model x reader depth (fresh prefill per request).

For every item: common prefix (prompt + native header + canonical partial derivation ending before the target
update), then arm clean (nothing) or one unverified note at the same boundary (neutral / correct / wrong / irrelevant),
then free continuation up to 2048 new tokens at T .6 top-p .95. Suffix seeds 15101 / 15102; the sampler seed depends
only on (item, world, seed), so it is shared across arms and readers (common random numbers). All arms x seeds of a
question are queued together in a hash-randomized order (exec_rank). Every output is kept (wrong, capped, malformed).

Tasks:
  gen  --set dev|pilot|blind [--block N: cumulative frozen blocks] [--arms ...] [--limit N]
       -> outputs/phase_o/c/o3_{model}_d{P}.jsonl
  ext  frozen sub10: capped (length) outputs continued for 2048 more tokens from the same path (total 4096)
       -> outputs/phase_o/c/o3x_{model}_d{P}.jsonl
  val  generation repeat check on excluded items (same seed twice, 64 tokens) + note token lengths per arm
       -> outputs/phase_o/c/o3val_{model}_d{P}.jsonl
  bash script/run_i.sh GPU PORT tml 5 o3_tml5 'o3_run.py --task gen --set pilot'
  bash script/run_hf_ouro.sh GPU o3_ouro4 'o3_run.py --model ouro --depth 4 --dtype bf16 --task gen --set pilot'
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from o3_common import (ARMS, CAP, CFG, EXT_CAP, GEN, SD, SEEDS, all_paths, assign_blocks, done_keys, gen_seed, h256,  # noqa: E402
                       in_shard, key, ledger_sha, load_items, load_jsonl, note_text, o3_prefix, out_path, require_ledger,
                       sha, sub10, suffix_seed)


def path(kind, m, P, shard=None):
    return out_path(kind, m, P, shard)


def role(m, P):
    S, D = SD[m]
    return "S" if P == S else "D" if P == D else "mid"


def select(a, items):
    items = [it for it in items if it["synthetic"] == (a.kind == "synthetic")]
    blk = assign_blocks([it for it in items if it["split"] == "blind"])
    if a.set == "blind":
        Q = [it for it in items if it["split"] == "blind" and (not a.block or blk[it["qid"]][0] <= a.block)]
    else:
        Q = [it for it in items if it["split"] == a.set]
    for it in Q:
        it["blk"] = blk.get(it["qid"], (0, 0))[0]
    if a.per:   # first N per stratum in frozen hash order (pilot: 8 per model / length bin)
        by = {}
        for it in sorted(Q, key=lambda it: h256("o3_pilot", it["stratum"], it["base"])):
            by.setdefault(it["stratum"], []).append(it)
        Q = [it for v in by.values() for it in v[:a.per]]
    if a.sub10:
        Q = [it for it in Q if sub10(it)]
    Q = [it for it in Q if in_shard(it["qid"], a.shard)]
    Q.sort(key=lambda it: (it["blk"], h256("o3_order", it["qid"], it.get("world"))))
    return Q[:a.limit] if a.limit else Q


def base_rec(a, E, it, arm, s, P):
    return dict(cfg=CFG, set=a.set, model=a.model, depth=P, reader=role(a.model, P), runtime=E.runtime, qid=it["qid"],
                base=it["base"], dataset=it["dataset"], domain=it["domain"], stratum=it["stratum"], split=it["split"],
                block=it.get("blk"), world=it.get("world"), pair=it.get("pair"), synthetic=it["synthetic"],
                difficulty=it.get("difficulty"), kind=it["kind"], gold=it["gold"], n_options=it["n_options"], arm=arm,
                seed=s, sub10=sub10(it), value=it["value"], wrong_value=it.get("wrong_value"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--backend", default="hf")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--task", default="gen", choices=("gen", "ext", "val"))
    ap.add_argument("--set", default="pilot")
    ap.add_argument("--block", type=int, default=0)
    ap.add_argument("--per", type=int, default=0)
    ap.add_argument("--sub10", action="store_true")
    ap.add_argument("--arms", default=",".join(ARMS))
    ap.add_argument("--seeds", default=",".join(map(str, SEEDS)))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--conc", type=int, default=256)
    ap.add_argument("--dtype", default="bf16")
    ap.add_argument("--blk", type=int, default=512)
    ap.add_argument("--bmax", type=int, default=96)
    ap.add_argument("--ledger", default=None)
    ap.add_argument("--kind", default="natural", choices=("natural", "synthetic"))
    ap.add_argument("--shard", default=None, help="i/n: this lane's hash shard of the items (own output file)")
    a = ap.parse_args()
    from o3_backend import engine
    os.makedirs(GEN, exist_ok=True)
    m, P = a.model, a.depth
    arms, seeds = a.arms.split(","), [int(x) for x in a.seeds.split(",")]
    items = load_items(a.ledger)
    tag = f"o3 {a.task} {a.set} {a.kind} {m} d{P}" + (f" shard {a.shard}" if a.shard else "")
    require_ledger(items, tag)
    lsha = ledger_sha(a.ledger)
    E = engine(a)
    Q = select(a, items)
    jobs = []
    if a.task == "gen":
        out = path("o3", m, P, a.shard)
        done = done_keys(path("o3", m, P))
        for it in Q:
            pid = E.prompt_ids(it["prompt_text"])
            qj = []
            for arm in arms:
                if arm != "clean" and not (it["notes"].get(arm) or "").strip():
                    continue
                ids, nn = o3_prefix(E.enc, pid, E.hdr, it, arm)
                for s in seeds:
                    k = key("o3", m, P, it["qid"], it.get("world"), arm, s, CAP)
                    if k in done:
                        continue
                    qj.append(dict(k=k, it=it, arm=arm, s=s, ids=ids, n_note=nn, n_prefix=len(ids), cap=CAP,
                                   seed=suffix_seed(it["qid"], it.get("world"), s),
                                   rank=h256("o3_exec", it["qid"], it.get("world"), P, arm, s)))
            qj.sort(key=lambda j: j["rank"])   # randomized execution order within question
            jobs += qj
    elif a.task == "ext":
        out = path("o3x", m, P, a.shard)
        done = done_keys(path("o3x", m, P))
        want = {it["qid"] for it in Q if sub10(it)}
        byq = {(it["qid"], it.get("world")): it for it in Q}
        for r in (x for p in all_paths("o3", m, P) for x in load_jsonl(p)):
            if r["qid"] not in want or r["finish"] != "length" or r["arm"] not in arms:
                continue
            k = key("o3x", m, P, r["qid"], r.get("world"), r["arm"], r["seed"], EXT_CAP)
            it = byq.get((r["qid"], r.get("world")))
            if k in done or it is None:
                continue
            ids, nn = o3_prefix(E.enc, E.prompt_ids(it["prompt_text"]), E.hdr, it, r["arm"])
            assert len(ids) == r["n_prefix"], "prefix changed since generation"
            jobs.append(dict(k=k, it=it, arm=r["arm"], s=r["seed"], ids=ids + r["ids"], n_note=nn, n_prefix=len(ids),
                             cap=EXT_CAP - CAP, parent=r["key"], n_first=r["n_gen"],
                             seed=gen_seed("o3ext", r["qid"], r.get("world"), r["seed"])))
    else:   # val: repeat determinism + note lengths on excluded items
        out = path("o3val", m, P, a.shard)
        done = done_keys(path("o3val", m, P))
        hs = lambda it: h256("o3_val", it["qid"])  # noqa: E731
        g1 = sorted([it for it in items if it["split"] == "pilot" and not it["synthetic"]], key=hs)
        g2 = sorted([it for it in items if it["split"] == "dev" and not it["synthetic"]], key=hs)[:max(0, 50 - len(g1))]
        g3 = sorted([it for it in items if it["split"] == "pilot" and it["synthetic"]], key=hs)
        exc = (g1 + g2 + g3)[:a.limit or 100]
        for it in exc:
            pid = E.prompt_ids(it["prompt_text"])
            for rep in (0, 1):
                k = key("o3val", m, P, it["qid"], it.get("world"), "correct", rep)
                if k in done or not it["notes"].get("correct"):
                    continue
                ids, nn = o3_prefix(E.enc, pid, E.hdr, it, "correct")
                jobs.append(dict(k=k, it=it, arm="correct", s=rep, ids=ids, n_note=nn, n_prefix=len(ids), cap=64,
                                 seed=suffix_seed(it["qid"], it.get("world"), SEEDS[0]),
                                 lens={x: len(E.enc(note_text(it, x))) for x in ARMS}))
    print(f"[{tag}] todo={len(jobs)} runtime={E.runtime}", flush=True)
    t0, ntok, fail = time.time(), 0, 0
    with open(out, "a") as fh:
        got = set()
        for i, fr, oids, sec in E.gen_many(jobs, a.conc, tag, **({"blk": a.blk, "bmax": a.bmax} if m == "ouro" else {})):
            j = jobs[i]
            got.add(i)
            ntok += len(oids)
            rec = dict(key=j["k"], task=a.task, **base_rec(a, E, j["it"], j["arm"], j["s"], P), sampler_seed=j["seed"],
                       n_prefix=j["n_prefix"], n_note=j["n_note"], prefix_sha=sha(j["ids"][:j["n_prefix"]]),
                       finish=fr, out=E.dec(oids), ids=oids, n_gen=len(oids), closed=E.end_id in oids,
                       n_reason=oids.index(E.end_id) if E.end_id in oids else len(oids), sec=sec,
                       exec_rank=j.get("rank"), cap=j["cap"], ledger_sha=lsha, shard=a.shard)
            for x in ("parent", "n_first", "lens"):
                if x in j:
                    rec[x] = j[x]
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            if len(got) % 500 == 0:
                print(f"[{tag}] {len(got)}/{len(jobs)} {(time.time() - t0) / 60:.1f}m", flush=True)
    fail = len(jobs) - len(got)
    print(f"[{tag}] done wall_hours={(time.time() - t0) / 3600:.3f} tokens={ntok} jobs={len(jobs)} failed={fail}", flush=True)
    raise SystemExit(3 if fail else 0)


if __name__ == "__main__":
    main()
