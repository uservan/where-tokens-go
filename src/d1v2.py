"""Phase D expansion, D1 (docs/phase-d-expansion.md §3.4): TML prompt-depth vs decode-depth on the frozen v2 frame.

Arms (prompt passes, decode passes): SS (1,1), DS (5,1), SD (1,5; missing pass states copied from pass 1 = "last"),
DD (5,5). Same split point in every arm: the prompt without its final assistant-cue token is prefilled at P_prompt,
the cue and every generated token run at P_decode (src/d1_hf.split_run). Two paired seeds (1000, 1001 as in the pilot).
T=0.6, top-p 0.95. Default cap 16384 (direct pilot replication); --cap 32768 on the preselected hard subset.

Reasoning length is counted from token ids: tokens before the first <|end_message|> of the generation. If the
reasoning block never closes (cap hit), all generated tokens are reasoning and the row is flagged censored. (The pilot
counted the closed-block regex and therefore recorded 0 reasoning tokens for unclosed traces; pilot rows are re-counted
from n_gen when reused.)

  --validate2 : long-prompt split-vs-unsplit control with a same-depth numerical reference + persistent-state audit
  default     : generation for --arms over --select (w1 | full | cap32k) items, sharded by qid hash

  python src/d1v2.py --validate2 --out outputs/phase_d_v2/d1
  python src/d1v2.py --arms SS,DD --select w1 --shard 0 --nshard 2 --out outputs/phase_d_v2/d1
"""
import argparse
import hashlib
import json
import os
import time

import torch

from analyze import grade, last_boxed, split_trace
from d1_hf import D, LOOP0, LOOP1, NL, PassCounter, chat_ids, extend_cache, full_run, set_depth, split_run, strip_pad
from loops import load, load_tokenizer
from v3_frame import RAW_DIRS, reasoning_of

ARMS = {"SS": (1, 1), "DS": (D, 1), "SD": (1, D), "DD": (D, D)}
DECODE = "T0.6_p0.95"
PILOT = "outputs/phase_d/d1"


def sha(x):
    return hashlib.sha1(json.dumps(x).encode()).hexdigest()[:16]


def qshard(q, n):
    return int(hashlib.sha1(q.encode()).hexdigest(), 16) % n


def select(frame, mode, datasets):
    rows = [r for r in frame if r["dataset"] in datasets]
    if mode == "w1":
        rows = [r for r in rows if r["d1_w1"]]
    elif mode == "cap32k":  # preselected before outcomes: first 20 D1 wave-1 items of GPQA and OlympiadBench
        rows = [r for r in rows if r["d1_w1"] and r["dataset"] in ("gpqa", "olympiad")]
        rows = [r for ds in ("gpqa", "olympiad") for r in sorted((x for x in rows if x["dataset"] == ds),
                                                                key=lambda x: x["d1_prio"])[:20]]
    return sorted(rows, key=lambda r: (r["dataset"], r["d1_prio"]))


def outcome(tok, ds, gold, g, cap):
    """Parse one generation (ids after the reasoning opener)."""
    endm = tok.convert_tokens_to_ids("<|end_message|>")
    g = strip_pad(g, tok)
    raw = tok.decode(g, skip_special_tokens=False)
    closed = endm in g
    n_reason = g.index(endm) if closed else len(g)
    _, final, has_text = split_trace("tml", "<|message_model|><|content_thinking|>" + raw)
    pred = last_boxed(final) if has_text else None
    cat = ("cap" if len(g) >= cap and not has_text else "no_answer" if pred is None else
           "correct" if grade(ds, pred, gold) else "wrong")
    return dict(n_gen=len(g), n_reason=n_reason, reason_closed=closed, censored=not closed, ended=has_text,
                truncated=len(g) >= cap, pred=pred, correct=cat == "correct", outcome=cat), raw


