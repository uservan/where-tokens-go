"""Phase N5 continuous causal intervention (lane E): multi-site rollback during decoding on validated fp32 HF engines.

Tasks
  prefix  freeze the 64-token live D prefixes and eligibility (writer text only, never an outcome) ->
          outputs/phase_n/manifest/n5_prefix_<model>_<panel>.jsonl (atomic, never rebuilt). Source: lane C's D-writer
          trace when present, else (--src self) the model's own native D sample through this engine (T .6, top-p .95,
          writer seed 14101 keyed per item) - recorded per row.
  det     determinism / integrity gate on dev items (no outcomes): one-shot vs chunked; packed vs unpacked (teacher
          forced); identity exactly 0; teacher-forced fixed-text test of timing (edits at exactly the intended steps),
          future invariance (earlier positions and upstream layers/passes bit-identical), edit survival (downstream
          cache entries of the edited positions differ and stay as written), recovery after the window; prune ==
          no-prune; repeat noise (native in two pack compositions) -> results/phase_n/n5/det_<model>.json
  run     --block core|dose|nat|long|stress --split dev|blind: one record per item (all arms x 2 seeds), resumable
          by key -> outputs/phase_n/n5/<block>_<model>.jsonl
Blind runs refuse to start until results/phase_n/manifest/n5_manifest.json is committed (statistical lock).
  python src/n5_run.py --model dory --task prefix|det|run [--panel n|m7dev] [--block core] [--split blind]
"""
import argparse
import json
import os
import subprocess
import sys
import time

import numpy as np
import torch

from n5_common import (CAP, CAP_LONG, CFG, MAN, N_SITES, NAT_PER_SET, OUT, PREFIX_TOK, RES5, ROW_SEEDS, WRITER_SEED,
                       append_jsonl, arm_specs, cell_of, done_keys, gen_seed, h256, key, load_jsonl, m7_dev_panel,
                       n_panel_paths, sub10, sub25, wjsonl)
from n5_engine import Engine, top_p_sample, unit_random

MANIFEST = "results/phase_n/manifest/n5_manifest_{m}.json"  # one dated lock per model


# --------------------------------------------------------------------------------------------------- panels
def load_panel(name):
    """-> list of item dicts (qid = common ledger id, kind synth|natural, family/length or dataset, split, group,
    prompt_text, gold, n_options, grader mc|num). 'n' = lane C's frozen Phase N panel (n_panel.py)."""
    if name == "m7dev":
        dev = [x for x in m7_dev_panel() if x["split"] == "dev"]
        return sorted(dev, key=lambda x: h256("n5_m7dev", x["qid"]))[:24]  # mechanics / throughput only
    ps, pn = n_panel_paths()
    out = []
    if ps:
        for r in load_jsonl(ps):
            out.append(dict(qid=r["qid"], kind="synth", family=r["family"], length=r["length"], dataset=r.get("dataset"),
                            split=r["split"], group=r.get("group") or r.get("base"), prompt_text=r["worlds"]["A"]["prompt_text"],
                            gold=r["worlds"]["A"]["gold"], n_options=4, grader="mc"))
    if pn:
        for r in load_jsonl(pn):
            out.append(dict(qid=r["qid"], kind="natural", dataset=r["dataset"], split=r["split"], group=r["group"],
                            prompt_text=r["prompt_text"], gold=r["gold"], n_options=r.get("n_options"),
                            grader="mc" if r.get("n_options") else "num"))
    return out


def header_len(m, tok):
    from jkl_common import HEADER
    return len(tok(HEADER[m], add_special_tokens=False)["input_ids"]) if HEADER[m] else 0


def writer_traces(m, panel):
    """D-writer traces with prompt_ids / ids / n_reason (lane C Phase N writers, or the M7 writers for m7dev)."""
    if panel == "m7dev":
        p = f"outputs/phase_m/gen/m7w_{m}_p4.jsonl"
        return {r["qid"]: r for r in load_jsonl(p)} if os.path.exists(p) else {}
    from jkl_common import SD
    W = {}
    for which in ("syn", "nat"):  # lane C D-writers (outputs/phase_n/n2/gen/w_<set>_<m>_p<D>.jsonl, seed 14101)
        p = f"outputs/phase_n/n2/gen/w_{which}_{m}_p{SD[m][1]}.jsonl"
        for r in (load_jsonl(p) if os.path.exists(p) else []):
            if r.get("seed") == WRITER_SEED and r.get("prompt_ids"):
                W.setdefault(r["qid"], r)
    return W


def _answer_visible(text):
    from m7_run import _answer_visible as av
    import re
    return av(text) or bool(re.search(r"\\boxed\{\s*-?[\d.]", text))


