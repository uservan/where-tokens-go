"""Phase P lane PC, P3 GPU runner: which prior tokens matter? (docs/phase-p-kv-information-flow.md, P3)

Per O1 item (synthetic: both worlds of a base, processed together; natural arithmetic: world A), native depth D:
prefill ids[:-1] (ids = prompt + header + derivation + sep + cue, O2 pieces), query = the last cue token, candidates
" " + value + terminator vs " " + foil + terminator teacher-forced on independent cache copies.
Arms (K / V / KV = which stored tensors are rolled back; rollback = passes 2..D of every core layer <- pass 1 of the
same layer and position):
  native_D, native_S (prefill at S), identity (parent slots rewritten with themselves)
  rel_{K,V,KV}            all direct-parent tokens
  ctl{j}_{K,V,KV}         matched control set j (j < 5): the j-th matched candidate of every parent component
  relc_{comp}_KV / ctlc{j}_{comp}_KV   one component at a time (state / operator / operand)
  neg_instr_KV            irrelevant-input negative (the fixed instruction sentence)
  cf_state / cf_op / cf_ctl0   counterfactual donor (synthetic, aligned worlds only): every pass of the stored K/V at
                          the state parent / operator parent / control set 0 slots <- the other world's native cache at
                          the same positions. cf_op copies an identical rule text computed in the other context (label
                          unchanged negative); cf_state carries the other world's state (label changing).
Primary (P3-<model>): per unit mean_j margin(ctl{j}_KV) - margin(rel_KV), margin = log p(value) - log p(foil) (full
strings); units without a matched control set are excluded from this contrast only.

Tasks
  val    pilot items (excluded from every analysis): identity bit-exact, slot locality (untouched slots bit-identical,
         edited slots changed), native cache not mutated by arms, cached vs uncached candidate log-probs, repeat noise
         -> outputs/phase_p/p3/val_<m>.json, rows in results/phase_p/validation_parts/pc.csv
  sal    --set dev: native salience of every span (no outcome) -> outputs/phase_p/p3/sal_<m>.jsonl
  calib  (CPU) dev calipers -> results/phase_p/p3/calipers_<m>.json (written once)
  run    --set pilot|dev|blind -> outputs/phase_p/p3/run_<m>.jsonl (resume by key). Blind refuses to start unless the
         calipers file is committed and lane PA's gate passes for (model, D) (p3_kv.gate; --no-pa-gate records the
         override in every row and is never used for primaries).
  PYTHONPATH=src .venv/bin/python src/p3_run.py --model dory --task val
"""
import argparse
import collections
import copy
import hashlib
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p3_graph as G  # noqa: E402

CFG = "phase-p3-v1"
OUT = "outputs/phase_p/p3"
RES = "results/phase_p/p3"
LEDGER = "outputs/phase_o/manifest/o1_ledger.jsonl"
LOG = "outputs/phase_i/logs/i.log"
KVS = (("K", "k"), ("V", "v"), ("KV", "kv"))


def sha(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True).encode()).hexdigest()[:16]


def ukey(m, uid, D):
    return sha([CFG, m, D, uid])


def load_jsonl(p):
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


def append(p, rec):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a") as f:
        f.write(json.dumps(rec) + "\n")
        f.flush()
        os.fsync(f.fileno())


def done(p):
    return {r["key"] for r in load_jsonl(p) if "key" in r}


def ledger_rows(split, path=LEDGER):
    rows = [r for r in load_jsonl(path) if r.get("exploratory") is None]
    if split != "all":
        rows = [r for r in rows if r["split"] == split]
    return rows


def units(rows):
    """-> list of (base, [item]) in balanced order (ledger rank within stratum, then stratum, then hash)."""
    out = []
    for r in rows:
        ws = ("A", "B") if r["kind"] == "synthetic" and r.get("cf_anchor") else ("A",)
        out.append((r["rank"] if r.get("rank") is not None else 10 ** 6, r["stratum"], r["hash"], r,
                    [G.item_from_row(r, w) for w in ws]))
    out.sort(key=lambda x: (x[0], x[1], x[2]))
    return [(x[3]["group"], x[3], x[4]) for x in out]


