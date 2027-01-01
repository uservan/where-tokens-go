"""Phase Q1 (lane QA): probability accumulation across native depths, native scoring only (no hooks).

One record per (unit = item x world, model, depth) on the validated native runtime (o3_backend: TML SGLang / Dory vLLM
bf16 servers, Ouro official HF fp32 uncached). Sequences are Phase O lane C's O2 branches (o3_common.o2_branches,
read-only reuse), so prompts, prefixes, candidate strings and the fixed terminator are identical to O2:

  pre      ctx0 + enc(sep + cue) | enc(" " + value + term), enc(" " + foil + term) [+ length-matched foil]
           + at the query position: top-256 next-token distribution (+ tail mass; exact entropy on Ouro)
           + at the first diverging candidate token (shared candidate prefix): ranks of the value and foil tokens
             (1 + #strictly larger, ties counted; censored beyond top-1024 on servers, exact on Ouro)
  mention  recall (copying: cue restated after the mention) and next (prediction of the next unseen update)
  down     recall after one downstream step
Dev units also repeat the pre pair once (within-repeat noise for Q2's noise band).

Tasks:
  val    100 excluded sites (o2_run.val_site, same selection as O2; never blind) -> outputs/phase_q/q1/val_{m}_d{P}.jsonl
  gate   summarise val against the frozen gates (q_common.GATE)          -> outputs/phase_q/q1/gate_{m}_d{P}.json
  score  --set pilot|dev|blind [--require-gate]                          -> outputs/phase_q/q1/q1_{m}_d{P}.jsonl
  bash script/run_i.sh GPU PORT tml 2 phaseq_q1_tml2 'q1_run.py --task val' 'q1_run.py --task gate' ...
  bash script/run_hf_ouro.sh GPU phaseq_q1_ouro3 'q1_run.py --model ouro --depth 3 --task score --set dev'
"""
import argparse
import json
import math
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from q_common import (CFG, GATE, O1_LEDGER, TOPK_RANK, TOPK_STORE, gate_ok, gate_path, ids_hash, in_shard,  # noqa: E402
                      key, load_jsonl, out_path, done_keys, load_rows)

NUM = re.compile(r"-?\d+(\.\d+)?")


# ------------------------------------------------------------------ pure helpers (unit-tested in tests/test_q1.py)
def first_divergence(a, b):
    """index of the first differing token of two candidate id lists (shared candidate prefix); None if identical or
    one is a prefix of the other (no single diverging position)."""
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    return None


def rank_of(top, tok, lp_tok=None):
    """rank of `tok` in a top list [(id, lp)] (sorted or not): 1 + #entries with strictly larger lp; ties = #other
    entries with an equal lp. -> (rank, ties) or (None, None) if tok is absent and lp_tok unknown (censored)."""
    d = dict(top)
    v = d.get(tok, lp_tok)
    if v is None:
        return None, None
    return 1 + sum(1 for t, x in top if x > v and t != tok), sum(1 for t, x in top if x == v and t != tok)


def topk_entropy(top):
    """entropy (nats) of a top-k list with the tail mass as one bucket (a lower bound of the true entropy) and tail."""
    ps = [math.exp(x) for _, x in top]
    tail = max(0.0, 1.0 - sum(ps))
    h = -sum(p * math.log(p) for p in ps if p > 0)
    if tail > 1e-12:
        h -= tail * math.log(tail)
    return h, tail


def lm_foil(enc, value, foil, term, alternative=None, options=None):
    """length-matched foil: a plausible same-type candidate with exactly as many candidate tokens as the value.
    -> (string or None, source). None when the foil is already matched or nothing matches."""
    n = len(enc(" " + value + term))
    if len(enc(" " + foil + term)) == n:
        return None, "foil_matched"
    tried = []
    if alternative:
        tried.append((str(alternative), "alternative"))
    for o in options or []:
        tried.append((str(o), "option"))
    for base, src in ((foil, "near_foil"), (value, "near_value")):
        if NUM.fullmatch(base or ""):
            dec = len(base.split(".")[1]) if "." in base else 0
            x0 = float(base)
            for k in range(1, 200):
                for s in (1, -1):
                    x = x0 + s * k * (10 ** -dec)
                    if x < 0 <= x0:
                        continue
                    tried.append((f"{x:.{dec}f}", src))
    for c, src in tried:
        if c in (value, foil) or not c.strip():
            continue
        if len(enc(" " + c + term)) == n:
            return c, src
    return None, "none_matched"


# ------------------------------------------------------------------ engine adapters
def score_seq(E, ids, start):
    return [float(x) for x in E.seq_lp(ids, start)]