def prompt_ids(m, tok, text):
    ids = tok(tok.apply_chat_template([{"role": "user", "content": text}], tokenize=False, add_generation_prompt=True),
              add_special_tokens=False)["input_ids"]
    if m == "ouro":  # Phase I / M Ouro convention: the reasoning block is opened explicitly
        ids = ids + tok("<think>\n", add_special_tokens=False)["input_ids"]
    return ids


def build_prefixes(m, tok, panel, src, E=None):
    """frozen once; eligibility from the writer text only."""
    path = f"{MAN}/n5_prefix_{m}_{panel}.jsonl"
    if os.path.exists(path):
        return {r["qid"]: r for r in load_jsonl(path)}
    from jkl_common import END
    end_id = tok(END[m], add_special_tokens=False)["input_ids"][0]
    nh = header_len(m, tok)
    items = load_panel(panel)
    W = writer_traces(m, panel) if src != "self" else {}
    cover = sum(q["qid"] in W for q in items) / max(1, len(items))
    if src == "auto":  # one source per model: lane C's writers if they cover the panel, else own native prefixes
        src = "writer" if cover >= .99 else "self"
        if src == "self":
            W = {}
    print(f"[n5 prefix {m} {panel}] writer coverage {cover:.3f} -> source {src}", flush=True)
    selfgen = {}
    if src == "self":  # own native D prefixes, generated in packed batches (det validates packing before 'n' freezes)
        todo = sorted(items, key=lambda q: q["qid"])
        bs = 1 if panel == "m7dev" else (16 if m == "ouro" else 32)
        for p0 in range(0, len(todo), bs):
            part = todo[p0:p0 + bs]
            units = []
            for q in part:
                pids = prompt_ids(m, tok, q["prompt_text"])
                units.append(dict(cache1=E.prefill(pids[:-1]), last=pids[-1], pids=pids,
                                  rows=[dict(kind="native", seed=0, sites=frozenset())],
                                  gens=[torch.Generator().manual_seed(gen_seed("n5w", m, q["qid"], WRITER_SEED))]))
            out = E.run(units, nh + PREFIX_TOK + 1, packed=(m == "ouro" or len(units) > 1))
            for q, u, o in zip(part, units, out):
                selfgen[q["qid"]] = (u["pids"], o[0]["seq"])
            print(f"[n5 prefix {m}] {min(p0 + bs, len(todo))}/{len(todo)}", flush=True)
            del units
            torch.cuda.empty_cache()
    rows = []
    for q in sorted(items, key=lambda q: q["qid"]):
        base = {k: q.get(k) for k in ("qid", "kind", "family", "length", "dataset", "split", "group", "gold",
                                       "n_options", "grader")}
        r = W.get(q["qid"])
        if r is not None:
            gen = r["ids"]
            pids = r["prompt_ids"]
            source = "writer"
        elif src == "self":
            pids, gen = selfgen[q["qid"]]
            source = "self_hf_fp32"
        else:
            rows.append(dict(base, eligible=False, reason="no_writer_trace"))
            continue
        reason = None
        g64 = gen[:nh + PREFIX_TOK]
        if len(gen) < nh + PREFIX_TOK + 1 or end_id in g64 or any(t in E_EOS(tok, m) for t in g64):
            reason = "closed_before_64"
        elif _answer_visible(tok.decode(g64[nh:], skip_special_tokens=False)):
            reason = "answer_visible"
        rows.append(dict(base, eligible=reason is None, reason=reason, src=source, writer_key=(r or {}).get("key"),
                         prompt_ids=pids, gen_ids=g64, nh=nh, n_prefix=len(pids) + len(g64)))
    el = [x for x in rows if x["eligible"]]
    for x in el:  # unrelated donor: same kind, other cell and other group, hash-chosen (block dose)
        c = [y for y in el if y["kind"] == x["kind"] and y.get("group") != x.get("group")
             and cell_of(y) != cell_of(x)]
        x["donor"] = min(c, key=lambda y: h256("n5_donor", x["qid"], y["qid"]))["qid"] if c else None
    os.makedirs(MAN, exist_ok=True)
    wjsonl(path, rows)
    return {r["qid"]: r for r in rows}


def E_EOS(tok, m):
    s = {tok.eos_token_id}
    if m == "ouro":
        s.add(tok.convert_tokens_to_ids("<|im_end|>"))
    return s - {None}