def block_of(rank):
    """lane PA's block labels (p0_ids.block_of): ranks [0,10) b10, [10,35) b25, [35,85) b50, then 50-blocks."""
    from p0_ids import block_of as b
    return b(rank)


def in_shard(base, shard):
    if not shard:
        return True
    i, n = map(int, shard.split("/"))
    return int(hashlib.sha1(("p3shard" + base).encode()).hexdigest()[:8], 16) % n == i


def prep(K, it):
    """graph + tokens -> (g, B) or (None, reason)."""
    g = G.graph(it)
    if not g["eligible"]:
        return None, g["reason"]
    B = G.build(K.m, K.tok, it, K.hdr, K.prompt_ids, K.enc)
    if B["ids"] != K.prompt_ids(it["prompt_text"]) + K.hdr + (K.enc(it["prefix"]) if it["prefix"] else []) + K.enc(it["sep"] + it["cue"]):
        return None, "ids_rebuild_mismatch"
    e = G.map_tokens(K.tok, it, g, B)
    if e:
        return None, e
    return (g, B), None


def calipers_path(m):
    return f"{RES}/calipers_{m}.json"


def committed(path):
    r = subprocess.run(["git", "ls-files", "--error-unmatch", path], capture_output=True)
    if r.returncode != 0:
        return False
    d = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", path])
    return d.returncode == 0


# ------------------------------------------------------------------------------------------------ arms
def margin(lps):
    return float(sum(lps[0]) - sum(lps[1]))


def js(p, q):
    import torch
    m_ = torch.logsumexp(torch.stack([p.double(), q.double()]), 0) - torch.log(torch.tensor(2.0, dtype=torch.float64, device=p.device))
    return float(0.5 * ((p.double().exp() * (p.double() - m_)).sum() + (q.double().exp() * (q.double() - m_)).sum()))


def run_arm(K, pre, cands, ops=None, donor=None, q0=None):
    """one arm: deep copy of the native prefix cache with ops (donor = immutable other-world Prefix) -> record."""
    c = K.edited(pre, ops, donor)
    lps, q = K.score(pre, c, cands)
    del c
    rec = dict(lp=[[round(x, 6) for x in l] for l in lps], margin=round(margin(lps), 6), n_ops=len(ops or []))
    if q0 is not None:
        rec["js"] = js(q, q0)
    return rec, q


def toks(spans):
    s = set()
    for x in spans:
        s |= set(x["tok"])
    return sorted(s)


def span_meta(x):
    return {k: x.get(k) for k in ("name", "type", "role", "seg", "ntok", "rec", "sal", "tok")}


