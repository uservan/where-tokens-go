"""Phase D1: separate prompt depth from generation depth in TML (HF forward path, per-pass KV).

TML (Inkling2Loop): prelude layers 0-5, loop core 6-17 run `loop_num_passes` times, coda 18-23. Each extra
pass keeps its own copy of the core cache layers (KV + short-convolution history), appended after the 24
base layers; pass j>1 restarts from the prelude output and receives messages from pass j-1.
Split: the prompt WITHOUT its final assistant-cue token is prefilled at P_prompt; the cue token and all
generated tokens run at P_decode, so the first generated-token distribution is a decode-side quantity.
State inventory for the two mixed arms:
  DS (D, 1): decode uses only base layers. Prelude and pass-1 core states of the prompt are identical to SS
             (pass 1 never sees later passes); coda states come from depth-D processing. Exact, nothing synthesized.
  SD (1, D): passes 2..D have no prompt states. Policy A "last" = copy pass-1 core states (what the HF code does
             itself when the cache has 24 layers); policy B "novalue" = same copies with values and conv
             history zeroed (deep passes receive no prompt content; a lower-bound sensitivity). Both synthesized.
Validation (--validate): for 5 short TML prompts, SS and DD via the split path vs ordinary full-depth execution:
identical first-token logits (max abs diff), identical greedy 32-token rollouts, and per-step executed passes
(forward-hook count on core layer 6) equal to the requested depths.
Pilot (--pilot): 20 MATH-500 questions (v3 frame order, not in C pilots / D2 pilot) x 4 arms x 2 paired seeds.

  python src/d1_hf.py --validate --out outputs/phase_d/d1
  python src/d1_hf.py --pilot --policy last --out outputs/phase_d/d1
"""
import argparse
import copy
import json
import os
import time

import torch

from analyze import grade, last_boxed, split_trace
from loops import MODELS, load, load_tokenizer

D = 5
LOOP0, LOOP1, NL = 6, 18, 24


def set_depth(model, n):
    for mod in model.modules():
        c = getattr(mod, "config", None)
        if c is not None and hasattr(c, "loop_num_passes"):
            c.loop_num_passes = n
        if c is not None and hasattr(c, "text_config"):
            c.text_config.loop_num_passes = n


class PassCounter:
    def __init__(self, model):
        self.n = 0
        core = [m for m in model.modules() if type(m).__name__.endswith("LoopDecoderLayer")]
        self.h = core[0].register_forward_hook(self.hook)

    def hook(self, *_):
        self.n += 1


def extend_cache(cache, n_pass, policy):
    """Synthesize missing core-pass states after a 1-pass prompt prefill."""
    assert len(cache.layers) == NL
    base = cache.layers[LOOP0:LOOP1]
    for _ in range(n_pass - 1):
        for L in base:
            c = copy.deepcopy(L)
            if policy == "novalue":
                if getattr(c, "values", None) is not None:
                    c.values.zero_()
                for k, v in (getattr(c, "conv_states", None) or {}).items():
                    if v is not None:
                        v.zero_()
            cache.layers.append(c)


@torch.no_grad()
def split_run(model, tok, prompts, p_prompt, p_dec, policy, max_new, seed, greedy=False):
    """prompts: list of token-id lists (each ends with the assistant cue). Returns (first logits, out ids)."""
    pad = tok.pad_token_id
    L = max(len(p) for p in prompts)
    ids = torch.tensor([[pad] * (L - len(p)) + p for p in prompts], device="cuda")
    mask = torch.tensor([[0] * (L - len(p)) + [1] * len(p) for p in prompts], device="cuda")
    set_depth(model, p_prompt)
    out = model(input_ids=ids[:, :-1], attention_mask=mask[:, :-1], use_cache=True, logits_to_keep=1)
    cache = out.past_key_values if hasattr(out, "past_key_values") else out.cache
    if p_dec > p_prompt:
        extend_cache(cache, p_dec, policy)
    set_depth(model, p_dec)
    first = model(input_ids=ids[:, -1:], attention_mask=mask, cache=copy.deepcopy(cache), use_cache=True).logits[:, -1].float()
    torch.manual_seed(seed)
    gen = model.generate(input_ids=ids, attention_mask=mask, past_key_values=cache, max_new_tokens=max_new,
                         do_sample=not greedy, temperature=0.6 if not greedy else None, top_p=0.95 if not greedy else None,
                         top_k=None, pad_token_id=pad)
    return first, [g[L:].tolist() for g in gen]