# --------------------------------------------------------------------------------------------------- grading
def grade(m, tok, x, seq, fin, cap):
    from g_grade import extract, to_frac
    from h1_account import grade_mc
    full = tok.decode(x["gen_ids"] + seq, skip_special_tokens=False)
    pred = extract(m, full)
    if x.get("grader", "mc") == "mc":
        ok = bool(grade_mc(m, full, x["gold"], n=x.get("n_options") or 4))
    else:
        a, b = (to_frac(pred) if pred else None), to_frac(str(x["gold"]))
        ok = a is not None and b is not None and a == b
    ok = ok and fin
    tail = seq[-512:]
    grams = [tuple(tail[i:i + 4]) for i in range(max(0, len(tail) - 3))]
    rep = 1 - len(set(grams)) / max(1, len(grams))
    return dict(correct=ok, finished=fin, parse_fail=fin and pred is None, wrong=fin and pred is not None and not ok,
                capped=not fin, n_suffix=len(seq), rep4_tail=round(rep, 4), collapse=(not fin) and rep > 0.75)


def summarize_edits(ed):
    if not ed:
        return {}
    a = lambda k: [e.get(k) for e in ed]
    js = [v for v in a("js_vs_native") if v is not None]
    nu, nd, nn, nh = map(np.array, (a("norm_u"), a("norm_delta"), a("norm_new"), a("norm_h")))
    return dict(edit_t=a("t") if len(ed) <= 32 else [ed[0]["t"], ed[-1]["t"]], norm_u_mean=float(nu.mean()),
                norm_delta_mean=float(nd.mean()), norm_ratio_mean=float((nn / nh).mean()), norm_h_mean=float(nh.mean()),
                js_first=ed[0].get("js_vs_native"), js_mean_same_text=float(np.mean(js)) if js else None,
                n_js=len(js), norm_u=[round(v, 4) for v in nu[:32].tolist()], norm_delta=[round(v, 4) for v in nd[:32].tolist()])


# --------------------------------------------------------------------------------------------------- runs
def make_rows(E, x, block, split, donor_u=None):
    """one unit per item: every arm x both seeds (rows of the same seed share one generator seed: common random
    numbers across arms; random directions depend on (model, qid, seed, site) only)."""
    rows, gens = [], []
    for sd in ROW_SEEDS:
        for name, sp in arm_specs(block, split):
            rw = dict(sp, arm=name, seed=sd)
            if rw.get("dir") == "random":
                rw["rvec"] = (lambda t, sd=sd: unit_random(E.dim, E.m, x["qid"], sd, t))
            if rw.get("dir") == "donor":
                if donor_u is None:
                    continue
                rw["donor_u"] = donor_u
            rows.append(rw)
            gens.append(torch.Generator().manual_seed(gen_seed("n5", E.m, x["qid"], sd)))
    return rows, gens


