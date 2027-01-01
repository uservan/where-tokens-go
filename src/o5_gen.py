"""Phase O lane D, O5 runner (design in o5_common). One process = one model x reader depth; native serving for Dory /
TML (run_i.sh server, --backend vllm|sglang --port) or the official Ouro sampler (envs/ouro, --model ouro, no server).
  --set nat | syn | trace   --which blind | dev | pilot   [--per N: ranks < N per stratum]
  blind / dev use the frozen sub25 subset; pilot uses every pilot row. trace needs the O4 writers of this model.
Resume by key (append-only JSON lines, torn lines ignored).
  bash script/run_i.sh GPU PORT dory 1 o5_dory1 'o5_gen.py --set nat --which dev'
  bash script/run_hf_ouro.sh GPU o5_ouro4 'o5_gen.py --model ouro --depth 4 --set syn --which dev'
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from o5_common import (CAP, CFG, GEN, HEADER, NAT_ARMS, SD, SEEDS, SYN_ARMS, TRACE_ARMS, canon_text, done_keys, key,  # noqa: E402
                       localize, out_path, suffix_seed, trace_text)


def select(Q, which, per):
    import od_ledger as L
    if which != "pilot":
        Q = [q for q in Q if q["sub25"]]
    return L.round_robin(Q, per)


def build_jobs(m, R, set_, which, per, enc, prompt_ids, hdr, dec=None, funnel=None):
    """-> (path, jobs). prompt_ids(text) -> native chat prompt ids; hdr: reasoning-block opener ids (TML header)."""
    import od_ledger as L
    path = out_path(m, R, set_, which)
    done = done_keys(path)
    funnel = funnel if funnel is not None else {}
    jobs = []
    if set_ in ("nat", "syn"):
        Q = select(L.natural(which) if set_ == "nat" else L.synthetic(which), which, per)
        arms = NAT_ARMS if set_ == "nat" else SYN_ARMS
        for q in Q:
            pids = None
            for arm in arms:
                t, info = canon_text(q, arm)
                if t is None:
                    funnel[(arm, info)] = funnel.get((arm, info), 0) + 1
                    continue
                funnel[(arm, "eligible")] = funnel.get((arm, "eligible"), 0) + 1
                for s in SEEDS:
                    k = key(m, q["qid"], set_, arm, R, s)
                    if k in done:
                        continue
                    pids = pids or prompt_ids(q["prompt_text"])
                    body = enc(t)
                    jobs.append(dict(k=k, q=q, set=set_, arm=arm, s=s, seed=suffix_seed(q["qid"], set_, s), writer=None,
                                     prompt=pids + hdr + body, info=dict(info, n_body=len(body), n_prompt=len(pids) + len(hdr))))
    elif set_ == "trace":
        from o4_common import writers
        S, D = SD[m]
        Q = select(L.natural(which), which, per)
        W = {P: writers(m, P, which) for P in (S, D)}
        for q in Q:
            for P in (S, D):
                w = W[P].get(q["qid"])
                if w is None:
                    funnel[("all", "missing_writer")] = funnel.get(("all", "missing_writer"), 0) + 1
                    continue
                nh = w["n_header"]
                reasoning = dec(w["ids"][nh:w["n_reason"]])
                loc, why = localize(q, reasoning)
                if loc is None:
                    funnel[("all", why)] = funnel.get(("all", why), 0) + 1
                    continue
                funnel[("all", "eligible")] = funnel.get(("all", "eligible"), 0) + 1
                for arm in TRACE_ARMS:
                    t = trace_text(q, reasoning, loc, arm)
                    for s in SEEDS:
                        k = key(m, q["qid"], set_, arm, R, s, writer=P)
                        if k in done:
                            continue
                        body = enc(t)
                        jobs.append(dict(k=k, q=q, set=set_, arm=arm, s=s, seed=suffix_seed(q["qid"], set_, s, writer=P),
                                         writer=P, prompt=w["prompt_ids"] + w["ids"][:nh] + body,
                                         info=dict(n_body=len(body), n_prompt=len(w["prompt_ids"]) + nh, anchor_char=loc["start"],
                                                   anchor_line=loc["line"], slot_value=q["anchor"]["value"] if arm == "intact" else (
                                                       q["anchor"]["foil"] if arm == "incorrect" else None),
                                                   writer_key=w["key"], writer_n_reason=w["n_reason"] - nh)))
    else:
        raise SystemExit(set_)
    return path, jobs


def rec(m, R, which, j, fr, out, oids, end_id, t0, **extra):
    q = j["q"]
    return dict(key=j["k"], cfg=CFG, model=m, reader=R, set=j["set"], which=which, qid=q["qid"], dataset=q["dataset"],
                domain=q["domain"], stratum=q["stratum"], group=q["group"], split=q["split"], rank=q["rank"], kind=q["kind"],
                gold=q["gold"], n_options=q["n_options"], arm=j["arm"], seed=j["s"], sampler_seed=j["seed"], writer=j["writer"],
                n_prefix=len(j["prompt"]), finish=fr, out=out, ids=oids, n_gen=len(oids), closed=end_id in oids,
                n_reason=oids.index(end_id) if end_id in oids else len(oids), t_sec=round(time.time() - t0, 2), **j["info"],
                **extra)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--backend", default="hf")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--set", required=True)
    ap.add_argument("--which", default="blind")
    ap.add_argument("--per", type=int, default=0)
    ap.add_argument("--conc", type=int, default=192)
    ap.add_argument("--blk", type=int, default=512)
    ap.add_argument("--bmax", type=int, default=96)
    ap.add_argument("--kv_gb", type=float, default=0)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    os.makedirs(GEN, exist_ok=True)
    m, R = a.model, a.depth
    tag = f"o5 {a.set} {a.which} {m} r{R}"
    funnel = {}
    if m == "ouro":
        import torch
        import ouro_hf as O
        gate = json.load(open("results/phase_i/i1/validation.json")).get(str(R), {})
        if not gate.get("gate_pass"):
            print(f"[{tag}] SKIPPED: Phase I gate failed {gate}", flush=True)
            return
        model, tok = O.load(R)
        eos = {tok.convert_tokens_to_ids("<|im_end|>")}
        hdr = tok("<think>\n", add_special_tokens=False)["input_ids"]
        end_id = tok.convert_tokens_to_ids("</think>")
        enc = lambda t: tok(t, add_special_tokens=False)["input_ids"]
        dec = lambda ids: tok.decode(ids, skip_special_tokens=False)
        path, jobs = build_jobs(m, R, a.set, a.which, a.per, enc, lambda t: O.prompt_ids(tok, t), hdr, dec, funnel)
    else:
        from g_gen_util import Client, run_pool
        c = Client(m, a.backend, a.port)
        hdr = c.enc(HEADER[m]) if HEADER[m] else []
        dec = lambda ids: c.tok.decode(ids, skip_special_tokens=False)
        path, jobs = build_jobs(m, R, a.set, a.which, a.per, c.enc, c.prompt_ids, hdr, dec, funnel)
    print(f"[{tag}] funnel {sorted(funnel.items())}", flush=True)
    if a.limit:
        jobs = jobs[:a.limit]
    print(f"[{tag}] todo={len(jobs)}", flush=True)
    t_all = time.time()
    fail = 0
    if m == "ouro":
        for b0 in range(0, len(jobs), a.blk):
            part = jobs[b0:b0 + a.blk]
            t0 = time.time()
            kv = (a.kv_gb or max(8.0, torch.cuda.mem_get_info()[0] / 1e9 - 14)) * 1e9
            with open(path, "a") as fh:
                for i, o, f in O.decode_pool(model, R, [j["prompt"] for j in part], [j["seed"] for j in part], CAP, eos, kv,
                                             a.bmax, log=lambda s: print(f"[{tag}] {s}", flush=True)):
                    fh.write(json.dumps(rec(m, R, a.which, part[i], f, dec(o), o, end_id, t0, batch="pool"), ensure_ascii=False) + "\n")
                    fh.flush()
            print(f"[{tag}] block {b0 // a.blk + 1}: {len(part)} jobs {time.time() - t0:.0f}s left={len(jobs) - b0 - len(part)}", flush=True)
    else:
        def one(j):
            t0 = time.time()
            fr, out, oids = c.gen(j["prompt"], j["seed"], CAP)
            return rec(m, R, a.which, j, fr, out, oids, c.end_id, t0)
        fail = run_pool(jobs, one, path, a.conc, tag)
    print(f"[{tag}] wall_hours={(time.time() - t_all) / 3600:.3f} jobs={len(jobs)}", flush=True)
    raise SystemExit(3 if fail else 0)


if __name__ == "__main__":
    main()
