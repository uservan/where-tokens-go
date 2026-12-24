"""Teacher-forced check: per-token log-prob of a fixed continuation under
(a) bs=1 unpadded SDPA [reference], (b) batched left-padded SDPA, (c) batched left-padded FA3.
Reports mean |delta logprob| and argmax agreement vs reference. Usage: MODEL PASSES IMPL"""
import sys
import torch
from transformers import AutoConfig
from data import load_questions
from loops import MODELS, load_tokenizer, set_loops

key, n, impl = sys.argv[1], int(sys.argv[2]), sys.argv[3]
spec = MODELS[key]
tok = load_tokenizer(key)
qs = load_questions("math500", 8)
cfg = AutoConfig.from_pretrained(spec["repo"], trust_remote_code=True)
set_loops(cfg, key, n)

def mk(impl):
    return spec["auto"].from_pretrained(spec["repo"], config=cfg, dtype=torch.bfloat16, device_map="cuda",
                                        trust_remote_code=True, attn_implementation=impl).eval()

ref_model = mk("sdpa")
seqs = []
with torch.no_grad():
    for q in qs:  # reference continuation: bs=1 greedy, 128 tokens
        p = tok.apply_chat_template([{"role": "user", "content": q["prompt_text"]}], tokenize=False, add_generation_prompt=True)
        ids = tok(p, return_tensors="pt", add_special_tokens=False).input_ids.cuda()
        out = ref_model.generate(ids, max_new_tokens=128, min_new_tokens=128, do_sample=False, pad_token_id=tok.pad_token_id)
        seqs.append((ids.shape[1], out[0]))

def logprobs(model, batched):
    res = []
    if not batched:
        for plen, s in seqs:
            lp = torch.log_softmax(model(s[None]).logits[0, plen - 1:-1].float(), -1)
            res.append(lp)
        return res
    L = max(len(s) for _, s in seqs)
    ids = torch.full((len(seqs), L), tok.pad_token_id, device="cuda")
    att = torch.zeros_like(ids)
    for i, (_, s) in enumerate(seqs):
        ids[i, L - len(s):] = s; att[i, L - len(s):] = 1
    logits = model(input_ids=ids, attention_mask=att).logits
    for i, (plen, s) in enumerate(seqs):
        off = L - len(s)
        res.append(torch.log_softmax(logits[i, off + plen - 1:-1].float(), -1))
    return res

with torch.no_grad():
    ref = logprobs(ref_model, False)
    for name, model, batched in [("sdpa-batched", ref_model, True)]:
        got = logprobs(model, batched)
        d = torch.cat([(a - b).abs().max(-1).values for a, b in zip(ref, got)])
        agree = torch.cat([(a.argmax(-1) == b.argmax(-1)).float() for a, b in zip(ref, got)])
        print(f"{key} p={n} {name:28s} max|dlogp| mean {d.mean():.4f} p99 {d.quantile(.99):.4f}  argmax agree {agree.mean():.4f}", flush=True)
    del ref_model; torch.cuda.empty_cache()
    m2 = mk(impl)
    for name, batched in [(impl + "-bs1", False), (impl + "-batched", True)]:
        got = logprobs(m2, batched)
        d = torch.cat([(a - b).abs().max(-1).values for a, b in zip(ref, got)])
        agree = torch.cat([(a.argmax(-1) == b.argmax(-1)).float() for a, b in zip(ref, got)])
        print(f"{key} p={n} {name:28s} max|dlogp| mean {d.mean():.4f} p99 {d.quantile(.99):.4f}  argmax agree {agree.mean():.4f}", flush=True)