def query_and_div(E, vids, start, d):
    """top lists at the query position (start) and at the first diverging position start+d of the value sequence.
    Ouro: exact full-vocab distribution (exact entropy, exact ranks); servers: top-TOPK_RANK."""
    if E.m == "ouro":
        torch = E.torch
        lg = torch.log_softmax(E._logits(vids[:start + (d or 0) + 1])[start - 1:start + (d or 0)], -1)
        out = []
        for row in lg:
            v, i = row.topk(TOPK_RANK)
            p = row.exp()
            H = float(-(p * row).sum())
            out.append(dict(top=[(int(a), float(b)) for a, b in zip(i.tolist(), v.tolist())], H_exact=H, full=row))
        return out
    _, tops = E.seq_lp_top(vids[:start + (d or 0) + 1], start, TOPK_RANK)
    return [dict(top=t, H_exact=None, full=None) for t in tops]


def div_record(pos, vt, ft, vlp, flp):
    """ranks of the value / foil tokens at the first diverging position."""
    top = pos["top"]
    if pos["full"] is not None:
        row = pos["full"]
        rv = (1 + int((row > row[vt]).sum()), int((row == row[vt]).sum()) - 1)
        rf = (1 + int((row > row[ft]).sum()), int((row == row[ft]).sum()) - 1)
    else:
        rv, rf = rank_of(top, vt, None), rank_of(top, ft, None)
    return dict(v_tok=int(vt), f_tok=int(ft), v_lp=vlp, f_lp=flp, v_rank=rv[0], v_ties=rv[1], f_rank=rf[0], f_ties=rf[1],
                censored_at=None if pos["full"] is not None else TOPK_RANK)


def score_unit(E, it, row, repeat=False):
    from o3_common import o2_branches
    pid = E.prompt_ids(it["prompt_text"])
    br = o2_branches(E.enc, pid, E.hdr, it, with_mc=False)
    term = it["term"] or ""
    out = dict(n_prompt=len(pid))
    # ---- pre cut (direct probe)
    rec0, seqs = br[0]
    (vseq, start), (fseq, _) = seqs
    vlp, flp = score_seq(E, vseq, start), score_seq(E, fseq, start)
    cv, cf = vseq[start:], fseq[start:]
    pre = dict(prefix_hash=ids_hash(vseq[:start]), n_prefix=start, visible=rec0.get("visible"),
               value=dict(ntok=len(cv), lp=vlp, ids_hash=ids_hash(cv)), foil=dict(ntok=len(cf), lp=flp, ids_hash=ids_hash(cf)))
    d = first_divergence(cv, cf)
    pre["div_pos"] = d
    pos = query_and_div(E, vseq, start, d)
    q = pos[0]
    qtop = q["top"][:TOPK_STORE]
    H, tail = topk_entropy(qtop)
    pre["query"] = dict(top=[[t, round(x, 6)] for t, x in qtop], tail=tail, H_topk=H, H_exact=q["H_exact"])
    if d is not None:
        pre["div"] = div_record(pos[d], cv[d], cf[d], vlp[d], flp[d])
        # shared-prefix consistency: the value's forced log-probs at positions < d are the foil's (same context)
        pre["shared_prefix_maxdiff"] = max([abs(a - b) for a, b in zip(vlp[:d], flp[:d])] or [0.0])
    # length-matched foil (only when the foil's token length differs)
    lm, src = lm_foil(E.enc, it["value"], it["foil"], term, (row.get("locked") or {}).get("alternative"),
                      [o for o in (row.get("options") or [])] if not it["synthetic"] else None)
    pre["lm_source"] = src
    if lm is not None:
        lseq = vseq[:start] + E.enc(" " + lm + term)
        llp = score_seq(E, lseq, start)
        cl = lseq[start:]
        pre["lmfoil"] = dict(text=lm, ntok=len(cl), lp=llp, ids_hash=ids_hash(cl))
        dl = first_divergence(cv, cl)
        if dl is not None:
            pl = query_and_div(E, vseq, start, dl)[dl]
            pre["lm_div"] = div_record(pl, cv[dl], cl[dl], vlp[dl], llp[dl])
    if repeat:
        pre["repeat"] = dict(value=score_seq(E, vseq, start), foil=score_seq(E, fseq, start))
    out["pre"] = pre
    # ---- synthetic next-unseen probe where lane C's adapter has no arithmetic next foil: the foil is the paired
    # counterfactual world's next state (what a reader holding the foil world would write next), same next cue
    if it["synthetic"] and it.get("next_cue") and not it.get("next_foil"):
        other = row.get("anchor") if it.get("world") == "B" else row.get("cf_anchor")
        nf = None if not other else other.get("next_value")
        nv = it.get("next_value")
        if nf is not None and nv is not None and str(nf) != str(nv):
            n = vseq + E.enc(" " + it["next_cue"])          # vseq = pre cut + value + terminator (the mention)
            nt = it.get("next_term") or ""
            a_, b_ = n + E.enc(" " + str(nv) + nt), n + E.enc(" " + str(nf) + nt)
            from o3_common import visible
            shown = (it["prefix"] or "") + it["sep"] + it["cue"] + " " + it["value"] + term
            out["mention_nextcf"] = dict(value=dict(ntok=len(a_) - len(n), lp=score_seq(E, a_, len(n))),
                                         foil=dict(ntok=len(b_) - len(n), lp=score_seq(E, b_, len(n))),
                                         visible=[visible(str(nv), shown), visible(str(nf), shown)],
                                         next_is_final=it.get("next_is_final"), prefix_hash=ids_hash(n))
    # ---- after mention / downstream
    for rec, sq in br[1:]:
        (a, s0), (b, _) = sq
        k = f"{rec['cut']}_{rec['probe']}"
        out[k] = dict(value=dict(ntok=len(a) - s0, lp=score_seq(E, a, s0)), foil=dict(ntok=len(b) - s0, lp=score_seq(E, b, s0)),
                      visible=rec.get("visible"), next_is_final=rec.get("next_is_final"), prefix_hash=ids_hash(a[:s0]))
    return out


