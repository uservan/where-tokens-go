"""Phase Q lane QB, Q3 GPU runner: triangular grid M(r,k) on frozen pre-mention cuts (q3_core for definitions).

Runtime and mapping: Phase P lane PA's trusted backend (src/p0_backend.py, results/phase_p/p0/BACKEND_API.md):
Backend.prefill / margin / rolled with rollback_ops (pass p <- native pass min(p, k), donor = the immutable native
prefix cache, identity through the same path for k >= r), prev_pass_ops (adjacent donors), K-only / V-only ops.
Dory / Ouro fp32 HF, B = 1. Cell eligibility: k < r cells need p0_backend.intervention_ok(m, r); native cells need
readout_ok(m, r) or the Phase N1 HF fp32 validation (Dory 1/2/4, Ouro 1-4). Every cell records its flag; statistics
use only validated cells for blind primaries. TML: no validated intervention path -> unavailable.

Units: O1 frozen ledger synthetic items, both worlds (o3_common.load_items(worlds=True)); sequence = O2 `pre` cut
exactly (o3_common.o2_branches: prompt ids + header + derivation + sep + cue | " " + value/foil + terminator).
History = pre[:-1] prefilled natively at depth r (BACKEND_API: "for a pre-mention probe, put the cue's last token at the
end of ids"); the query token pre[-1] and the candidate tokens are current (recomputed, never in the edited history).

Per unit and native depth r: native margin (no edit), then every k < r via p0_backend rollback_ops + Backend.rolled (copy, donor read-only).
--controls (final interval a -> b only): K-only / V-only caps at (b, a); identity map through the assignment path at b;
adjacent donors p -> p-1 at b; same-world independent re-prefill donor at b (unchanged-world control: should be 0 up
to recompute noise); current-position bypass of one recurrent update (middle core layer, pass b) with the native past.
Tasks:
  gate   excluded pilot units, Q3-specific only (P0 backend validation is lane PA's): these sequences cached vs
         one-shot, identity via rollback_ops(k=r) exact, repeat exact, donor fingerprint unchanged, bypass hook.
         -> outputs/phase_q/q3/gate_{m}.json
  run    --set dev|blind [--controls] [--limit N] [--shard i/n] -> outputs/phase_q/q3/{m}_{set}.jsonl (resume by key)
  spans  --set dev|blind: dependency vs matched control caps at (b, a) on lane PC's P3 spans (25% subset)
         -> outputs/phase_q/q3/spans_{m}_{set}.jsonl
  PYTHONPATH=src .venv/bin/python src/q3_run.py --model dory --task gate
"""
import argparse
import copy
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import q3_core as C  # noqa: E402

N1_HF_OK = {"dory": (1, 2, 4), "ouro": (1, 2, 3, 4), "tml": ()}   # Phase N1 HF fp32 B = 1 validated depths


def eligible(m, r, intervention):
    import p0_backend as B
    if intervention:
        return B.intervention_ok(m, r)
    return B.readout_ok(m, r) or r in N1_HF_OK.get(m, ())