def long_prompts(tok, frame):
    """Question + 2048 / 8192 tokens of the shallow source reasoning; 2 GPQA + 2 OlympiadBench D1 wave-1 items."""
    from data import load_questions
    cand = [r for r in frame if r["d1_w1"] and r["dataset"] in ("gpqa", "olympiad")]
    text = {(ds, q["qid"]): q["prompt_text"] for ds in ("gpqa", "olympiad") for q in load_questions(ds, 10 ** 6)}
    src = {}
    for d in RAW_DIRS:
        for fn in sorted(os.listdir(d)):
            if fn.startswith("tml_"):
                for l in open(os.path.join(d, fn)):
                    r = json.loads(l)
                    if r["seed"] == 42 and r["passes"] == 1 and (r["dataset"], r["qid"]) in text:
                        src.setdefault((r["dataset"], r["qid"]), r["raw"])
    picks = []
    for ds in ("gpqa", "olympiad"):
        for r in sorted((c for c in cand if c["dataset"] == ds), key=lambda c: c["d1_prio"]):
            ids = tok(reasoning_of("tml", src[(ds, r["qid"])])[0], add_special_tokens=False)["input_ids"]
            if len(ids) >= 8192:
                picks.append((ds, r["qid"], ids))
            if sum(p[0] == ds for p in picks) == 2:
                break
    prompts = []
    for ds, q, ids in picks:
        for L in (2048, 8192):
            prompts.append(dict(dataset=ds, qid=q, L=L, ids=chat_ids(tok, text[(ds, q)]) + ids[:L]))
    return prompts