def items_per_pack(m, block, mem_gb):
    rows_item = len(arm_specs(block, "blind")) * len(ROW_SEEDS)
    if m == "ouro":  # fp32 KV ~3.1 MB / token / row (192 cache slots): <= ~12 rows at ~2.4k context on an H200
        rmax = 12 if mem_gb > 120 else 6
    else:
        rmax = 32 if mem_gb > 120 else 20
    return max(1, rmax // rows_item)


def run_block(E, R, a):
    m, tok = E.m, R.tok
    det = f"{RES5}/det_{m}.json"
    if not (os.path.exists(det) and json.load(open(det)).get("gate_pass")):
        print(f"[n5 {m}] determinism gate missing or failed: {det}", flush=True)
        return 3
    packed_ok = json.load(open(det)).get("packed_pass", False)
    if a.split != "dev":
        mf = MANIFEST.format(m=m)
        logged = subprocess.run(["git", "log", "--oneline", "-1", "--", mf], capture_output=True, text=True).stdout.strip()
        if not (os.path.exists(mf) and logged):
            print(f"[n5 {m}] blind run refused: {mf} not committed", flush=True)
            return 3
    X = build_prefixes(m, tok, a.panel, a.src, E)
    blk = a.block
    kind = "natural" if blk == "nat" else "synth"
    el = [x for x in X.values() if x["eligible"] and x["kind"] == kind and x["split"] == a.split]
    if blk == "dose":
        el = [x for x in el if sub25(x["qid"])]
    if blk == "long":
        el = [x for x in el if sub10(x["qid"])]
    cells = {}
    for x in el:
        cells.setdefault(cell_of(x), []).append(x)
    per = {c: sorted(v, key=lambda x: h256("n5_rank", x["qid"])) for c, v in cells.items()}
    if blk == "nat":
        per = {c: v[:NAT_PER_SET] for c, v in per.items()}
    order, k_ = [], 0  # cell-interleaved rounds (balanced blocks)
    while any(k_ < len(v) for v in per.values()):
        for c in sorted(per):
            if k_ < len(per[c]):
                order.append(per[c][k_])
        k_ += 1
    if a.limit:
        order = order[:a.limit]
    if a.shard:
        i, n = map(int, a.shard.split("/"))
        order = order[i::n]
    if a.subshard:
        i, n = map(int, a.subshard.split("/"))
        order = order[i::n]
    cap = CAP_LONG if blk == "long" else CAP
    os.makedirs(OUT, exist_ok=True)
    path = f"{OUT}/{blk}_{m}.jsonl" if a.panel == "n" else f"{OUT}/{blk}_{m}_{a.panel}.jsonl"
    done = done_keys(path)
    todo = [x for x in order if key(lane="n5", block=blk, model=m, qid=x["qid"], cap=cap, panel=a.panel) not in done]
    mem = torch.cuda.get_device_properties(0).total_memory / 1e9
    ipp = a.units or items_per_pack(m, blk, mem)
    if not packed_ok:
        if m == "ouro":
            print("[n5 ouro] packed (static fp32 cache) path not validated; refusing", flush=True)
            return 3
        ipp = 1  # Dory: one item per batch over a repeated B=1 cache (the Phase M7 path)
    print(f"[n5 {m} {blk} {a.split}] todo={len(todo)} of {len(order)} items_per_pack={ipp} packed_ok={packed_ok}", flush=True)
    t0, n_done = time.time(), 0
    for p0 in range(0, len(todo), ipp):
        pack = todo[p0:p0 + ipp]
        units, meta = [], []
        ti = time.time()
        for x in pack:
            du = None
            if blk == "dose" and x.get("donor") and X[x["donor"]].get("eligible"):
                dx = X[x["donor"]]
                ids_d = dx["prompt_ids"] + dx["gen_ids"]
                du = E.donor_u(ids_d, len(ids_d) - N_SITES, N_SITES)
            ids = x["prompt_ids"] + x["gen_ids"]
            rows, gens = make_rows(E, x, blk, a.split, du)
            units.append(dict(cache1=E.prefill(ids[:-1]), last=ids[-1], rows=rows, gens=gens))
            meta.append(x)
        packed = len(units) > 1 or m == "ouro"
        res = E.run(units, cap, packed=packed)
        dt = time.time() - ti
        by = {}
        for x, u, ur in zip(meta, units, res):
            for rw, rr in zip(u["rows"], ur):
                g = grade(m, tok, x, rr["seq"], rr["fin"], cap)
                rec = dict(arm=rw["arm"], seed=rw["seed"], alpha=rw.get("alpha"), n_sites=len(rw["sites"]),
                           intended=rr["intended"], actual=rr["actual"], diverged_at=rr["diverged_at"],
                           early_finish_in_window=rr["fin"] and len(rr["seq"]) <= (max(rw["sites"]) + 1 if rw["sites"] else 0),
                           first=rr["seq"][0] if rr["seq"] else None, suffix_sha=h256(*rr["seq"])[:16],
                           own_entropy=rr["own_entropy"][:64], **g, **summarize_edits(rr["edits"]))
                by.setdefault(x["qid"], dict(x=x, rows=[], ids={}))["rows"].append(rec)
                by[x["qid"]]["ids"][f"{rw['arm']}|{rw['seed']}"] = rr["seq"]
        recs = []
        for qid, d in by.items():
            x = d["x"]
            recs.append(dict(key=key(lane="n5", block=blk, model=m, qid=qid, cap=cap, panel=a.panel), cfg=CFG, model=m,
                             block=blk, panel=a.panel, qid=qid, kind=x["kind"], split=x["split"], group=x.get("group"),
                             family=x.get("family"), length=x.get("length"), dataset=x.get("dataset"), cell=cell_of(x),
                             n_prefix=x["n_prefix"], src=x.get("src"), mid_layer=E.mid, dtype=str(R.model.dtype),
                             pack=[y["qid"] for y in pack], packed=packed, t_sec_pack=round(dt, 1), n_pack=len(pack),
                             rows=d["rows"], suffix_ids=d["ids"]))
        append_jsonl(path, recs)
        n_done += len(pack)
        el_h = (time.time() - t0) / 3600
        print(f"[n5 {m} {blk}] {n_done}/{len(todo)} items {el_h:.2f} h ({dt:.0f} s last pack of {len(pack)})", flush=True)
        torch.cuda.empty_cache()
    print(f"[n5 {m} {blk}] done {n_done} wall_hours={(time.time() - t0) / 3600:.2f}", flush=True)
    return 0


# --------------------------------------------------------------------------------------------------- det gate
def run_det(E, R, a):
    import n5_engine as NE
    m, tok, D = E.m, R.tok, E.D
    X = build_prefixes(m, tok, a.panel, a.src, E)
    items = [x for x in X.values() if x["eligible"] and x["split"] == "dev"]
    items = sorted(items, key=lambda x: h256("n5_det", x["qid"]))[:a.limit or 6]
    res = []
    n_tf = 96
    for x in items:
        ids = x["prompt_ids"] + x["gen_ids"]
        r = dict(qid_hash=h256(x["qid"])[:8], n_prefix=len(ids))
        # (1) one-shot vs chunked prefill + last token (B=1, no patch)
        l_one = E.oneshot_logits(ids)
        c1 = E.prefill(ids[:-1])
        # native continuation text (sampled once, fixed) for teacher forcing
        g = torch.Generator().manual_seed(gen_seed("n5det", m, x["qid"]))
        base = E.run([dict(cache1=c1, last=ids[-1], rows=[dict(kind="native", seed=0, sites=frozenset())], gens=[g])],
                     n_tf, packed=(m == "ouro"), prune=False)[0][0]
        text = base["seq"]
        eos = E_EOS(tok, m)
        text = text[:next((i for i, t_ in enumerate(text) if t_ in eos), len(text))]
        if len(text) < n_tf:
            print(f"[n5 det] skip item (native text ends before {n_tf} tokens)", flush=True)
            continue
        mk = lambda kind, **k: dict(kind=kind, seed=0, sites=frozenset(range(N_SITES)) if kind != "native" else frozenset(),
                                    alpha=k.pop("alpha", 1.0), dir=k.pop("dir", "u"), **k)
        rv = lambda t: unit_random(E.dim, m, "det", x["qid"], t)
        arms = [mk("native"), mk("edit", alpha=0.0), mk("edit"), mk("edit", dir="random", rvec=rv)]
        names = ["native", "identity", "rollback32", "random32"]
        logs = {}

        def track(t, act, lg, logs=logs):
            logs[t] = (list(act), lg.detach().double().cpu())
        gens = [torch.Generator().manual_seed(1) for _ in arms]
        kc = {}
        tf = E.run([dict(cache1=c1, last=ids[-1], rows=arms, gens=gens, force={j: text for j in range(len(arms))})],
                   n_tf, prune=False, track=track, keep_cache=kc, packed=(m == "ouro"))[0]
        r["oneshot_vs_chunked"] = float((l_one.double().cpu() - logs[0][1][0]).abs().max())
        L = np.array([[float((logs[t][1][j] - logs[t][1][0]).abs().max()) for t in range(n_tf)] for j in range(4)])
        r["identity_max_abs"] = float(L[1].max())
        r["rollback_max_abs_window"] = float(L[2][:N_SITES].max())
        r["rollback_median_abs_window"] = float(np.median(L[2][:N_SITES]))
        lp = {j: torch.stack([torch.log_softmax(logs[t][1][j], -1) for t in range(n_tf)]) for j in range(4)}
        jsr = NE.js_rows(lp[2], lp[0]).numpy()
        jsx = NE.js_rows(lp[3], lp[0]).numpy()
        r["js_rollback_window_mean"] = float(jsr[:N_SITES].mean())
        r["js_random_window_mean"] = float(jsx[:N_SITES].mean())
        r["js_rollback_recovery"] = [float(jsr[t]) for t in (32, 33, 36, 40, 48, 64, 95)]
        r["js_random_recovery"] = [float(jsx[t]) for t in (32, 33, 36, 40, 48, 64, 95)]
        r["timing_ok"] = all(tf[j]["actual"] == N_SITES and [e["t"] for e in tf[j]["edits"]] == list(range(N_SITES))
                             for j in (1, 2, 3)) and tf[0]["actual"] == 0
        r["full_rollback_norm_ok"] = all(abs(e["norm_delta"] - e["norm_u"]) <= 1e-6 * max(1.0, e["norm_u"]) for e in tf[2]["edits"])
        # cache audit (teacher-forced identical text, rows native=0, rollback=2)
        cache = kc["cache"]
        Lp = len(ids) - 1
        nsl = NE.n_slots(cache) if m != "ouro" else cache.k.shape[0]
        prior_ok, upstream_ok, changed, n_changed, id_ok = True, True, False, 0, True
        s_, e_ = NE.A.ARCH[m]["core"]
        nl = NE.A.ARCH[m]["n_layers"]
        for i in range(nsl):
            if m == "ouro":
                K, V = cache.k[i, :, :, :cache.len], cache.v[i, :, :, :cache.len]
                lay, p = i % nl, 1 + i // nl
            else:
                K, V = NE.cache_kv(cache, i)
                lay, p = (i, 1) if i < nl else (s_ + (i - nl) % (e_ - s_), 2 + (i - nl) // (e_ - s_))
            downstream = (p == D and lay > E.mid and s_ <= lay < e_) or (lay >= e_)
            T = K.shape[-2]
            # absolute positions held: last T of (Lp + n_tf) physical slots (sliding layers hold fewer)
            first_abs = Lp + n_tf - T
            pre = max(0, Lp - first_abs)
            if pre and not (torch.equal(K[0, :, :pre], K[2, :, :pre]) and torch.equal(V[0, :, :pre], V[2, :, :pre])):
                prior_ok = False
            post = slice(pre, T)
            same = torch.equal(K[0, :, post], K[2, :, post]) and torch.equal(V[0, :, post], V[2, :, post])
            if not downstream and not same:
                upstream_ok = False
            if downstream and not same:
                changed = True
                n_changed += 1
            if not (torch.equal(K[0], K[1]) and torch.equal(V[0], V[1])):
                id_ok = False
        r.update(prior_positions_identical=prior_ok, upstream_unchanged=upstream_ok, downstream_changed=changed,
                 n_downstream_slots_changed=n_changed, identity_cache_identical=id_ok)
        del kc, cache
        # (2) packed vs unpacked (teacher forced natively) - Dory: unpacked = repeated B=1 cache (M7 path);
        # Ouro: unpacked = official concatenating cache, packed = static fp32 cache
        other = items[(items.index(x) + 1) % len(items)]
        ids_o = other["prompt_ids"] + other["gen_ids"]
        c_o = E.prefill(ids_o[:-1])
        logs_u, logs_p = {}, {}
        nat = [dict(kind="native", seed=0, sites=frozenset())]
        E.run([dict(cache1=c1, last=ids[-1], rows=nat, gens=[torch.Generator().manual_seed(1)], force={0: text})], 48,
              prune=False, packed=False, track=lambda t, act, lg: logs_u.__setitem__(t, lg[0].double().cpu()))
        E.run([dict(cache1=c_o, last=ids_o[-1], rows=nat * 2, gens=[torch.Generator().manual_seed(2) for _ in range(2)]),
               dict(cache1=c1, last=ids[-1], rows=nat, gens=[torch.Generator().manual_seed(1)], force={0: text})], 48,
              prune=False, packed=True, track=lambda t, act, lg: logs_p.__setitem__(t, lg[2].double().cpu()))
        dpk = [float((logs_u[t] - logs_p[t]).abs().max()) for t in range(48)]
        r["packed_vs_unpacked_max"] = max(dpk)
        r["packed_vs_unpacked_median"] = float(np.median(dpk))
        r["packed_argmax_agree"] = float(np.mean([int(logs_u[t].argmax() == logs_p[t].argmax()) for t in range(48)]))
        # (3) sampled decode: identity == native; repeat noise (same seed, two pack compositions); prune == no-prune
        mkg = lambda n, s: [torch.Generator().manual_seed(s) for _ in range(n)]
        two = [mk("native"), mk("edit", alpha=0.0)]
        o1 = E.run([dict(cache1=c1, last=ids[-1], rows=two, gens=mkg(2, 7))], 128, packed=(m == "ouro"))[0]
        o2 = E.run([dict(cache1=c_o, last=ids_o[-1], rows=[mk("native")] * 3, gens=mkg(3, 9)),
                    dict(cache1=c1, last=ids[-1], rows=two, gens=mkg(2, 7))], 128, packed=True)[1]
        r["decode_native_eq_identity"] = o1[0]["seq"] == o1[1]["seq"] and o2[0]["seq"] == o2[1]["seq"]
        r["repeat_native_equal"] = o1[0]["seq"] == o2[0]["seq"]
        r["repeat_first_diff"] = next((i for i, (u, v) in enumerate(zip(o1[0]["seq"], o2[0]["seq"])) if u != v), None)
        st = set(int(t) for t in torch.as_tensor(x["gen_ids"]).bincount().topk(3).indices.tolist())
        four = [mk("native"), mk("edit", alpha=0.0), mk("edit"), mk("edit", dir="random", rvec=rv)]
        outs = [E.run([dict(cache1=c1, last=ids[-1], rows=four, gens=mkg(4, 11))], 96, prune=pr, stop=st,
                      packed=(m == "ouro"))[0] for pr in (True, False)]
        r["prune_eq_noprune"] = [o["seq"] for o in outs[0]] == [o["seq"] for o in outs[1]]
        r["prune_lengths"] = [len(o["seq"]) for o in outs[0]]
        res.append(r)
        print(json.dumps(r)[:600], flush=True)
        torch.cuda.empty_cache()
    agg = lambda k, f=max: f([x[k] for x in res]) if res else None
    gate = bool(res) and all(x["identity_max_abs"] == 0.0 and x["identity_cache_identical"] and x["prior_positions_identical"]
                             and x["upstream_unchanged"] and x["downstream_changed"] and x["timing_ok"]
                             and x["decode_native_eq_identity"] and x["prune_eq_noprune"] and x["full_rollback_norm_ok"]
                             for x in res)
    packed_pass = bool(res) and agg("packed_vs_unpacked_max") <= 1e-3 and min(x["packed_argmax_agree"] for x in res) >= .99
    out = dict(cfg=CFG, model=m, dtype=str(R.model.dtype), mid_layer=E.mid, core=list(NE.A.ARCH[m]["core"]), D=D,
               panel=a.panel, n=len(res), gate_pass=gate, packed_pass=packed_pass,
               packed_rule="max |logit| packed vs unpacked (48 teacher-forced steps) <= 1e-3 and argmax agreement >= .99",
               max_identity=agg("identity_max_abs"), max_oneshot_vs_chunked=agg("oneshot_vs_chunked"),
               max_packed_vs_unpacked=agg("packed_vs_unpacked_max"),
               median_rollback_abs_window=float(np.median([x["rollback_median_abs_window"] for x in res])) if res else None,
               repeat_native_equal_rate=float(np.mean([x["repeat_native_equal"] for x in res])) if res else None,
               items=res)
    os.makedirs(RES5, exist_ok=True)
    json.dump(out, open(f"{RES5}/det_{m}.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "items"}), flush=True)
    return 0 if gate else 3


def run_bgate(E, R, a):
    """batched-edit equivalence on Phase N dev prefixes (no outcomes): each edit row of the production pack layout
    (4 items x [native, identity, rollback32, random32] x 2 seeds, packed) vs the same row alone at B=1 (unpacked
    repeated cache = one sequence per forward), teacher forced on the item's own native text for 48 steps.
    Per row: top-1 agreement, max full-vocabulary |dlog p| (lane B's batch criterion: top-1 1.0 and <= 1e-2), JS, and
    agreement of the token the production sampler would draw (same generator state per step) -> det_<m>_bgate.json"""
    import n5_engine as NE
    m, tok = E.m, R.tok
    X = build_prefixes(m, tok, "n", "auto", E)
    dev = sorted([x for x in X.values() if x["eligible"] and x["split"] == "dev"], key=lambda x: h256("n5_bgate", x["qid"]))
    dev = dev[:a.limit or 100]
    ipp = 4 if m != "ouro" else 1
    nT = 48
    res = []
    for p0 in range(0, len(dev), ipp):
        pack = dev[p0:p0 + ipp]
        units, texts = [], []
        for x in pack:
            ids = x["prompt_ids"] + x["gen_ids"]
            c1 = E.prefill(ids[:-1])
            base = E.run([dict(cache1=c1, last=ids[-1], rows=[dict(kind="native", seed=0, sites=frozenset())],
                               gens=[torch.Generator().manual_seed(gen_seed("n5bg", m, x["qid"]))])], nT, prune=False,
                         packed=(m == "ouro"))[0][0]["seq"]
            eos = E_EOS(tok, m)
            text = [t for t in base if t not in eos][:nT]
            text += [text[-1]] * (nT - len(text))
            rows, gens = make_rows(E, x, "core", "blind")
            units.append(dict(cache1=c1, last=ids[-1], rows=rows, gens=gens, force={j: text for j in range(len(rows))}))
            texts.append(text)
        LP = {}
        E.run(units, nT, prune=False, packed=True, track=lambda t, act, lg: LP.__setitem__(t, lg.double().cpu()))
        b0 = 0
        for x, u in zip(pack, units):
            for j, rw in enumerate(u["rows"]):
                if rw["arm"] == "native" and rw["seed"] != ROW_SEEDS[0]:
                    b0 += 1
                    continue
                L1 = {}
                g1 = [torch.Generator().manual_seed(1)]
                E.run([dict(cache1=u["cache1"], last=u["last"], rows=[dict(rw, kind=rw["kind"])], gens=g1,
                            force={0: u["force"][j]})], nT, prune=False, packed=(m == "ouro"),
                      track=lambda t, act, lg, L1=L1: L1.__setitem__(t, lg.double().cpu()))
                lp_p = torch.stack([torch.log_softmax(LP[t][b0], -1) for t in range(nT)])  # b0 = global row index
                lp_1 = torch.stack([torch.log_softmax(L1[t][0], -1) for t in range(nT)])
                d = (lp_p - lp_1).abs()
                gA = [torch.Generator().manual_seed(gen_seed("n5bgs", x["qid"], t)) for t in range(nT)]
                gB = [torch.Generator().manual_seed(gen_seed("n5bgs", x["qid"], t)) for t in range(nT)]
                sa = [top_p_sample(lp_p[t:t + 1].float() * 0.6, [gA[t]])[0] for t in range(nT)]
                sb = [top_p_sample(lp_1[t:t + 1].float() * 0.6, [gB[t]])[0] for t in range(nT)]
                res.append(dict(qid_hash=h256(x["qid"])[:8], arm=rw["arm"], seed=rw["seed"],
                                top1_agree=float((lp_p.argmax(-1) == lp_1.argmax(-1)).double().mean()),
                                max_abs_dlogp=float(d.max()), median_abs_dlogp_top1=float(d.gather(1, lp_1.argmax(-1, keepdim=True)).median()),
                                max_js=float(NE.js_rows(lp_p, lp_1).max()),
                                sample_agree=float(np.mean([u_ == v_ for u_, v_ in zip(sa, sb)]))))
                b0 += 1
        print(f"[n5 bgate {m}] {min(p0 + ipp, len(dev))}/{len(dev)} max_dlogp so far {max(r['max_abs_dlogp'] for r in res):.2e}", flush=True)
        torch.cuda.empty_cache()
    ed = [r for r in res if r["arm"] != "native"]
    laneB = all(r["top1_agree"] == 1.0 and r["max_abs_dlogp"] <= 1e-2 for r in res)
    n5rule = (np.mean([r["top1_agree"] for r in ed]) >= .999 and np.mean([r["sample_agree"] for r in ed]) >= .999
              and max(r["max_js"] for r in ed) <= 1e-5)
    out = dict(model=m, n_prefixes=len(dev), n_rows=len(res), laneB_batch_rule_pass=bool(laneB), n5_decision_rule_pass=bool(n5rule),
               n5_rule="edit rows: mean top-1 agreement >= .999, mean sampled-token agreement (same generator state) >= .999, "
                       "max full-vocabulary JS <= 1e-5 (prespecified 2026-12-31 07:00 before this gate ran)",
               worst_max_abs_dlogp=max(r["max_abs_dlogp"] for r in res), worst_max_js=max(r["max_js"] for r in res),
               mean_top1=float(np.mean([r["top1_agree"] for r in res])), mean_sample_agree=float(np.mean([r["sample_agree"] for r in res])),
               n_rows_fail_laneB=sum(not (r["top1_agree"] == 1.0 and r["max_abs_dlogp"] <= 1e-2) for r in res), rows=res)
    json.dump(out, open(f"{RES5}/det_{m}_bgate.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}), flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--task", required=True, choices=["det", "prefix", "run", "bgate"])
    ap.add_argument("--block", default="core", choices=["core", "dose", "nat", "long", "stress"])
    ap.add_argument("--split", default="dev")
    ap.add_argument("--panel", default="n", choices=["n", "m7dev"])
    ap.add_argument("--src", default="auto", choices=["auto", "self", "writer"])
    ap.add_argument("--shard", default="")
    ap.add_argument("--subshard", default="")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--units", type=int, default=0, help="items per pack (0 = auto)")
    ap.add_argument("--procs", type=int, default=1)
    a = ap.parse_args()
    torch.set_grad_enabled(False)
    if a.task == "run" and a.procs > 1 and not a.subshard:
        ps = [subprocess.Popen([sys.executable] + sys.argv + ["--subshard", f"{c}/{a.procs}"]) for c in range(a.procs)]
        rc = [p.wait() for p in ps]
        print(f"[n5 {a.model} {a.block}] workers exit {rc}", flush=True)
        return max(rc)
    from jkl_hf import Runner
    R = Runner(a.model, dtype=torch.float32)
    E = Engine(R)
    if a.task == "prefix":
        X = build_prefixes(a.model, R.tok, a.panel, a.src, E)
        print(json.dumps({"n": len(X), "eligible": sum(x["eligible"] for x in X.values())}), flush=True)
        return 0
    if a.task == "bgate":
        return run_bgate(E, R, a)
    return run_det(E, R, a) if a.task == "det" else run_block(E, R, a)


if __name__ == "__main__":
    raise SystemExit(main())
