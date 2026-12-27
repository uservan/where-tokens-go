"""Phase G §G3 probability changes at omitted vs retained steps (local HF, exact full-vocabulary distributions).

Per main pair (g3_align.py): at most one omitted step (label omitted / omitted_verbal) and one retained matched step
(retained / paraphrased / merged / reordered with the same role, nearest relative position), chosen by fixed hash.
Source = identical token ids: prompt (native template) + the S reasoning text re-encoded once (offset mapping gives
the step boundaries); the same ids are read at depth S and D with fresh computation (no cache). Sites per step: start,
middle, last token and the first following token; plus two matched random interior sites (outside both steps) per
question. For retained steps the aligned D paragraph is also scored on the D source (start/middle/last/following).
Per site and depth: next-token distribution predicting the site token, reduced in FP32: JS divergence (nats) between
depths, entropy, observed-token log-prob, top-1 flip, mass on the reasoning delimiter. Sources longer than 6,000 tokens up to the last site are read with chunked prefill (4,096-token chunks, KV cache
within one depth only; equivalence to the full pass is self-checked and logged); over 32,000 tokens are skipped. Same-depth repeat noise: every 20th question is re-read at S.
Forced answer margins at the same cuts are scored on the serving backend (g34_forced.py).
  bash script/run_local.sh G g3s_tml 'g3_score.py --model tml --shard 0 --nshard 2'
"""
import argparse
import json
import os
import time

import torch

from c_run import sha
from loops import load, load_tokenizer, set_loops

OUT = "outputs/phase_g/g3"
DEEP = {"tml": 5, "dory": 4}
END = {"tml": "<|end_message|>", "dory": "</think>"}
MAXLEN = {"tml": 32000, "dory": 32000}
CHUNK, FULL_MAX = 4096, 6000  # longer sources: chunked prefill with a within-depth KV cache (exact, same depth)
RET = ("retained", "paraphrased", "merged", "reordered")


def pick_steps(r):
    steps = r["steps"]
    n = max(1, len(steps))
    om = [s for s in steps if s["label"] in ("omitted", "omitted_verbal")]
    if not om:
        return None, None
    o = min(om, key=lambda s: sha(["g3o", r["qid"], s["k"]]))
    ret = [s for s in steps if s["label"] in RET and s["role"] == o["role"]]
    if not ret:
        return o, None
    t = min(ret, key=lambda s: (abs(s["k"] / n - o["k"] / n), sha(["g3r", r["qid"], s["k"]])))
    return o, t