def unit_arms(K, it, g, B, pre, cal, D, donor=None):
    """all arms of one unit (world). donor: (other world's Prefix, its g, B) for the aligned counterfactual arms."""
    from p3_kv import ops_donor, ops_identity, ops_rollback
    m, cands = K.m, B["cand"]
    par = [x for x in g["spans"] if x["role"] == "parent"]
    sets, diag = G.match(g, cal, it["uid"])
    arms = {}
    a0, q0 = run_arm(K, pre, cands)
    arms["native_D"] = a0
    P_ = toks(par)
    arms["identity"], _ = run_arm(K, pre, cands, ops_identity(m, D, P_), q0=q0)
    for nm, kv in KVS:
        arms[f"rel_{nm}"], _ = run_arm(K, pre, cands, ops_rollback(m, D, P_, kv), q0=q0)
    for j, cs in enumerate(sets):
        T = toks(cs)
        for nm, kv in KVS:
            arms[f"ctl{j}_{nm}"], _ = run_arm(K, pre, cands, ops_rollback(m, D, T, kv), q0=q0)
    if len(par) > 1:
        for ci, comp in enumerate(par):
            arms[f"relc_{comp['name']}_KV"], _ = run_arm(K, pre, cands, ops_rollback(m, D, comp["tok"]), q0=q0)
            for j, cs in enumerate(sets):
                arms[f"ctlc{j}_{comp['name']}_KV"], _ = run_arm(K, pre, cands, ops_rollback(m, D, cs[ci]["tok"]), q0=q0)
    for x in g["negatives"]:
        arms[f"neg_{x['name'][:5]}_KV"], _ = run_arm(K, pre, cands, ops_rollback(m, D, x["tok"]), q0=q0)
    cf = None
    if donor is not None:
        dpre, dg, dB = donor
        dpar = {x["name"]: x for x in dg["spans"] if x["role"] == "parent"}
        aligned = len(dB["ids"]) == len(B["ids"]) and all(dpar.get(x["name"], {}).get("tok") == x["tok"] for x in par)
        cf = dict(aligned=aligned, same_op_text=None)
        if aligned:
            for x in par:
                nm = "cf_state" if x["type"] == "state" else ("cf_op" if x["type"] == "operator" else f"cf_{x['name']}")
                if x["type"] == "operator":
                    cf["same_op_text"] = x["text"] == dpar[x["name"]]["text"]
                arms[nm], _ = run_arm(K, pre, cands, ops_donor(m, D, x["tok"]), donor=dpre, q0=q0)
            if sets:
                dsp = {x["name"]: x for x in dg["spans"]}
                if all(dsp.get(x["name"], {}).get("tok") == x["tok"] for x in sets[0]):
                    arms["cf_ctl0"], _ = run_arm(K, pre, cands, ops_donor(m, D, toks(sets[0])), donor=dpre, q0=q0)
    return arms, sets, diag, cf


def salience_all(K, g, pre, D):
    from p3_kv import salience
    sp = g["spans"] + g["negatives"]
    allt = sorted({t for x in sp for t in x["tok"]})
    sv = dict(zip(allt, salience(pre.cache, K.m, pre.n, allt, D)))
    for x in sp:
        x["sal"] = float(sum(sv[t] for t in x["tok"]) / len(x["tok"]))


# ------------------------------------------------------------------------------------------------ tasks
def task_sal(K, a):
    path = f"{OUT}/sal_{K.m}.jsonl"
    have = done(path)
    D = K.D
    for base, r, its in units(ledger_rows(a.set)):
        for it in its:
            k = ukey(K.m, it["uid"], D)
            if k in have:
                continue
            gb, why = prep(K, it)
            if gb is None:
                append(path, dict(key=k, uid=it["uid"], split=it["split"], eligible=False, reason=why))
                continue
            g, B = gb
            pre = K.prefill(B["ids"], D)
            salience_all(K, g, pre, D)
            append(path, dict(key=k, uid=it["uid"], split=it["split"], stratum=it["stratum"], eligible=True,
                              spans=[span_meta(x) for x in g["spans"]], n_ids=len(B["ids"])))
            del pre
    return 0


def task_calib(m):
    import torch  # noqa: F401  (environment parity only)
    path = calipers_path(m)
    if os.path.exists(path):
        print(f"[p3 calib {m}] frozen file exists: {path}")
        return 0
    recs = [r for r in load_jsonl(f"{OUT}/sal_{m}.jsonl") if r.get("eligible") and r["split"] == "dev"]
    graphs = [dict(spans=r["spans"]) for r in recs]
    cal = G.calibrate(graphs)
    os.makedirs(RES, exist_ok=True)
    ex = [dict(spans=r["spans"]) for r in recs]
    matched = collections.Counter()
    for r, g in zip(recs, ex):
        sets, _ = G.match(g, cal, r["uid"])
        matched[min(len(sets), G.N_CTRL)] += 1
    out = dict(cfg=CFG, model=m, rule="per span type and covariate: dev q90 of |diff| to the nearest same-type candidate "
               "(ntok: integer tokens, rec: |log((rec_c+1)/(rec_t+1))|, sal: |log(sal_c/sal_t)|)", q=0.9,
               n_dev_units=len(recs), calipers=cal, dev_sets_distribution={str(k): v for k, v in sorted(matched.items())},
               n_ctrl=G.N_CTRL, created=time.strftime("%Y-%m-%dT%H:%M:%S"))
    json.dump(out, open(path, "w"), indent=1)
    print(json.dumps(out, indent=1))
    return 0