@torch.no_grad()
def full_run(model, tok, prompts, depth, max_new):
    pad = tok.pad_token_id
    L = max(len(p) for p in prompts)
    ids = torch.tensor([[pad] * (L - len(p)) + p for p in prompts], device="cuda")
    mask = torch.tensor([[0] * (L - len(p)) + [1] * len(p) for p in prompts], device="cuda")
    set_depth(model, depth)
    first = model(input_ids=ids, attention_mask=mask, logits_to_keep=1).logits[:, -1].float()
    gen = model.generate(input_ids=ids, attention_mask=mask, max_new_tokens=max_new, do_sample=False, pad_token_id=pad,
                         temperature=None, top_p=None, top_k=None)
    return first, [g[L:].tolist() for g in gen]


def chat_ids(tok, text):
    """Prompt ids incl. the assistant opener used everywhere else (C, D2); its last token is the split cue."""
    s = tok.apply_chat_template([{"role": "user", "content": text}], tokenize=False, add_generation_prompt=True)
    return tok(s + "<|message_model|><|content_thinking|>", add_special_tokens=False)["input_ids"]


def strip_pad(ids, tok):
    eos = {tok.eos_token_id, tok.pad_token_id}
    out = []
    for t in ids:
        out.append(t)
        if t in eos:
            break
    return out