class Q3:
    def __init__(self, m, be=None):
        import torch
        import jkl_arch as A
        import p0_backend as B
        self.torch, self.B, self.m = torch, B, m
        self.be = be if be is not None else B.Backend(m)
        self.tok = self.be.tok
        self.think = self.enc("<think>\n") if m == "ouro" else []
        s, e = A.ARCH[m]["core"]
        self.mid = s + (e - s - 1) // 2
        self._byp = dict(on=False, target=None, calls=0, n=0)
        self.be.R.loc["layers"][self.mid].register_forward_hook(self._bypass_hook, with_kwargs=True)
        self.be.R.model.register_forward_pre_hook(self._reset_calls)   # pass count restarts at every model forward

    def _reset_calls(self, mod, args):
        self._byp["calls"] = 0

    # ---------------------------------------------------------------- sequences
    def enc(self, t):
        return self.tok(t, add_special_tokens=False)["input_ids"]

    def prompt_ids(self, text):
        s = self.tok.apply_chat_template([{"role": "user", "content": text}], tokenize=False, add_generation_prompt=True)
        return self.tok(s, add_special_tokens=False)["input_ids"] + self.think

    def unit_seqs(self, it):
        from o3_common import HEADER, o2_branches
        hdr = self.enc(HEADER[self.m]) if HEADER[self.m] else []
        rec, seqs = o2_branches(self.enc, self.prompt_ids(it["prompt_text"]), hdr, it, with_mc=False)[0]
        (iv, sv), (i_f, sf) = seqs
        assert sv == sf and iv[:sv] == i_f[:sf]
        return iv[:sv], iv[sv:], i_f[sf:], rec

    # ---------------------------------------------------------------- model calls
    def _bypass_hook(self, mod, args, kwargs, out):
        b = self._byp
        if not b["on"]:
            return None
        b["calls"] += 1
        if b["calls"] != b["target"]:
            return None
        h = args[0] if args else kwargs["hidden_states"]
        b["n"] += 1
        return (h,) + tuple(out[1:]) if isinstance(out, tuple) else h

    def hist(self, pre, r):
        return self.be.prefill(pre, r)

    def margin(self, P, cache=None, cv=None, cf=None, bypass=None):
        """P0 Backend.margin on independent copies of `cache` (default the native prefix cache)."""
        if bypass:
            self._byp.update(on=True, target=bypass, calls=0)
        try:
            o = self.be.margin(P, cv, cf, cache=cache)
        finally:
            self._byp["on"] = False
        return dict(m=o["margin"], lp=[o["lp_a"], o["lp_b"]], fd=o["first_div"], fdm=o["first_div_margin"])

    def ops(self, P, r, k, kv="kv"):
        return self.B.rollback_ops(self.m, r, k, range(P.n), kv=kv)

    def oneshot_lp(self, r, pre, cand):
        torch = self.torch
        H = self.be.oneshot(pre + cand, r)
        lp = self.be.R.logp(H[len(pre) - 1:len(pre) + len(cand) - 1].float())
        return float(lp.gather(1, torch.as_tensor(cand, device=lp.device)[:, None])[:, 0].double().sum())

    # ---------------------------------------------------------------- one unit
    def unit(self, it, depths, controls=False, seqs=None):
        pre, cv, cf, rec = seqs or self.unit_seqs(it)
        m, B = self.m, self.B
        a, b = C.FINAL[m]
        cells, ctrl, immut = {}, {}, True
        for r in depths:
            P = self.hist(pre, r)
            fp0 = B.storage_fingerprint(P.cache, m, r)
            cells[f"{r},{r}"] = dict(self.margin(P, None, cv, cf), ok=eligible(m, r, False))
            iv = eligible(m, r, True)
            for k in range(1, r):
                c = self.be.rolled(P, self.ops(P, r, k))
                cells[f"{r},{k}"] = dict(self.margin(P, c, cv, cf), ok=iv)
                del c
            if controls and r == b:
                for kv in ("k", "v"):
                    c = self.be.rolled(P, self.ops(P, b, a, kv=kv))
                    ctrl[f"{kv}_only_{b},{a}"] = self.margin(P, c, cv, cf)
                    del c
                c = self.be.rolled(P, self.ops(P, b, b))                  # identity through the edit path
                ctrl["identity"] = self.margin(P, c, cv, cf)
                del c
                c = self.be.rolled(P, B.prev_pass_ops(m, b, range(P.n)))  # adjacent donors p <- p-1
                ctrl["adjacent"] = self.margin(P, c, cv, cf)
                del c
                P2 = self.hist(pre, b)                                    # unchanged world, independent prefill
                c = self.be.rolled(P, self.ops(P, b, b), donor=P2.cache)
                ctrl["same_world_reprefill"] = self.margin(P, c, cv, cf)
                del c, P2
                ctrl["bypass_mid_pass_b"] = self.margin(P, None, cv, cf, bypass=b)
                ctrl["bypass_mid_pass_1"] = self.margin(P, None, cv, cf, bypass=1)
                ctrl["_ok"] = iv
            immut &= B.storage_fingerprint(P.cache, m, r) == fp0
            del P
            if self.torch.cuda.is_available():
                self.torch.cuda.empty_cache()
        return dict(n_pre=len(pre), ntok=[len(cv), len(cf)], visible=rec.get("visible"), cells=cells, ctrl=ctrl,
                    donor_immutable=immut)


def units(which, limit=0, shard=None):
    from o3_common import h256, in_shard, load_items
    its = [it for it in load_items(worlds=True) if it["synthetic"] and it["split"] == which]
    its.sort(key=lambda it: h256("q3_order", it["qid"], it["world"]))
    if shard:
        its = [it for it in its if in_shard(it["qid"], shard)]
    return its[:limit] if limit else its


def pilot_units(n):
    from o3_common import h256, norm
    from jkl_common import load_jsonl
    rows = [r for r in load_jsonl("outputs/phase_o/manifest/o1_ledger.jsonl") if r.get("split") == "pilot"
            and r.get("kind") == "synthetic"]
    rows.sort(key=lambda r: h256("q3_gate", r["id"]))
    return [norm(r, "A") for r in rows[:n]]


def depths_for(m, a):
    if a.depths:
        return [int(x) for x in a.depths.split(",")]
    return list(C.NATIVE[m])