def task_run(K, a):
    D = K.D
    cp = calipers_path(K.m)
    if not os.path.exists(cp):
        print(f"[p3 run {K.m}] calipers missing ({cp}); run --task sal --set dev then --task calib", flush=True)
        return 2
    cal = json.load(open(cp))["calipers"]
    gate_ok, gate_why = __import__("p3_kv").gate(K.m, D)
    if a.set == "blind":
        if not committed(cp):
            print(f"[p3 run {K.m}] refusing blind: calipers not committed", flush=True)
            return 2
        if not gate_ok and not a.no_pa_gate:
            print(f"[p3 run {K.m}] refusing blind: PA gate {gate_why}", flush=True)
            return 3
    path = f"{OUT}/run_{K.m}{('_' + a.shard.replace('/', 'of')) if a.shard else ''}.jsonl"
    have = set()
    for p in [f"{OUT}/run_{K.m}.jsonl"] + ([path] if a.shard else []):
        have |= done(p)
    t0, nu = time.time(), 0
    U = [u for u in units(ledger_rows(a.set)) if in_shard(u[0], a.shard)]
    if a.blocks:
        U = [u for u in U if block_of(u[1].get("rank") or 0) in a.blocks.split(",")]
    if a.limit:
        U = U[:a.limit]
    for base, r, its in U:
        ks = [ukey(K.m, it["uid"], D) for it in its]
        if all(k in have for k in ks):
            continue
        pre = []
        for it in its:
            gb, why = prep(K, it)
            if gb is None:
                pre.append((it, None, None, why))
                continue
            g, B = gb
            pf = K.prefill(B["ids"], D)
            salience_all(K, g, pf, D)
            pre.append((it, (g, B), pf, None))
        for i, (it, gb, cache, why) in enumerate(pre):
            k = ks[i]
            if k in have:
                continue
            base_rec = dict(key=k, uid=it["uid"], qid=it["qid"], base=base, world=it.get("world"), split=it["split"],
                            stratum=it["stratum"], family=it.get("family"), length=it.get("length"),
                            dataset=it["dataset"], kind="synthetic" if it["synthetic"] else "natural", model=K.m, D=D,
                            runtime=K.runtime, pa_gate=gate_why, pa_gate_override=bool(a.no_pa_gate and not gate_ok),
                            cfg=CFG)
            if gb is None:
                append(f"{OUT}/run_{K.m}.jsonl" if not a.shard else path, dict(base_rec, eligible=False, reason=why))
                continue
            g, B = gb
            donor = None
            if len(pre) == 2 and pre[1 - i][1] is not None:
                donor = (pre[1 - i][2], pre[1 - i][1][0], pre[1 - i][1][1])
            arms, sets, diag, cf = unit_arms(K, it, g, B, cache, cal, D, donor)  # cache = this world's Prefix
            # native S (separate prefill at S; no edit)
            pS = K.prefill(B["ids"], K.S)
            lpS, _ = K.score(pS, pS.cache, B["cand"])
            arms["native_S"] = dict(lp=[[round(x, 6) for x in l] for l in lpS], margin=round(margin(lpS), 6))
            del pS
            par = [x for x in g["spans"] if x["role"] == "parent"]
            c0, c1 = B["cand"]
            fdt = next((i for i in range(min(len(c0), len(c1))) if c0[i] != c1[i]), min(len(c0), len(c1)))
            rec = dict(base_rec, eligible=True, n_ids=len(B["ids"]), n_cand_tok=[len(c) for c in B["cand"]], fdt=fdt,
                       parents=[span_meta(x) for x in par], controls=[[span_meta(x) for x in cs] for cs in sets],
                       negatives=[span_meta(x) for x in g["negatives"]], match_diag=diag, n_sets=len(sets), cf=cf,
                       arms=arms)
            append(f"{OUT}/run_{K.m}.jsonl" if not a.shard else path, rec)
            nu += 1
        del pre
        import torch
        torch.cuda.empty_cache()
        if nu and nu % 20 == 0:
            print(f"[p3 run {K.m}] {nu} units {(time.time() - t0) / nu:.2f}s/unit", flush=True)
    print(f"[p3 run {K.m} {a.set}] done {nu} units in {(time.time() - t0) / 3600:.2f} h", flush=True)
    return 0


