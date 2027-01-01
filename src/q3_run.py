"""Phase Q lane QB, Q3 GPU runner: triangular grid M(r,k) on frozen pre-mention cuts (q3_core for definitions).

Runtime: the Phase N validated fp32 HF paths (jkl_hf.Runner: Dory loops fp32 sdpa, Ouro official remote code fp32),
B = 1 only (Dory depth 4 and Ouro depth 4 are validated for B = 1). TML: no HF/hook path passed (Phase N); TML cells
are produced only if Phase P lane PA validates a TML intervention path (p0_gate) - otherwise unavailable.

Units: O1 frozen ledger synthetic items, both worlds (o3_common.load_items(worlds=True)); sequence = O2 `pre` cut
exactly (o3_common.o2_branches: prompt ids + header + derivation + sep + cue | " " + value/foil + terminator).
History = pre[:-1] prefilled natively at depth r (chunked); the query token pre[-1] and the candidate tokens are current.

Per unit and native depth r: native margin (no edit), then every k < r via q3_core.cap_history (copy, donor read-only).
--controls (final interval a -> b only): K-only / V-only caps at (b, a); identity map through the assignment path at b;
adjacent donors p -> p-1 at b; same-world independent re-prefill donor at b (unchanged-world control: should be 0 up
to recompute noise); current-position bypass of one recurrent update (middle core layer, pass b) with the native past.
Tasks:
  gate   excluded pilot units: cached native vs one-shot uncached forward, identity map == native (exact), repeat
         exactness, donor fingerprint unchanged after every cell, deep-run pass-k history == native depth-k history.
         -> outputs/phase_q/q3/gate_{m}.json
  run    --set dev|blind [--controls] [--limit N] [--shard i/n] -> outputs/phase_q/q3/{m}_{set}.jsonl (resume by key)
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

P0_CSV = "results/phase_p/validation_parts/pa.csv"


def p0_gate(m, depths):
    """True iff lane PA's validation part has rows for this model at every depth and all of them pass.
    Missing file / rows = not validated (intervention outcomes are not produced on blind units)."""
    import csv
    if not os.path.exists(P0_CSV):
        return False, "no P0 validation part yet"
    rows = [r for r in csv.DictReader(open(P0_CSV)) if r.get("model") == m]
    bad = []
    for d in depths:
        rd = [r for r in rows if str(r.get("depth")) == str(d)]
        if not rd:
            bad.append(f"d{d}:missing")
        elif not all(str(r.get("passes")).lower() in ("true", "1", "yes", "pass") for r in rd):
            bad.append(f"d{d}:fail")
    return (not bad), ";".join(bad) or "ok"


class Q3:
    def __init__(self, m, R=None):
        import torch
        self.torch = torch
        self.m = m
        if R is None:
            from jkl_hf import Runner
            R = Runner(m, dtype=torch.float32)
        self.R = R
        self.tok = R.tok
        self.think = self.enc("<think>\n") if m == "ouro" else []
        self.mid = None
        import jkl_arch as A
        s, e = A.ARCH[m]["core"]
        self.mid = s + (e - s - 1) // 2
        self._byp = dict(on=False, target=None, calls=0, n=0)
        R.loc["layers"][self.mid].register_forward_hook(self._bypass_hook, with_kwargs=True)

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
        H, cache, _ = self.R.forward(pre[:-1], r)
        return cache

    def score(self, cache, r, pre, cand, bypass=None):
        """teacher-forced log p of cand after pre, history = `cache` (deep-copied, never mutated).
        -> (sum lp, per-token lp list, top-1 id at the first candidate position)."""
        torch = self.torch
        c = copy.deepcopy(cache)
        x = [pre[-1]] + cand[:-1]
        if bypass:
            self._byp.update(on=True, target=bypass, calls=0)
        try:
            H, _, _ = self.R.forward(x, r, cache=c)
        finally:
            self._byp["on"] = False
        lp = self.R.logp(H.float())
        tl = lp.gather(1, torch.as_tensor(cand, device=lp.device)[:, None])[:, 0].double().cpu().tolist()
        top = int(lp[0].argmax())
        del c
        return float(sum(tl)), [round(v, 6) for v in tl], top

    def oneshot(self, r, pre, cand):
        torch = self.torch
        H, _, _ = self.R.forward(pre + cand, r, chunk=len(pre) + len(cand) + 1)
        lp = self.R.logp(H[len(pre) - 1:len(pre) + len(cand) - 1].float())
        return float(lp.gather(1, torch.as_tensor(cand, device=lp.device)[:, None])[:, 0].double().sum())

    def margin(self, cache, r, pre, cv, cf, **kw):
        a, b = self.score(cache, r, pre, cv, **kw), self.score(cache, r, pre, cf, **kw)
        return dict(m=a[0] - b[0], lp=[a[0], b[0]], tok=[a[1], b[1]], top1=a[2])

    # ---------------------------------------------------------------- one unit
    def unit(self, it, depths, controls=False):
        pre, cv, cf, rec = self.unit_seqs(it)
        a, b = C.FINAL[self.m]
        cells, ctrl, fps = {}, {}, {}
        for r in depths:
            cache = self.hist(pre, r)
            fp0 = C.cache_fingerprint(cache)
            cells[f"{r},{r}"] = self.margin(cache, r, pre, cv, cf)
            for k in range(1, r):
                capd, info = C.cap_history(cache, self.m, r, k)
                cells[f"{r},{k}"] = dict(self.margin(capd, r, pre, cv, cf), n_slots=info["n_slots"])
                del capd
            if controls and r == b:
                for parts in ("k", "v"):
                    capd, _ = C.cap_history(cache, self.m, b, a, parts=parts)
                    ctrl[f"{parts}_only_{b},{a}"] = self.margin(capd, b, pre, cv, cf)
                    del capd
                capd, _ = C.cap_history(cache, self.m, b, donor=C.identity_donor())
                ctrl["identity"] = self.margin(capd, b, pre, cv, cf)
                del capd
                capd, _ = C.cap_history(cache, self.m, b, donor=lambda p: max(1, p - 1))
                ctrl["adjacent"] = self.margin(capd, b, pre, cv, cf)
                del capd
                c2 = self.hist(pre, b)
                capd, _ = C.cap_history(cache, self.m, b, donor=lambda p: p, src=c2)
                ctrl["same_world_reprefill"] = self.margin(capd, b, pre, cv, cf)
                del capd, c2
                ctrl["bypass_mid_pass_b"] = self.margin(cache, b, pre, cv, cf, bypass=b)
                ctrl["bypass_mid_pass_1"] = self.margin(cache, b, pre, cv, cf, bypass=1)
            fps[r] = (fp0, C.cache_fingerprint(cache))
            del cache
            self.torch.cuda.empty_cache() if self.torch.cuda.is_available() else None
        immut = all(x == y for x, y in fps.values())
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
    import jkl_arch as A
    torch = Q.torch
    m = Q.m
    ds = depths_for(m, a)
    its = pilot_units(a.n_gate)
    o = dict(model=m, depths=ds, n_units=len(its), oneshot_err=[], identity_err=[], repeat_err=[],
             immutable=[], causal_kv_maxdiff={}, bypass_applied=[])
    t0 = time.time()
    for it in its:
        pre, cv, cf, _ = Q.unit_seqs(it)
        hs = {}
        for r in ds:
            cache = Q.hist(pre, r)
            hs[r] = cache
            fp0 = C.cache_fingerprint(cache)
            nat = Q.margin(cache, r, pre, cv, cf)
            rep = Q.margin(cache, r, pre, cv, cf)
            o["repeat_err"].append(abs(nat["m"] - rep["m"]))
            ref = Q.oneshot(r, pre, cv) - Q.oneshot(r, pre, cf)
            o["oneshot_err"].append(abs(ref - nat["m"]))
            o.setdefault("oneshot_lp_err", []).extend(abs(x - y) for x, y in zip(
                nat["lp"], [Q.oneshot(r, pre, cv), Q.oneshot(r, pre, cf)]))
            if r >= 2:
                capd, _ = C.cap_history(cache, m, r, donor=C.identity_donor())
                o["identity_err"].append(abs(Q.margin(capd, r, pre, cv, cf)["m"] - nat["m"]))
                del capd
                for k in range(1, r):
                    capd, _ = C.cap_history(cache, m, r, k)
                    Q.margin(capd, r, pre, cv, cf)
                    del capd
                Q._byp["n"] = 0
                Q.margin(cache, r, pre, cv, cf, bypass=r)
                o["bypass_applied"].append(Q._byp["n"])
            o["immutable"].append(C.cache_fingerprint(cache) == fp0)
        for r in ds:     # deep-run pass-k history vs native depth-k history (the donor is a native pass)
            for k in ds:
                if k >= r:
                    continue
                mx = 0.0
                for l in C.core_layers(m):
                    Kr, Vr = C._kv(hs[r], A.cache_index(m, l, k))
                    Kk, Vk = C._kv(hs[k], A.cache_index(m, l, k))
                    mx = max(mx, float((Kr - Kk).abs().max()), float((Vr - Vk).abs().max()))
                o["causal_kv_maxdiff"][f"{r}>{k}"] = max(o["causal_kv_maxdiff"].get(f"{r}>{k}", 0.0), mx)
        del hs
        torch.cuda.empty_cache()
    q = lambda v, f: float(f(v)) if v else None  # noqa: E731
    s = dict(model=m, depths=ds, n_units=len(its), minutes=round((time.time() - t0) / 60, 2),
             oneshot_margin_err_median=q(o["oneshot_err"], np.median), oneshot_margin_err_max=q(o["oneshot_err"], np.max),
             oneshot_lp_err_median=q(o.get("oneshot_lp_err", []), np.median),
             oneshot_lp_err_max=q(o.get("oneshot_lp_err", []), np.max),
             identity_err_max=q(o["identity_err"], np.max), repeat_err_max=q(o["repeat_err"], np.max),
             donor_immutable=all(o["immutable"]), causal_kv_maxdiff=o["causal_kv_maxdiff"],
             bypass_applied_all=all(x == 1 for x in o["bypass_applied"]))
    s["gate_pass"] = bool(s["identity_err_max"] == 0 and s["repeat_err_max"] == 0 and s["donor_immutable"]
                          and s["oneshot_lp_err_median"] is not None and s["oneshot_lp_err_median"] <= .02
                          and s["bypass_applied_all"])
    os.makedirs(C.OUT, exist_ok=True)
    json.dump(s, open(f"{C.OUT}/gate_{m}.json", "w"), indent=1)
    print(json.dumps(s, indent=1), flush=True)
    return 0 if s["gate_pass"] else 3


def run(Q, a):
    m = Q.m
    if a.set == "blind":
        g = json.load(open(f"{C.OUT}/gate_{m}.json")) if os.path.exists(f"{C.OUT}/gate_{m}.json") else {}
        ok, why = p0_gate(m, depths_for(m, a))
        if not g.get("gate_pass") or not (ok or a.allow_n_gate):
            print(f"[q3 {m}] blind refused: q3 gate {g.get('gate_pass')} p0 {why}", flush=True)
            return 4
    ds = depths_for(m, a)
    path = f"{C.OUT}/{m}_{a.set}" + (f"_s{a.shard.replace('/', 'of')}" if a.shard else "") + ".jsonl"
    done = C.done_keys(path)
    its = units(a.set, a.limit, a.shard)
    t0, n = time.time(), 0
    for it in its:
        ctl = bool(a.controls and (a.controls == "all" or it.get("sub25", C.sub25(it))))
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=C.MODELS)
    ap.add_argument("--task", default="run", choices=("gate", "run"))
    ap.add_argument("--set", default="dev", choices=("dev", "blind"))
    ap.add_argument("--depths", default="")
    ap.add_argument("--controls", default="sub25", choices=("", "sub25", "all"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--shard", default=None)
    ap.add_argument("--n_gate", type=int, default=12)
    ap.add_argument("--allow_n_gate", action="store_true",
                    help="blind allowed on the Phase N validated fp32 path + Q3 gate while PA's part is absent")
    a = ap.parse_args()
    if a.model == "tml":
        ok, why = p0_gate("tml", C.NATIVE["tml"])
        if not ok:
            print(f"[q3 tml] no validated TML intervention path ({why}); TML Q3 is unavailable", flush=True)
            return 0
    Q = Q3(a.model)
    return run_gate(Q, a) if a.task == "gate" else run(Q, a)


if __name__ == "__main__":
    raise SystemExit(main())