def run_gate(Q, a):
    """Q3-specific checks on excluded pilot units only (P0's backend validation is PA's and is not repeated here):
    these exact sequences cached vs one-shot, identity through rollback_ops(k = r) exact, repeat exact, donor
    fingerprint unchanged after every cell and control, bypass hook fires once per scoring forward then disarms."""
    torch, B, m = Q.torch, Q.B, Q.m
    ds = depths_for(m, a)
    its = pilot_units(a.n_gate)
    o = dict(oneshot_lp_err=[], identity_err=[], repeat_err=[], immutable=[], bypass_applied=[], bypass_off=[])
    t0 = time.time()
    for it in its:
        pre, cv, cf, rec = Q.unit_seqs(it)
        from n5_run import prompt_ids as p3_prompt_ids   # P3/O2 convention (Ouro: explicit "<think>\n" opener)
        o.setdefault("prompt_match", []).append(Q.prompt_ids(it["prompt_text"]) == p3_prompt_ids(m, Q.tok, it["prompt_text"]))
        for r in ds:
            P = Q.hist(pre, r)
            fp0 = B.storage_fingerprint(P.cache, m, r)
            nat = Q.margin(P, None, cv, cf)
            o["repeat_err"].append(abs(nat["m"] - Q.margin(P, None, cv, cf)["m"]))
            o["oneshot_lp_err"] += [abs(x - Q.oneshot_lp(r, pre, c)) for x, c in zip(nat["lp"], (cv, cf))]
            if r >= 2:
                c = Q.be.rolled(P, Q.ops(P, r, r))
                o["identity_err"].append(abs(Q.margin(P, c, cv, cf)["m"] - nat["m"]))
                del c
                Q._byp["n"] = 0
                Q.margin(P, None, cv, cf, bypass=r)
                o["bypass_applied"].append(Q._byp["n"])
                o["bypass_off"].append(Q.margin(P, None, cv, cf)["m"] == nat["m"])
            Q.unit(it, [r], controls=(r == C.FINAL[m][1]), seqs=(pre, cv, cf, rec))
            o["immutable"].append(B.storage_fingerprint(P.cache, m, r) == fp0)
            del P
            torch.cuda.empty_cache()
    q = lambda v, f: float(f(v)) if v else None  # noqa: E731
    s = dict(model=m, depths=ds, n_units=len(its), minutes=round((time.time() - t0) / 60, 2),
             oneshot_lp_err_median=q(o["oneshot_lp_err"], np.median), oneshot_lp_err_max=q(o["oneshot_lp_err"], np.max),
             identity_err_max=q(o["identity_err"], np.max), repeat_err_max=q(o["repeat_err"], np.max),
             donor_immutable=all(o["immutable"]), bypass_applied_all=all(x == 2 for x in o["bypass_applied"]),
             bypass_disarmed=all(o["bypass_off"]), prompt_ids_match_o2_p3=all(o.get("prompt_match", [False])),
             p0_intervention_ok={r: eligible(m, r, True) for r in ds}, readout_ok={r: eligible(m, r, False) for r in ds})
    s["gate_pass"] = bool(s["identity_err_max"] == 0 and s["repeat_err_max"] == 0 and s["donor_immutable"]
                          and s["oneshot_lp_err_median"] is not None and s["oneshot_lp_err_median"] <= .02
                          and s["bypass_applied_all"] and s["bypass_disarmed"] and s["prompt_ids_match_o2_p3"])
    os.makedirs(C.OUT, exist_ok=True)
    json.dump(s, open(f"{C.OUT}/gate_{m}.json", "w"), indent=1)
    print(json.dumps(s, indent=1), flush=True)
    return 0 if s["gate_pass"] else 3


def run(Q, a):
    m = Q.m
    ds = depths_for(m, a)
    if a.set == "blind":
        g = json.load(open(f"{C.OUT}/gate_{m}.json")) if os.path.exists(f"{C.OUT}/gate_{m}.json") else {}
        b = C.FINAL[m][1]
        if not g.get("gate_pass") or not eligible(m, b, True):
            print(f"[q3 {m}] blind refused: q3 gate {g.get('gate_pass')} p0 intervention d{b} "
                  f"{eligible(m, b, True)}", flush=True)
            return 4
    path = f"{C.OUT}/{m}_{a.set}" + (f"_s{a.shard.replace('/', 'of')}" if a.shard else "") + ".jsonl"
    done = C.done_keys(path)
    its = units(a.set, a.limit, a.shard)
    t0, n = time.time(), 0
    for it in its:
        ctl = bool(a.controls and (a.controls == "all" or C.sub25(it)))
        k = C.key("q3", m, it["qid"], it["world"], "pre", ds, ctl)
        if k in done:
            continue
        t1 = time.time()
        rec = Q.unit(it, ds, controls=ctl)
        C.append(path, dict(key=k, model=m, qid=it["qid"], base=it["base"], world=it["world"], family=it["family"],
                            length=it["length"], stratum=it["stratum"], split=it["split"], depths=ds, controls=ctl,
                            sec=round(time.time() - t1, 2), **rec))
        n += 1
        if n % 25 == 0:
            print(f"[q3 {m}] {n} units {(time.time() - t0) / 60:.1f} min", flush=True)
    print(f"[q3 {m}] done {n} new units in {(time.time() - t0) / 60:.1f} min ({len(its)} in set)", flush=True)
    return 0