def sites_for(offs, a, b):
    """token indices (within the reasoning tokens) of start/middle/last/following for char span [a, b)."""
    idx = [i for i, (x, y) in enumerate(offs) if y > a and x < b]
    if not idx:
        return None
    s, e = idx[0], idx[-1]
    return {"start": s, "middle": (s + e) // 2, "last": e, "following": e + 1}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--nshard", type=int, default=1)
    a = ap.parse_args()
    m, D = a.model, DEEP[a.model]
    tok = load_tokenizer(m)
    end_id = tok(END[m], add_special_tokens=False)["input_ids"][0]
    model = load(m, 1)
    pairs = []
    for which in ("g0", "g1"):
        fn = f"{OUT}/pairs_{which}.jsonl"
        if os.path.exists(fn):
            pairs += [r for r in map(json.loads, open(fn)) if r["model"] == m and r["kind"] == "main"]
    pairs = [r for r in pairs if int(sha(["g3s", r["qid"]])[:8], 16) % a.nshard == a.shard]
    path = f"{OUT}/sites_{m}.s{a.shard}of{a.nshard}.jsonl"
    done = set()  # rows skipped as too long by an earlier run are redone (stats keep the last row per question)
    if os.path.exists(path):
        for x in map(json.loads, open(path)):
            if "too_long" not in x.get("sources", {}).values():
                done.add(x["qid"])
    qtext = {}
    if any(r["which"] == "g0" for r in pairs):
        from data import load_questions
        for ds in {r["dataset"] for r in pairs if r["which"] == "g0"}:
            for q in load_questions(ds, 12100 if ds == "mmlupro" else 10 ** 6):
                qtext[q["qid"]] = q["prompt_text"]
    for q in map(json.loads, open("outputs/phase_g/manifest/g1_questions.jsonl")):
        qtext[q["qid"]] = q["prompt_text"]
    t0 = time.time()
    n = skipped = 0

    def read(ids, pos, depth, force_chunk=False):
        set_loops(model.config, m, depth)
        want = [p - 1 for p in pos]
        with torch.no_grad():
            if len(ids) <= FULL_MAX and not force_chunk:
                lg = model(torch.tensor([ids], device="cuda"), use_cache=False,
                           logits_to_keep=torch.tensor(want, device="cuda")).logits[0].float()
                return torch.log_softmax(lg, -1)
            cache, got = None, {}
            for s0 in range(0, len(ids), CHUNK):
                e0 = min(len(ids), s0 + CHUNK)
                idx = [w for w in want if s0 <= w < e0]
                keep = torch.tensor([w - s0 for w in idx] or [e0 - s0 - 1], device="cuda")
                out = model(torch.tensor([ids[s0:e0]], device="cuda"), cache=cache, use_cache=True, logits_to_keep=keep)
                cache = getattr(out, "cache", None) or out.past_key_values
                for j, w in enumerate(idx):
                    got[w] = out.logits[0, j].float()
            del cache
            return torch.log_softmax(torch.stack([got[w] for w in want]), -1)

    chk = {"done": False}

    def metrics(lS, lD, tok_ids):
        pS, pD = lS.exp(), lD.exp()
        M = 0.5 * (pS + pD)
        lM = torch.log(M.clamp_min(1e-45))
        js = 0.5 * (pS * (lS - lM)).sum(-1) + 0.5 * (pD * (lD - lM)).sum(-1)
        ent = lambda p, l: -(p * l).sum(-1)
        t = torch.tensor(tok_ids, device=lS.device)
        return dict(js=js.tolist(), ent_S=ent(pS, lS).tolist(), ent_D=ent(pD, lD).tolist(),
                    lp_S=lS.gather(1, t[:, None])[:, 0].tolist(), lp_D=lD.gather(1, t[:, None])[:, 0].tolist(),
                    flip=(lS.argmax(-1) != lD.argmax(-1)).tolist(), close_S=pS[:, end_id].tolist(), close_D=pD[:, end_id].tolist(),
                    norm_err=max(float((pS.sum(-1) - 1).abs().max()), float((pD.sum(-1) - 1).abs().max())))

    for r in pairs:
        if r["qid"] in done:
            continue
        o, t = pick_steps(r)
        if o is None:
            rec = dict(qid=r["qid"], which=r["which"], dataset=r["dataset"], split=r["split"], status="no_omitted_step")
            with open(path, "a") as fh:
                fh.write(json.dumps(rec) + "\n")
            continue
        p_ids = tok(tok.apply_chat_template([{"role": "user", "content": qtext[r["qid"]]}], tokenize=False,
                                            add_generation_prompt=True), add_special_tokens=False)["input_ids"]
        rec = dict(qid=r["qid"], which=r["which"], dataset=r["dataset"], split=r["split"], status="ok", sources={})
        for src, text, spans in (("S", r["s_reason"], [("omitted", o["a"], o["b"], o)] + ([("retained", t["a"], t["b"], t)] if t else [])),
                                 ("D", r["d_reason"], [])):
            if src == "D":
                if not t or t["d_loc"] is None:
                    continue
                from g3_align import segments
                Dseg = segments(text)
                if t["d_loc"] >= len(Dseg):
                    continue
                spans = [("retained", Dseg[t["d_loc"]][0], Dseg[t["d_loc"]][1], t)]
            enc = tok(text, add_special_tokens=False, return_offsets_mapping=True)
            r_ids, offs = enc["input_ids"], enc["offset_mapping"]
            sites = []
            for kind, sa, sb, st_ in spans:
                sf = sites_for(offs, sa, sb)
                if sf:
                    for nm, i in sf.items():
                        if i < len(r_ids):
                            sites.append((kind, nm, i))
            if src == "S":
                inside = {i for k_, nm, i in sites}
                lo_, hi_ = min(inside) if inside else 0, len(r_ids)
                cand = [i for i in range(1, len(r_ids)) if i not in inside]
                for j in range(2):
                    if cand:
                        i = cand[int(sha(["g3rand", r["qid"], j])[:8], 16) % len(cand)]
                        sites.append(("random", f"rand{j}", i))
            if not sites:
                continue
            last = max(i for _, _, i in sites)
            ids = p_ids + r_ids[:last + 1]
            if len(ids) > MAXLEN[m]:
                rec["sources"][src] = "too_long"
                skipped += 1
                continue
            pos = [len(p_ids) + i for _, _, i in sites]
            lS, lD = read(ids, pos, 1), read(ids, pos, D)
            if not chk["done"] and 4500 < len(ids) <= FULL_MAX:  # chunked-prefill equivalence self-check (logged)
                for dd, ref in ((1, lS), (D, lD)):
                    rec.setdefault("chunk_check", {})[dd] = float((read(ids, pos, dd, force_chunk=True) - ref).abs().max())
                print(f"[g3s {m}] chunked vs full max|dlogp| {rec['chunk_check']}", flush=True)
                chk["done"] = True
            mt = metrics(lS, lD, [ids[p] for p in pos])
            if n % 20 == 0 and src == "S":
                lS2 = read(ids, pos, 1)
                mt["repeat_noise_maxabs"] = float((lS2 - lS).abs().max())
            mt["sites"] = [dict(kind=k_, name=nm, rel=i / max(1, len(r_ids))) for k_, nm, i in sites]
            mt["n_tokens"] = len(ids)
            rec["sources"][src] = mt
        rec["omitted"] = dict(k=o["k"], role=o["role"], label=o["label"], verified=bool(o.get("ver_eqs")))
        rec["retained"] = None if t is None else dict(k=t["k"], role=t["role"], label=t["label"])
        with open(path, "a") as fh:
            fh.write(json.dumps(rec) + "\n")
        n += 1
        if n % 50 == 0:
            print(f"[g3s {m} {a.shard}/{a.nshard}] {n} questions skipped_long={skipped} {(time.time() - t0) / 60:.1f}m", flush=True)
    print(f"[g3s {m}] done {n} skipped_long={skipped} gpu_hours={(time.time() - t0) / 3600:.2f}", flush=True)


if __name__ == "__main__":
    main()