@torch.no_grad()
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--validate", action="store_true")
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--policy", default="last", choices=["last", "novalue"])
    ap.add_argument("--nq", type=int, default=20)
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--max-new", type=int, default=16384)
    ap.add_argument("--batch", type=int, default=20)
    ap.add_argument("--arms", default="SS,DS,SD,DD", help="subset of arms; non-default writes d1_{policy}_{arms}.jsonl")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    tok = load_tokenizer("tml")
    model = load("tml", D, attn="eager")  # Inkling2Loop supports neither flash-attn nor SDPA in HF
    cnt = PassCounter(model)
    from data import load_questions
    if a.validate:
        texts = ["What is 7 times 8?", "Name the capital of France.", "Compute 12 + 30.",
                 "Is 17 a prime number? Answer yes or no.", "What is the derivative of x^2?"]
        prompts = [chat_ids(tok, t) for t in texts]
        rep = {"prompts": len(prompts), "split_token": tok.convert_ids_to_tokens(prompts[0][-1:])[0], "checks": []}
        for dep in (1, D):
            f_full, g_full = full_run(model, tok, prompts, dep, 32)
            for pol in (["last"] if dep == 1 else ["last"]):
                cnt.n = 0
                f_split, g_split = split_run(model, tok, prompts, dep, dep, pol, 32, 0, greedy=True)
                same = [strip_pad(x, tok) == strip_pad(y, tok) for x, y in zip(g_full, g_split)]
                rep["checks"].append(dict(arm=f"{'S' if dep == 1 else 'D'}{'S' if dep == 1 else 'D'}", depth=dep,
                                          max_abs_first_logit_diff=float((f_full - f_split).abs().max()),
                                          argmax_equal=bool((f_full.argmax(-1) == f_split.argmax(-1)).all()),
                                          greedy32_identical=f"{sum(same)}/{len(same)}"))
        # executed passes per step for each arm (batch of one prompt, prefill + 1 cue step + 4 generated)
        for pp, pd in ((1, 1), (D, 1), (1, D), (D, D)):
            cnt.n = 0
            set_depth(model, pp)
            ids = torch.tensor([prompts[0]], device="cuda")
            out = model(input_ids=ids[:, :-1], use_cache=True)
            cache = out.past_key_values if hasattr(out, "past_key_values") else out.cache
            n_pre = cnt.n
            if pd > pp:
                extend_cache(cache, pd, "last")
            set_depth(model, pd)
            cnt.n = 0
            model(input_ids=ids[:, -1:], cache=cache, use_cache=True)
            rep["checks"].append(dict(arm=f"{'S' if pp == 1 else 'D'}{'S' if pd == 1 else 'D'}", prefill_core_calls=n_pre,
                                      decode_core_calls_per_step=cnt.n, cache_layers=len(cache.layers)))
        # mixed arms differ from both pure arms on the first token (sanity: the split is not a no-op)
        f = {}
        for pp, pd, pol in ((1, 1, "last"), (D, 1, "last"), (1, D, "last"), (1, D, "novalue"), (D, D, "last")):
            f[(pp, pd, pol)], _ = split_run(model, tok, prompts, pp, pd, pol, 1, 0, greedy=True)
        lp = {k: torch.log_softmax(v, -1) for k, v in f.items()}
        kl = lambda x, y: float((lp[x].exp() * (lp[x] - lp[y])).sum(-1).mean())
        rep["first_token_kl"] = {"DS||SS": kl((D, 1, "last"), (1, 1, "last")), "DS||DD": kl((D, 1, "last"), (D, D, "last")),
                                 "SD_last||SS": kl((1, D, "last"), (1, 1, "last")), "SD_last||DD": kl((1, D, "last"), (D, D, "last")),
                                 "SD_novalue||SD_last": kl((1, D, "novalue"), (1, D, "last"))}
        json.dump(rep, open(f"{a.out}/validation.json", "w"), indent=1)
        print(json.dumps(rep, indent=1))
        return
    # pilot
    qs = [json.loads(l) for l in open("outputs/prob_v3/frame_tml_questions.jsonl")]
    qs = sorted((q for q in qs if q["dataset"] == "math500" and not q["c3_old"]), key=lambda q: q["rank"])
    qs = qs[50:50 + a.nq]  # disjoint from the D2 MATH questions (first 50 in frame order)
    text = {q["qid"]: q for q in load_questions("math500", 10 ** 6)}
    tag = "" if a.arms == "SS,DS,SD,DD" else "_" + a.arms.replace(",", "")
    path = f"{a.out}/d1_{a.policy}{tag}.jsonl"
    done = {(r["qid"], r["arm"], r["replicate"]) for r in map(json.loads, open(path))} if os.path.exists(path) else set()
    arms = {"SS": (1, 1), "DS": (D, 1), "SD": (1, D), "DD": (D, D)}
    for arm, (pp, pd) in arms.items():
        if (a.policy == "novalue" and arm != "SD") or arm not in a.arms.split(","):
            continue
        for rep in range(a.seeds):
            todo = [q for q in qs if (q["qid"], arm, rep) not in done]
            for b in range(0, len(todo), a.batch):
                batch = todo[b:b + a.batch]
                prompts = [chat_ids(tok, text[q["qid"]]["prompt_text"]) for q in batch]
                t0 = time.time()
                _, gens = split_run(model, tok, prompts, pp, pd, a.policy, a.max_new, 1000 + rep)
                dt = time.time() - t0
                with open(path, "a") as fh:
                    for q, g in zip(batch, gens):
                        g = strip_pad(g, tok)
                        raw = tok.decode(g, skip_special_tokens=False)
                        reasoning, final, ok = split_trace("tml", "<|message_model|><|content_thinking|>" + raw)
                        pred = last_boxed(final) if ok else None
                        fh.write(json.dumps(dict(model="tml", dataset="math500", qid=q["qid"], arm=arm, p_prompt=pp,
                                                 p_decode=pd, policy=a.policy if arm == "SD" else "exact", replicate=rep,
                                                 seed=1000 + rep, n_gen=len(g), ended=ok,
                                                 n_reason=len(tok(reasoning, add_special_tokens=False)["input_ids"]),
                                                 truncated=len(g) >= a.max_new, pred=pred,
                                                 correct=bool(grade("math500", pred, q["gold"])), batch_sec=dt)) + "\n")
                print(f"[d1 {a.policy}] {arm} rep{rep} batch {b // a.batch} {dt / 60:.1f}m", flush=True)


if __name__ == "__main__":
    main()