def p3_records(m, which):
    """lane PC's P3 unit records (parents / matched control token positions) keyed by (qid, world)."""
    import glob as _g
    out = {}
    for p in sorted(_g.glob(f"outputs/phase_p/p3/run_{m}*.jsonl")):
        for r in C.load_jsonl(p):
            if r.get("eligible") and r.get("split") == which and r.get("kind") == "synthetic":
                out[(r["qid"], r.get("world") or "A")] = r
    return out


def run_spans(Q, a):
    """dependency vs matched control on the final interval: history capped at (b, a) only at P3's parent positions vs
    at each of P3's matched control sets (equal-size, same type, frozen calipers), K+V; parents also K-only / V-only.
    P3's own k = 1 arms at D are joined in the analysis, not recomputed."""
    m, B = Q.m, Q.B
    a_, b = C.FINAL[m]
    if a.set == "blind" and not eligible(m, b, True):
        print(f"[q3 spans {m}] blind refused: p0 intervention d{b} not validated", flush=True)
        return 4
    P3 = p3_records(m, a.set)
    path = f"{C.OUT}/spans_{m}_{a.set}.jsonl"
    done = C.done_keys(path)
    its = [it for it in units(a.set, 0, a.shard) if (it["qid"], it["world"]) in P3 and C.sub25(it)]
    t0, n = time.time(), 0
    for it in its:
        r3 = P3[(it["qid"], it["world"])]
        k = C.key("q3spans", m, it["qid"], it["world"], b, a_, r3.get("key"))
        if k in done:
            continue
        pre, cv, cf, rec = Q.unit_seqs(it)
        if r3.get("n_ids") != len(pre):
            C.append(path, dict(key=k, model=m, qid=it["qid"], world=it["world"], base=it["base"], ok=False,
                                reason="p3_ids_length_mismatch"))
            continue
        P = Q.hist(pre, b)
        fp0 = B.storage_fingerprint(P.cache, m, b)
        par = sorted({t for x in r3["parents"] for t in x["tok"]})
        o = dict(native=Q.margin(P, None, cv, cf)["m"])
        for kv in ("kv", "k", "v"):
            c = Q.be.rolled(P, B.rollback_ops(m, b, a_, par, kv=kv))
            o[f"dep_{kv}"] = Q.margin(P, c, cv, cf)["m"]
            del c
        ctl = []
        for cs in r3.get("controls") or []:
            T = sorted({t for x in cs for t in x["tok"]})
            c = Q.be.rolled(P, B.rollback_ops(m, b, a_, T))
            ctl.append(dict(m=Q.margin(P, c, cv, cf)["m"], ntok=len(T)))
            del c
        o["ctl_kv"] = ctl
        C.append(path, dict(key=k, model=m, qid=it["qid"], world=it["world"], base=it["base"], stratum=it["stratum"],
                            family=it["family"], length=it["length"], split=it["split"], b=b, a=a_, ok=True,
                            n_par_tok=len(par), p3_key=r3.get("key"), donor_immutable=
                            B.storage_fingerprint(P.cache, m, b) == fp0, valid=eligible(m, b, True), **o))
        del P
        n += 1
    print(f"[q3 spans {m}] done {n} new units ({len(its)} with P3 records) in {(time.time() - t0) / 60:.1f} min",
          flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=C.MODELS)
    ap.add_argument("--task", default="run", choices=("gate", "run", "spans"))
    ap.add_argument("--set", default="dev", choices=("dev", "blind"))
    ap.add_argument("--depths", default="")
    ap.add_argument("--controls", default="sub25", choices=("", "sub25", "all"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--shard", default=None)
    ap.add_argument("--n_gate", type=int, default=12)
    a = ap.parse_args()
    if a.model == "tml":
        print("[q3 tml] no validated TML intervention path (BACKEND_API: TML readout only); TML Q3 is unavailable",
              flush=True)
        return 0
    Q = Q3(a.model)
    return {"gate": run_gate, "run": run, "spans": run_spans}[a.task](Q, a)


if __name__ == "__main__":
    raise SystemExit(main())