def select(a, items):
    Q = [it for it in items if it["split"] == a.set and it.get("foil") and it.get("cue") and it.get("value")
         and it["value"] != it["foil"]]
    if a.kind:
        Q = [it for it in Q if it["synthetic"] == (a.kind == "synthetic")]
    Q = [it for it in Q if in_shard(it["qid"], a.shard)]
    from q_common import h256
    Q.sort(key=lambda it: h256("q1_order", it["qid"], it.get("world")))
    return Q[:a.limit] if a.limit else Q


def gate_summary(m, P):
    import numpy as np
    V = load_rows("q1", "val", m, P)
    if not V:
        return None
    rep = [r["repeat_lp_max"] for r in V]
    cv = [x for r in V for x in r["cache_vs_uncached"] if x is not None]
    ng = sum(r.get("greedy_n", 0) for r in V)
    ag = sum(r.get("greedy_top1_agree", 0) for r in V)
    # gate revision adopted from Phase O lane C (made before any blind outcome; deviations_parts/qa.md): greedy
    # agreement is gated on positions with native top-2 margin >= .1 (bf16 MoE prefill/decode noise floor at near
    # ties, N1); the overall agreement is reported
    pos = [(a_, mm) for r in V for a_, mm in zip(r.get("greedy_agree_pos") or [], r.get("greedy_margins") or [])]
    hi = [a_ for a_, mm in pos if mm is None or mm >= .1]
    s = dict(model=m, depth=P, sites=len(V), runtime=V[0].get("runtime"),
             prompt_ids_equal=float(np.mean([r["prompt_ids_equal"] for r in V])),
             roundtrip_ok=float(np.mean([r["roundtrip_ok"] for r in V])),
             boundary_ok_share=float(np.mean([b for r in V for b in r["boundary_ok"]] or [np.nan])),
             repeat_lp_median=float(np.median(rep)), repeat_lp_max=float(max(rep)),
             cache_vs_uncached_median=float(np.median(cv)) if cv else None,
             cache_vs_uncached_p95=float(np.percentile(cv, 95)) if cv else None,
             greedy_top1_agreement=ag / ng if ng else None, greedy_positions=ng,
             greedy_top1_agreement_margin_ge_0p1=float(np.mean(hi)) if hi else None,
             greedy_share_margin_ge_0p1=len(hi) / len(pos) if pos else None)
    checks = dict(roundtrip_ok=s["roundtrip_ok"] >= GATE["roundtrip_ok"],
                  repeat_lp_median=s["repeat_lp_median"] <= GATE["repeat_lp_median"],
                  cache_vs_uncached_median=s["cache_vs_uncached_median"] is not None and s["cache_vs_uncached_median"] <= GATE["cache_vs_uncached_median"],
                  greedy_top1_agreement_margin_ge_0p1=s["greedy_top1_agreement_margin_ge_0p1"] is not None
                  and s["greedy_top1_agreement_margin_ge_0p1"] >= GATE["greedy_top1_agreement"])
    s["checks"] = checks
    s["pass"] = bool(len(V) >= 100 and all(checks.values()))
    s["note"] = ("prompt_ids_equal is reported, not gated (the runner's template string path is the O2 path; "
                 "lane C records the same comparison)")
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--backend", default="hf")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--depth", type=int, required=True)
    ap.add_argument("--task", default="score", choices=("score", "val", "gate"))
    ap.add_argument("--set", default="dev")
    ap.add_argument("--kind", default=None, choices=(None, "synthetic", "natural"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--conc", type=int, default=32)
    ap.add_argument("--dtype", default="fp32")
    ap.add_argument("--shard", default=None)
    ap.add_argument("--require-gate", action="store_true")
    a = ap.parse_args()
    m, P = a.model, a.depth
    if a.task == "gate":
        s = gate_summary(m, P)
        if s is None:
            print(f"[q1 gate {m} d{P}] no val rows")
            raise SystemExit(3)
        json.dump(s, open(gate_path(m, P), "w"), indent=1)
        print(f"[q1 gate {m} d{P}] pass={s['pass']} {s['checks']}")
        return
    if a.require_gate and not gate_ok(m, P):
        # validity block, not a failure: nothing is scored on an unvalidated runtime; status shows it as blocked
        print(f"[q1 {a.task} {a.set} {m} d{P}] VALIDATION-BLOCKED: gate {gate_path(m, P)} missing or failed", flush=True)
        return
    from o3_backend import engine
    from o3_common import load_items
    items = load_items(O1_LEDGER, worlds=True)
    rows = {r["id"]: r for r in load_jsonl(O1_LEDGER)}
    E = engine(a)
    tag = f"q1 {a.task} {a.set} {m} d{P}" + (f" shard {a.shard}" if a.shard else "")
    if a.task == "val":
        from o2_run import val_site
        from q_common import h256
        out = out_path("q1", "val", m, P, a.shard)
        ok = [it for it in items if it.get("foil") and it.get("cue")]
        hs = lambda it: h256("o2_val", it["qid"], it.get("world"))  # noqa: E731  (same site order as O2 val)
        g1 = sorted([it for it in ok if it["split"] == "pilot" and not it["synthetic"]], key=hs)
        g2 = sorted([it for it in ok if it["split"] == "dev" and not it["synthetic"]], key=hs)[:max(0, 50 - len(g1))]
        g3 = sorted([it for it in ok if it["split"] == "pilot" and it["synthetic"]], key=hs)
        exc = (g1 + g2 + g3)[:a.limit or 100]
        jobs = [dict(k=key("val", m, P, it["qid"], it.get("world")), it=it) for it in exc]
        fn = lambda j: dict(key=j["k"], cfg=CFG, task="val", model=m, depth=P, runtime=E.runtime, qid=j["it"]["qid"],  # noqa: E731
                            world=j["it"].get("world"), dataset=j["it"]["dataset"], **val_site(E, j["it"]))
    else:
        out = out_path("q1", "q1", m, P, a.shard)
        Q = select(a, items)
        jobs = [dict(k=key("q1", m, P, it["qid"], it.get("world")), it=it) for it in Q]

        def fn(j):
            it, t0 = j["it"], time.time()
            r = score_unit(E, it, rows[it["qid"]], repeat=it["split"] == "dev")
            return dict(key=j["k"], cfg=CFG, task="q1", set=a.set, model=m, depth=P, runtime=E.runtime, qid=it["qid"],
                        world=it.get("world"), base=it["base"], dataset=it["dataset"], domain=it["domain"],
                        stratum=it["stratum"], split=it["split"], synthetic=it["synthetic"], family=it.get("family"),
                        length=it.get("length"), value=it["value"], foil=it["foil"], term=it["term"],
                        sec=round(time.time() - t0, 2), **r)
    done = done_keys(out)
    jobs = [j for j in jobs if j["k"] not in done]
    print(f"[{tag}] todo={len(jobs)} runtime={E.runtime}", flush=True)
    t0 = time.time()
    if m == "ouro":
        fail = 0
        for i, j in enumerate(jobs):
            try:
                rec = fn(j)
                with open(out, "a") as fh:
                    fh.write(json.dumps(rec) + "\n")
            except Exception as e:  # noqa: BLE001
                fail += 1
                print(f"[{tag}] FAILED {j['it']['qid']} {e!r}", flush=True)
            if i % 100 == 0:
                print(f"[{tag}] {i}/{len(jobs)} {time.time() - t0:.0f}s", flush=True)
    else:
        from g_gen_util import run_pool
        fail = run_pool(jobs, fn, out, a.conc, tag, every=200)
    print(f"[{tag}] done wall_hours={(time.time() - t0) / 3600:.3f} jobs={len(jobs)} failed={fail}", flush=True)
    raise SystemExit(3 if fail else 0)


if __name__ == "__main__":
    main()
