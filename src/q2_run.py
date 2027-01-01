"""Phase Q2 (lane QA): states at the identical Q1 query sites, read-only, on the P0 readout backend.

Backend: Phase P lane PA's `p0_backend.Backend(m)` (jkl_hf.Runner fp32: Dory sdpa, Ouro official remote code), reused
read-only through its module (never edited). Gate per (model, depth) before anything is captured (q2_gate):
  P0 `readout_ok(m, P)` for depths P0 validates (Dory 1/4, Ouro 1/3/4); other native depths (Dory 2, Ouro 2) require
  the Phase N1 HF fp32 gate rows (greedy >= .99, median |lp err| <= .02; results/phase_n/validation_parts/n1.csv).
  TML has no validated HF path: Q2 state measures are unavailable for TML (its Q2 uses native distributions only).

Per heavy unit (frozen Q0 sub25, dev + blind, all worlds) and every gated native depth P, ONE uncached one-shot
forward of the exact Q1 pre-cut value sequence up to its first diverging candidate token:
  z_q  final normalized state at the query position (predicts the first candidate token)
  z_d  final normalized state at the first diverging position (predicts the diverging token)
  taps raw per-pass loop-end states at the query position (Dory: last core layer output per pass; Ouro: normalized
       state after each UT step) -- RAW PASS TAPS, labelled separately from the native depth-P output z_q
  head check: dvec = jkl_arch.gap_direction(value_tok, foil_tok) (Dory: per-token logit scale; no biases / softcaps in
       Dory or Ouro heads), dvec . z_d vs the readout's logit gap (algebraic check, not causal evidence)
Vectors -> outputs/phase_q/q2/vec/{m}/{key}.npz (private); scalars -> outputs/phase_q/q2/state_{m}.jsonl.
  bash script/run_hf.sh GPU phaseq_q2_dory 'q2_run.py --model dory'
  bash script/run_hf_ouro.sh GPU phaseq_q2_ouro 'q2_run.py --model ouro'
"""
import argparse
import csv
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from q_common import CFG, DEPTHS, MAN, O1_LEDGER, OUT, done_keys, ids_hash, in_shard, key, load_jsonl  # noqa: E402


def n1_hf_ok(m, P):
    p = "results/phase_n/validation_parts/n1.csv"
    if not os.path.exists(p):
        return False
    got = {}
    for r in csv.DictReader(open(p)):
        if r["model"] == m and r["variant"] == "hf_fp32" and str(r["depth"]) == str(P) and r["metric"] in ("greedy_agreement", "lp_err_median"):
            got[r["metric"]] = str(r["passes"]).lower() == "true"
    return len(got) == 2 and all(got.values())


def q2_gate(m, P):
    """-> (ok, source)."""
    if m == "tml":
        return False, "no validated TML HF path (N1/P0)"
    import p0_backend as PB
    if P in PB.P0_DEPTHS.get(m, ()):
        v = PB.verdict().get(f"{m}_p{P}")
        if v is None:
            return False, "P0 verdict not yet published"
        return bool(PB.readout_ok(m, P)), "P0 readout_validated"
    return n1_hf_ok(m, P), "N1 hf_fp32 gate (depth outside P0 grid)"