def validate2(model, tok, frame, out):
    """Long prompts split at the last token vs unsplit, with a padded same-depth forward as numerical reference."""
    prompts = long_prompts(tok, frame)
    rep = {"n_prompts": len(prompts), "lengths": [len(p["ids"]) for p in prompts], "checks": [], "state_audit": []}

    def cmp(a, b):
        la, lb = torch.log_softmax(a, -1), torch.log_softmax(b, -1)
        return dict(max_abs=float((a - b).abs().max()), kl=float((la.exp() * (la - lb)).sum(-1).max()),
                    argmax_equal=bool((a.argmax(-1) == b.argmax(-1)).all()))

    pad = tok.pad_token_id
    for dep in (1, D):
        for p in prompts:
            ids = torch.tensor([p["ids"]], device="cuda")
            set_depth(model, dep)
            f_single = model(input_ids=ids, logits_to_keep=1).logits[:, -1].float()
            # same-depth numerical reference: the same forward with 64 left-pad tokens and an attention mask
            ids_p = torch.tensor([[pad] * 64 + p["ids"]], device="cuda")
            mask = torch.tensor([[0] * 64 + [1] * len(p["ids"])], device="cuda")
            f_padded = model(input_ids=ids_p, attention_mask=mask, logits_to_keep=1).logits[:, -1].float()
            f_split, g_split = split_run(model, tok, [p["ids"]], dep, dep, "last", 32, 0, greedy=True)
            _, g_full = full_run(model, tok, [p["ids"]], dep, 32)
            ref, err = cmp(f_single, f_padded), cmp(f_single, f_split)
            ok = err["argmax_equal"] and err["kl"] <= max(3 * ref["kl"], 1e-3)
            rep["checks"].append(dict(depth=dep, dataset=p["dataset"], qid=p["qid"], L=p["L"], n=len(p["ids"]),
                                      reference_full_vs_padded=ref, split_vs_full=err, within_reference=ok,
                                      greedy32_identical=strip_pad(g_split[0], tok) == strip_pad(g_full[0], tok)))
            torch.cuda.empty_cache()
    # persistent-state audit: cache after full forward vs after split (prefill N-1, then the cue), same depth
    p = prompts[0]
    for dep in (1, D):
        set_depth(model, dep)
        ids = torch.tensor([p["ids"]], device="cuda")
        cf_ = model(input_ids=ids, use_cache=True)
        cf_ = cf_.past_key_values if hasattr(cf_, "past_key_values") else cf_.cache
        cs = model(input_ids=ids[:, :-1], use_cache=True)
        cs = cs.past_key_values if hasattr(cs, "past_key_values") else cs.cache
        model(input_ids=ids[:, -1:], cache=cs, use_cache=True)
        layers = []
        for i, (la, lb) in enumerate(zip(cf_.layers, cs.layers)):
            attrs = {}
            for k, v in vars(la).items():
                vb = getattr(lb, k, None)
                if torch.is_tensor(v) and torch.is_tensor(vb):
                    attrs[k] = dict(shape=list(v.shape), max_abs=float((v.float() - vb.float()).abs().max()) if v.shape == vb.shape else None)
                elif isinstance(v, dict):
                    for kk, vv in v.items():
                        vvb = (vb or {}).get(kk) if isinstance(vb, dict) else None
                        if torch.is_tensor(vv) and torch.is_tensor(vvb):
                            attrs[f"{k}[{kk}]"] = dict(shape=list(vv.shape), max_abs=float((vv.float() - vvb.float()).abs().max()))
            layers.append(dict(layer=i, cls=type(la).__name__, role=("prelude" if i < LOOP0 else "core_p1" if i < LOOP1 else
                                                                   "coda" if i < NL else f"core_p{2 + (i - NL) // (LOOP1 - LOOP0)}"),
                               states=attrs))
        rep["state_audit"].append(dict(depth=dep, n_layers_full=len(cf_.layers), n_layers_split=len(cs.layers), layers=layers))
        del cf_, cs
        torch.cuda.empty_cache()
    # SD synthesis audit: which layers are synthesized and that they equal their pass-1 source
    set_depth(model, 1)
    ids = torch.tensor([p["ids"][:-1]], device="cuda")
    c = model(input_ids=ids, use_cache=True)
    c = c.past_key_values if hasattr(c, "past_key_values") else c.cache
    n0 = len(c.layers)
    extend_cache(c, D, "last")
    rep["sd_synthesized_layers"] = dict(before=n0, after=len(c.layers),
                                        sources=[LOOP0 + (i - NL) % (LOOP1 - LOOP0) for i in range(NL, len(c.layers))])
    rep["pass"] = all(ch["within_reference"] for ch in rep["checks"])
    json.dump(rep, open(f"{out}/validation_v2.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in rep.items() if k != "state_audit"}, indent=1))


def validate3(model, tok, frame, out):
    """fp32 numerical reference (same eager path, bf16 weights upcast) for the long-prompt split check.

    Pre-registered criterion (fixed before this check was run, after validate2 failed on 3/16 prompts whose padded
    reference difference was exactly zero): with KL(p_fp32 || p_x) for x = bf16 full and bf16 split forwards,
      (a) whenever argmax(full_bf16) == argmax(fp32), argmax(split_bf16) == argmax(fp32);
      (b) mean_KL(split) <= 2 * mean_KL(full) + 1e-4 at each depth;
      (c) max_KL(split) <= 0.01.
    """
    prompts = long_prompts(tok, frame)
    res = {}
    for dep in (1, D):
        set_depth(model, dep)
        for i, p in enumerate(prompts):
            ids = torch.tensor([p["ids"]], device="cuda")
            res[(dep, i, "full")] = model(input_ids=ids, logits_to_keep=1).logits[:, -1].float().cpu()
            res[(dep, i, "split")] = split_run(model, tok, [p["ids"]], dep, dep, "last", 1, 0, greedy=True)[0].cpu()
            torch.cuda.empty_cache()
    torch.cuda.empty_cache()
    model.float()
    for dep in (1, D):
        set_depth(model, dep)
        for i, p in enumerate(prompts):
            res[(dep, i, "fp32")] = model(input_ids=torch.tensor([p["ids"]], device="cuda"), logits_to_keep=1).logits[:, -1].float().cpu()
            torch.cuda.empty_cache()

    def kl(a, b):
        la, lb = torch.log_softmax(a, -1), torch.log_softmax(b, -1)
        return float((la.exp() * (la - lb)).sum(-1).max())

    rep = {"criterion": validate3.__doc__, "rows": [], "per_depth": {}}
    ok = True
    for dep in (1, D):
        kf, ks = [], []
        for i, p in enumerate(prompts):
            r32, rf, rs = res[(dep, i, "fp32")], res[(dep, i, "full")], res[(dep, i, "split")]
            af, as_ = bool((rf.argmax(-1) == r32.argmax(-1)).all()), bool((rs.argmax(-1) == r32.argmax(-1)).all())
            kf.append(kl(r32, rf))
            ks.append(kl(r32, rs))
            a_ok = (not af) or as_
            ok &= a_ok
            rep["rows"].append(dict(depth=dep, dataset=p["dataset"], qid=p["qid"], L=p["L"], kl_full=kf[-1], kl_split=ks[-1],
                                    argmax_full_eq_fp32=af, argmax_split_eq_fp32=as_, crit_a=a_ok))
        b = sum(ks) / len(ks) <= 2 * sum(kf) / len(kf) + 1e-4
        c = max(ks) <= 0.01
        ok &= b and c
        rep["per_depth"][dep] = dict(mean_kl_full=sum(kf) / len(kf), mean_kl_split=sum(ks) / len(ks), max_kl_split=max(ks),
                                     crit_b=b, crit_c=c)
    rep["pass"] = bool(ok)
    json.dump(rep, open(f"{out}/validation_v3.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in rep.items() if k != "criterion"}, indent=1))


def validate_fp32(model, tok, frame, out):
    """fp32 split path (model upcast to fp32 for every forward), after validate3 failed in bf16.

    Pre-registered criterion (fixed before running): on the same 8 long prompts at depths 1 and 5, fp32 split vs fp32
    unsplit forward: argmax equal on 16/16 and max KL(full || split) <= 1e-5; greedy 32-token continuations reported.
    """
    prompts = long_prompts(tok, frame)
    model.float()
    rows, ok = [], True
    for dep in (1, D):
        set_depth(model, dep)
        for p in prompts:
            ids = torch.tensor([p["ids"]], device="cuda")
            f_full = model(input_ids=ids, logits_to_keep=1).logits[:, -1].float()
            f_split, g_split = split_run(model, tok, [p["ids"]], dep, dep, "last", 32, 0, greedy=True)
            _, g_full = full_run(model, tok, [p["ids"]], dep, 32)
            la, lb = torch.log_softmax(f_full, -1), torch.log_softmax(f_split, -1)
            kl = float((la.exp() * (la - lb)).sum(-1).max())
            am = bool((f_full.argmax(-1) == f_split.argmax(-1)).all())
            ok &= am and kl <= 1e-5
            rows.append(dict(depth=dep, dataset=p["dataset"], qid=p["qid"], L=p["L"], kl=kl, argmax_equal=am,
                             max_abs=float((f_full - f_split).abs().max()),
                             greedy32_identical=strip_pad(g_split[0], tok) == strip_pad(g_full[0], tok)))
            torch.cuda.empty_cache()
    rep = dict(criterion=validate_fp32.__doc__, rows=rows, max_kl=max(r["kl"] for r in rows), pass_=bool(ok))
    json.dump(rep, open(f"{out}/validation_fp32.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in rep.items() if k != "criterion"}, indent=1))


def locate_divergence(model, tok, frame, out):
    """fp32, depth 5: per decoder-layer call, last-position output of a one-shot forward vs the cached cue step."""
    prompts = long_prompts(tok, frame)
    model.float()
    set_depth(model, D)
    layers = [m for m in model.modules() if type(m).__name__.endswith("DecoderLayer")]
    rec = []

    def hook(mod, inp, outp):
        h = outp[0] if isinstance(outp, tuple) else outp
        rec.append((type(mod).__name__, h[:, -1].detach().float().cpu()))

    hs = [m.register_forward_hook(hook) for m in layers]
    res = []
    for p in prompts[:4]:
        ids = torch.tensor([p["ids"]], device="cuda")
        rec.clear()
        model(input_ids=ids, logits_to_keep=1)
        full = list(rec)
        c = model(input_ids=ids[:, :-1], use_cache=True, logits_to_keep=1)
        c = c.past_key_values if hasattr(c, "past_key_values") else c.cache
        rec.clear()
        model(input_ids=ids[:, -1:], cache=c, use_cache=True)
        step = list(rec)
        diffs = [dict(call=i, cls=a[0], max_abs=float((a[1] - b[1]).abs().max()),
                      rel=float((a[1] - b[1]).norm() / (a[1].norm() + 1e-9))) for i, (a, b) in enumerate(zip(full, step))]
        first = next((d for d in diffs if d["rel"] > 1e-4), None)
        res.append(dict(dataset=p["dataset"], L=p["L"], n_calls_full=len(full), n_calls_step=len(step), first_divergent=first,
                        diffs=diffs))
        del c
        torch.cuda.empty_cache()
    for h in hs:
        h.remove()
    json.dump(res, open(f"{out}/divergence_fp32_d{D}.json", "w"), indent=1)
    for r in res:
        print(r["dataset"], r["L"], r["n_calls_full"], r["n_calls_step"], r["first_divergent"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--validate2", action="store_true")
    ap.add_argument("--validate3", action="store_true")
    ap.add_argument("--validate-fp32", action="store_true")
    ap.add_argument("--locate", action="store_true")
    ap.add_argument("--arms", default="SS,DS,SD,DD")
    ap.add_argument("--select", default="w1", choices=["w1", "full", "cap32k"])
    ap.add_argument("--datasets", default="gpqa,olympiad,math500")
    ap.add_argument("--frame", default="outputs/phase_d_v2/frame/frame_questions.jsonl")
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--cap", type=int, default=16384)
    ap.add_argument("--batch", type=int, default=40)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--nshard", type=int, default=1)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    tok = load_tokenizer("tml")
    frame = [json.loads(l) for l in open(a.frame)]
    with torch.no_grad():
        model = load("tml", D, attn="eager")
        if a.validate2:
            return validate2(model, tok, frame, a.out)
        if a.validate3:
            return validate3(model, tok, frame, a.out)
        if a.locate:
            return locate_divergence(model, tok, frame, a.out)
        if a.validate_fp32:
            return validate_fp32(model, tok, frame, a.out)
        run(model, tok, frame, a)


def run(model, tok, frame, a):
    from data import load_questions
    rows = [r for r in select(frame, a.select, a.datasets.split(",")) if qshard(r["qid"], a.nshard) == a.shard]
    text = {}
    for ds in {r["dataset"] for r in rows}:
        for q in load_questions(ds, 1000 if ds == "mmlupro" else 10 ** 6):
            text[(ds, q["qid"])] = q
    arms = a.arms.split(",")
    path = f"{a.out}/d1_{a.select}_{''.join(arms)}_cap{a.cap}.s{a.shard}of{a.nshard}.jsonl"
    done = {json.loads(l)["key2"] for l in open(path)} if os.path.exists(path) else set()
    todo = {}
    for r in rows:
        q = text[(r["dataset"], r["qid"])]
        assert q["prompt_hash"] == r["prompt_hash"], r["qid"]
        ids = chat_ids(tok, q["prompt_text"])
        for arm in arms:
            for rep in range(a.seeds):
                k2 = sha(["tml", r["revision"], r["dataset"], r["qid"], sha(ids), arm, 1000 + rep, a.cap, "last", DECODE])
                if k2 not in done:
                    todo[k2] = dict(r=r, ids=ids, arm=arm, rep=rep)
    # exact-match reuse of pilot rows (MATH, policy last, cap 16384, seeds 1000/1001); reasoning re-counted from n_gen
    reused = 0
    if a.cap == 16384 and os.path.isdir(PILOT):
        with open(path, "a") as fh:
            for fn in sorted(os.listdir(PILOT)):
                if not (fn.startswith("d1_last_") and fn.endswith(".jsonl")):
                    continue
                for l in open(os.path.join(PILOT, fn)):
                    p = json.loads(l)
                    hit = [k for k, t in todo.items() if t["r"]["qid"] == p["qid"] and t["arm"] == p["arm"]
                           and 1000 + t["rep"] == p["seed"] and t["r"]["dataset"] == p["dataset"]]
                    if hit:
                        t = todo.pop(hit[0])
                        nr = p["n_reason"] if p["ended"] else p["n_gen"]
                        fh.write(json.dumps(dict(model="tml", dataset=p["dataset"], qid=p["qid"], arm=p["arm"],
                                                 p_prompt=p["p_prompt"], p_decode=p["p_decode"], policy="last",
                                                 replicate=t["rep"], seed=p["seed"], cap=a.cap, n_gen=p["n_gen"],
                                                 n_reason=nr, n_reason_recounted=not p["ended"],
                                                 reason_closed=None, censored=not p["ended"], ended=p["ended"],
                                                 truncated=p["truncated"], pred=p["pred"], correct=p["correct"],
                                                 outcome=("correct" if p["correct"] else "cap" if p["truncated"] and not p["ended"]
                                                          else "no_answer" if p["pred"] is None else "wrong"),
                                                 d1_pilot=True, previously_studied=t["r"]["previously_studied"],
                                                 reused_from=fn, key2=hit[0])) + "\n")
                        reused += 1
    print(f"[d1v2] select={a.select} arms={arms} cap={a.cap} questions={len(rows)} reused={reused} "
          f"done_before={len(done)} todo={len(todo)}", flush=True)
    by = {}
    for k2, t in todo.items():
        by.setdefault((t["arm"], t["rep"]), []).append((k2, t))
    t_all = time.time()
    for (arm, rep), items in sorted(by.items()):
        pp, pd = ARMS[arm]
        items.sort(key=lambda x: len(x[1]["ids"]))
        for b in range(0, len(items), a.batch):
            batch = items[b:b + a.batch]
            t0 = time.time()
            torch.cuda.reset_peak_memory_stats()
            _, gens = split_run(model, tok, [t["ids"] for _, t in batch], pp, pd, "last", a.cap, 1000 + rep)
            dt = time.time() - t0
            with open(a.out + "/" + os.path.basename(path), "a") as fh:
                for (k2, t), g in zip(batch, gens):
                    r = t["r"]
                    o, raw = outcome(tok, r["dataset"], r["gold"], g, a.cap)
                    fh.write(json.dumps(dict(model="tml", dataset=r["dataset"], qid=r["qid"], arm=arm, p_prompt=pp,
                                             p_decode=pd, policy="last" if arm == "SD" else "exact", replicate=rep,
                                             seed=1000 + rep, cap=a.cap, **o, d1_pilot=r["d1_pilot"],
                                             previously_studied=r["previously_studied"], level=r["level"],
                                             batch_sec=round(dt, 1), batch_n=len(batch),
                                             peak_mem_gb=round(torch.cuda.max_memory_allocated() / 2 ** 30, 1),
                                             key2=k2, raw=raw), ensure_ascii=False) + "\n")
            print(f"[d1v2] {arm} rep{rep} batch {b // a.batch} n={len(batch)} {dt / 60:.1f}m "
                  f"peak={torch.cuda.max_memory_allocated() / 2 ** 30:.0f}GB", flush=True)
    print(f"[d1v2] done gpu_hours={(time.time() - t_all) / 3600:.2f}", flush=True)


if __name__ == "__main__":
    main()