def task_val(K, a):
    """integrity checks on pilot items (never analysed); complements lane PA's P0 gate with P3-specific spans."""
    import numpy as np
    import p0_backend as PB
    from p3_kv import fingerprint, ops_identity, ops_rollback
    D, m = K.D, K.m
    res = collections.defaultdict(list)
    seen, pick = set(), []
    for base, r, its in units(ledger_rows("pilot")):
        if r["stratum"] in seen:
            continue
        seen.add(r["stratum"])
        pick.append(its[0])
    pick = pick[:a.limit or 24]
    for it in pick:
        gb, why = prep(K, it)
        if gb is None:
            res["ineligible"].append(why)
            continue
        g, B = gb
        ids, cands = B["ids"], B["cand"]
        # candidate boundary: piecewise == joint tokenization of (cue + candidate)
        for c in cands:
            txt = it["sep"] + it["cue"]
            j = K.enc(txt + K.tok.decode(c))
            res["cand_boundary_ok"].append(float(j[-len(c):] == c))
        pre = K.prefill(ids, D)
        n = pre.n
        fp0 = fingerprint(pre.cache, m, D)
        a0, q0 = run_arm(K, pre, cands)
        a1, _ = run_arm(K, pre, cands)
        res["repeat_margin_absdiff"].append(abs(a0["margin"] - a1["margin"]))
        par = toks([x for x in g["spans"] if x["role"] == "parent"])
        ai, _ = run_arm(K, pre, cands, ops_identity(m, D, par), q0=q0)
        res["identity_margin_absdiff"].append(abs(ai["margin"] - a0["margin"]))
        res["identity_js"].append(ai["js"])
        c = K.edited(pre, ops_rollback(m, D, par))
        others = [t for t in range(n) if t not in set(par)]
        res["locality_untouched_absdiff"].append(abs(fingerprint(c, m, D, others, n) - fingerprint(pre.cache, m, D, others, n)))
        res["locality_edited_changed"].append(float(abs(fingerprint(c, m, D, par, n) - fingerprint(pre.cache, m, D, par, n)) > 0))
        import jkl_arch as A
        same1 = all(bool((PB.kv_at(c, m, A.cache_index(m, l, 1))[0] == PB.kv_at(pre.cache, m, A.cache_index(m, l, 1))[0]).all())
                    for l in K.core)
        res["pass1_untouched"].append(float(same1))
        del c
        ar, _ = run_arm(K, pre, cands, ops_rollback(m, D, par), q0=q0)
        res["rollback_margin_absdelta"].append(abs(ar["margin"] - a0["margin"]))
        res["rollback_js"].append(ar["js"])
        res["native_cache_unmutated_absdiff"].append(abs(fingerprint(pre.cache, m, D) - fp0))
        a2, _ = run_arm(K, pre, cands)
        res["native_after_arms_margin_absdiff"].append(abs(a2["margin"] - a0["margin"]))
        for ci, cnd in enumerate(cands):  # cached (prefill + teacher forcing) vs one forward over the whole sequence
            ref = K.oneshot_lp(ids + cnd, len(ids), D)
            res["cache_vs_oneshot_lp_abserr"] += np.abs(np.array(ref) - np.array(a0["lp"][ci])).tolist()
        del pre
    summ = {}
    for k, v in res.items():
        if k == "ineligible":
            summ[k] = v
            continue
        v = np.array(v, float)
        summ[k] = dict(n=int(len(v)), max=float(v.max()) if len(v) else None, median=float(np.median(v)) if len(v) else None,
                       mean=float(v.mean()) if len(v) else None)
    rows = []
    exact = ("repeat_margin_absdiff", "identity_margin_absdiff", "locality_untouched_absdiff",
             "native_cache_unmutated_absdiff", "native_after_arms_margin_absdiff")
    for k in exact:
        if k in summ:
            rows.append((k + "_max", summ[k]["max"], 0.0, summ[k]["max"] == 0.0))
    for k in ("locality_edited_changed", "pass1_untouched", "cand_boundary_ok"):
        if k in summ:
            rows.append((k + "_mean", summ[k]["mean"], 1.0, summ[k]["mean"] == 1.0))
    if "cache_vs_oneshot_lp_abserr" in summ:
        s_ = summ["cache_vs_oneshot_lp_abserr"]
        rows.append(("cache_vs_oneshot_lp_abserr_median", s_["median"], 0.02, s_["median"] <= 0.02))
        rows.append(("cache_vs_oneshot_lp_abserr_max", s_["max"], 0.1, s_["max"] <= 0.1))
    for k in ("rollback_margin_absdelta", "rollback_js", "identity_js"):
        if k in summ:
            rows.append((k + "_median", summ[k]["median"], "", ""))
    gate = bool(rows) and all(r[3] for r in rows if r[3] != "")
    rows.append(("gate_pc_p3_integrity", "", "", gate))
    os.makedirs(OUT, exist_ok=True)
    json.dump(dict(model=m, D=D, runtime=K.runtime, n_items=len(pick), summary=summ, rows=rows),
              open(f"{OUT}/val_{m}.json", "w"), indent=1)
    write_val(m, D, K.runtime, rows, f"{OUT}/val_{m}.json (private); src/p3_run.py --task val n={len(pick)} pilot items")
    print(json.dumps(summ, indent=1), "\ngate", gate, flush=True)
    return 0  # the gate is recorded (validation_parts/pc.csv); blind lanes stay held until it passes