def prompt_ids(be, m, text):
    """identical to the Q1 runtime's prompt ids (o3_backend): Dory = chat template string path; Ouro = official
    template + '<think>\\n'."""
    tok = be.tok
    ids = tok(tok.apply_chat_template([{"role": "user", "content": text}], tokenize=False, add_generation_prompt=True),
              add_special_tokens=False)["input_ids"]
    if m == "ouro":
        ids = ids + tok("<think>\n", add_special_tokens=False)["input_ids"]
    return ids


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=("dory", "ouro"))
    ap.add_argument("--depth", type=int, default=0)      # accepted for runner compatibility; all gated depths run
    ap.add_argument("--set", default="dev,blind")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--shard", default=None)
    a, _ = ap.parse_known_args()
    m = a.model
    gates = {P: q2_gate(m, P) for P in DEPTHS[m]}
    ds = [P for P, (ok, _) in gates.items() if ok]
    print(f"[q2 {m}] gates {gates}", flush=True)
    os.makedirs(f"{OUT}/q2", exist_ok=True)
    json.dump({str(P): dict(ok=ok, source=s) for P, (ok, s) in gates.items()}, open(f"{OUT}/q2/gate_{m}.json", "w"), indent=1)
    if len(ds) < 2:
        print(f"[q2 {m}] VALIDATION-BLOCKED: fewer than two gated depths ({ds})", flush=True)
        return
    import numpy as np
    import torch
    import jkl_arch as A
    from o3_common import load_items, o2_branches
    from p0_backend import Backend
    from q1_run import first_divergence
    units = {u["uid"]: u for u in load_jsonl(f"{MAN}/q0_units.jsonl")}
    sets = set(a.set.split(","))
    items = [it for it in load_items(O1_LEDGER, worlds=True)
             if it["split"] in sets and units.get(it["qid"] if it.get("world") in (None, "A") else f"{it['qid']}#{it['world']}", {}).get("heavy")]
    items = [it for it in items if in_shard(it["qid"], a.shard)]
    items.sort(key=lambda it: (it["split"] != "dev", it["qid"], it.get("world") or ""))
    if a.limit:
        items = items[:a.limit]
    out = f"{OUT}/q2/state_{m}" + (f".s{a.shard.split('/')[0]}" if a.shard else "") + ".jsonl"
    vdir = f"{OUT}/q2/vec/{m}"
    os.makedirs(vdir, exist_ok=True)
    done = done_keys(out)
    ds_tag = "/".join(map(str, ds))
    todo = [it for it in items if key("q2", m, ds_tag, it["qid"], it.get("world")) not in done]
    print(f"[q2 {m}] depths {ds} todo={len(todo)} of {len(items)}", flush=True)
    be = Backend(m)
    enc = be.enc
    t0 = time.time()
    fail = 0
    for n, it in enumerate(todo):
        k = key("q2", m, ds_tag, it["qid"], it.get("world"))
        try:
            pid = prompt_ids(be, m, it["prompt_text"])
            (rec0, seqs) = o2_branches(enc, pid, [], it, with_mc=False)[0]
            (vseq, start), (fseq, _) = seqs
            cv, cf = vseq[start:], fseq[start:]
            d = first_divergence(cv, cf)
            upto = start + (d if d is not None else 0) + 1
            ids = vseq[:upto]
            rec = dict(key=k, cfg=CFG, task="q2", model=m, depths=ds, qid=it["qid"], world=it.get("world"), base=it["base"],
                       stratum=it["stratum"], split=it["split"], synthetic=it["synthetic"], prefix_hash=ids_hash(vseq[:start]),
                       n_prefix=start, div_pos=d, runtime=f"{m}_hf_fp32_p0backend_oneshot", per_depth={})
            vec = {}
            dvec = A.gap_direction(be.R.model, m, cv[d], cf[d]) if d is not None else None
            for P in ds:
                with torch.no_grad():
                    H, _, loops = be.R.forward(ids, P, chunk=len(ids) + 1, loop=True)
                    Hf = H.float()
                    zq = Hf[start - 1]
                    L = be.R.logp(Hf[[start - 1, start - 1 + (d or 0)]])
                    Lq = L[0]
                    pq = Lq.exp()
                    pd = dict(H_exact=float(-(pq * Lq).sum()), top1=int(Lq.argmax()))
                    vec[f"zq_{P}"] = zq.cpu().numpy().astype(np.float32)
                    vec[f"taps_{P}"] = torch.stack([lp_[start - 1].float() for lp_ in loops]).cpu().numpy().astype(np.float32)
                    # query-position native lp of the first candidate tokens (cross-runtime check vs Q1)
                    pd["lp_v0"], pd["lp_f0"] = float(Lq[cv[0]]), float(Lq[cf[0]])
                    if d is not None:
                        zd = Hf[start - 1 + d]
                        vec[f"zd_{P}"] = zd.cpu().numpy().astype(np.float32)
                        Ld = L[1]
                        raw = A.readout(be.R.model, m, zd[None], fp32=True)[0]
                        gap = float(raw[cv[d]] - raw[cf[d]])
                        proj = float((dvec.float() @ zd).item())
                        pd.update(lp_vd=float(Ld[cv[d]]), lp_fd=float(Ld[cf[d]]), logit_gap=gap, proj=proj,
                                  head_err=abs(gap - proj), lp_gap=float(Ld[cv[d]] - Ld[cf[d]]))
                    pd["zq_norm"] = float(zq.norm())
                rec["per_depth"][str(P)] = pd
            if dvec is not None:
                vec["dvec"] = dvec.float().cpu().numpy().astype(np.float32)
            np.savez_compressed(f"{vdir}/{k}.npz", **vec)
            rec["sec"] = round(time.time() - t0, 1)
            with open(out, "a") as fh:
                fh.write(json.dumps(rec) + "\n")
        except Exception as e:  # noqa: BLE001
            fail += 1
            print(f"[q2 {m}] FAILED {it['qid']} {e!r}", flush=True)
        if n % 50 == 0:
            print(f"[q2 {m}] {n}/{len(todo)} {time.time() - t0:.0f}s", flush=True)
    print(f"[q2 {m}] done wall_hours={(time.time() - t0) / 3600:.3f} failed={fail}", flush=True)
    raise SystemExit(3 if fail else 0)


if __name__ == "__main__":
    main()