def write_val(m, D, variant, rows, source, path="results/phase_p/validation_parts/pc.csv", prefix="p3"):
    import csv
    os.makedirs(os.path.dirname(path), exist_ok=True)
    old = list(csv.DictReader(open(path))) if os.path.exists(path) else []
    old = [r for r in old if not (r["model"] == m and r["depth"] == str(D) and r["metric"].startswith(prefix + ":"))]
    for met, val, thr, ok in rows:
        old.append(dict(model=m, variant=variant, depth=str(D), metric=f"{prefix}:{met}", value=val, threshold=thr,
                        passes=ok, source=source))
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["model", "variant", "depth", "metric", "value", "threshold", "passes", "source"])
        w.writeheader()
        w.writerows(old)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=["dory", "ouro", "tml"])
    ap.add_argument("--task", required=True, choices=["val", "sal", "calib", "run"])
    ap.add_argument("--set", default="dev", choices=["pilot", "dev", "blind"])
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--shard", default="")
    ap.add_argument("--blocks", default="", help="comma list of PA block labels (b10,b25,b50,b50_2,...)")
    ap.add_argument("--no-pa-gate", action="store_true")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    if a.model == "tml":
        print("[p3] TML: no validated intervention path (Phase N1: every TML edit/hook path failed); P3-tml unavailable")
        return 0
    if a.task == "calib":
        return task_calib(a.model)
    from p3_kv import KV
    K = KV(a.model)
    rc = dict(val=task_val, sal=task_sal, run=task_run)[a.task](K, a)
    return rc


if __name__ == "__main__":
    sys.exit(main())
