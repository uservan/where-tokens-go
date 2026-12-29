"""Phase I §I1: ByteDance/Ouro-2.6B-Thinking (official checkpoint + remote code, pinned revision) in envs/ouro.

Run with the separate environment (transformers 4.54.1, the version the model card requires):
  /scratch/pioneer/jobs/wxy320/envs/ouro/bin/python src/ouro_hf.py --task validate --gpu 0
config.total_ut_steps is set BEFORE model construction (1/2/3/4). The official forward runs every UT step for every
token and writes total_ut_steps x 48 KV entries; with the shipped early_exit_threshold = 1.0 the logits come from the
first step whose cumulative exit probability reaches 1.0 (normally the last). We never change that logic: our fast
path only replaces the growing (concatenating) cache by a preallocated one with identical layout and contents, and
adds a batched sampler with one torch.Generator per sequence. Tasks:
  validate  per depth: counted decoder-layer calls in prefill and decode (= 48 x depth), cache entries, early-exit step
            distribution, cache vs uncached option log-probs; at native depth 4 additionally greedy next-token agreement
            (teacher forced on the official model.generate output) and option log-prob error vs the official uncached
            forward on 100 dev prefixes. -> results/phase_i/i1/validation.json (gate: >= 99% and median |err| <= .02)
  gen       natural generation (T .6, top-p .95, seeds 9101-9103 keyed by base question) --set syn|nat|logic --depth D
  read      I3 label scoring / I5 forced answers on the logic subset at the validated extremes (fresh forward per prefix)
"""
import argparse
import json
import math
import os
import sys
import time

import torch

sys.path.insert(0, os.path.dirname(__file__))
from i_common import CFG, GEN, LET, MAN, RES, gen_seed, h256, key, load_jsonl  # noqa: E402

REPO, REVISION = "ByteDance/Ouro-2.6B-Thinking", "f1edd81e7ac41355db670500ceaf204e0f73af68"
NL = 48
DEV = os.environ.get("OURO_DEV", "cuda")
BYTES_PER_TOKEN_STEP = NL * 2 * 16 * 128 * 2  # 48 layers x (k, v) x 16 heads x 128 dims x bf16


def load(depth, attn="sdpa", dtype=torch.bfloat16):
    from transformers import AutoConfig, AutoModelForCausalLM, AutoTokenizer
    cfg = AutoConfig.from_pretrained(REPO, revision=REVISION, trust_remote_code=True)
    cfg.total_ut_steps = depth  # before construction (OuroModel reads it in __init__)
    model = AutoModelForCausalLM.from_pretrained(REPO, revision=REVISION, config=cfg, torch_dtype=dtype,
                                                 trust_remote_code=True, attn_implementation=attn).to(DEV).eval()
    assert model.model.total_ut_steps == depth
    tok = AutoTokenizer.from_pretrained(REPO, revision=REVISION)
    return model, tok


def static_cache_cls(model):
    UTC = sys.modules[type(model).__module__].UniversalTransformerCache

    class StaticUTCache(UTC):
        """Preallocated buffers, same index layout (ut * 48 + layer) as the official cache."""

        def __init__(self, n, B, maxlen, device):
            super().__init__(max_cache_size=n)
            self.k = torch.zeros(n, B, 16, maxlen, 128, dtype=torch.bfloat16, device=device)
            self.v = torch.zeros_like(self.k)
            self.len = 0
            self.n = n
            self.touched = set()

        def update(self, key_states, value_states, layer_idx, cache_kwargs=None):
            q = key_states.shape[2]
            s = self.len
            self.k[layer_idx, :, :, s:s + q] = key_states
            self.v[layer_idx, :, :, s:s + q] = value_states
            self.touched.add(layer_idx)
            if layer_idx == self.n - 1:
                self.len = s + q
            return self.k[layer_idx, :, :, :s + q], self.v[layer_idx, :, :, :s + q]

        def get_seq_length(self, layer_idx=0):
            return self.len

        def get_mask_sizes(self, cache_position, layer_idx=0):
            return self.len + cache_position.shape[0], 0
    return StaticUTCache


class Counter:
    """Counts decoder-layer calls and records early-exit gate outputs per forward."""

    def __init__(self, model):
        self.calls, self.gates = 0, []
        for l in model.model.layers:
            l.register_forward_hook(lambda *_: self.inc())
        model.model.early_exit_gate.register_forward_hook(lambda m, i, o: self.gates.append(o[:, -1, 0].float().detach()))

    def inc(self):
        self.calls += 1

    def reset(self):
        self.calls, self.gates = 0, []

    def exit_step(self):
        """Official rule (threshold 1.0) on the last position, recomputed in the gate dtype path (bf16 -> fp32 here)."""
        if not self.gates:
            return None
        rem = torch.ones_like(self.gates[0])
        pdf = []
        for i, g in enumerate(self.gates):
            lam = torch.sigmoid(g)
            pdf.append(lam * rem if i < len(self.gates) - 1 else rem)
            rem = rem * (1 - lam)
        cum = torch.cumsum(torch.stack(pdf, -1), -1)
        hit = cum >= 1.0
        st = torch.argmax(hit.float(), -1)
        st[~hit.any(-1)] = len(self.gates) - 1
        return st.tolist()


@torch.no_grad()
def decode(model, depth, prompts, max_new, seeds=None, greedy=False, temperature=0.6, top_p=0.95, eos=(), force=None,
           counter=None, gens=None, prefill_chunk=4096):
    """Batched generation with a preallocated cache. prompts: list of id lists (left-padded internally).
    force: optional list of id lists to teacher-force (returns argmax per step). -> (out_ids, finish, argmaxes)"""
    B = len(prompts)
    L = max(map(len, prompts))
    dev = DEV
    pad = 0
    ids = torch.full((B, L), pad, dtype=torch.long, device=dev)
    mask = torch.zeros((B, L), dtype=torch.long, device=dev)
    for i, p in enumerate(prompts):
        ids[i, L - len(p):] = torch.tensor(p, device=dev)
        mask[i, L - len(p):] = 1
    steps = max_new if force is None else max(map(len, force))
    cache = static_cache_cls(model)(NL * depth, B, L + steps + 1, dev)
    pos = (mask.cumsum(-1) - 1).clamp(min=0)
    if gens is None:
        gens = [torch.Generator(device=dev).manual_seed(int(s)) for s in (seeds or [0] * B)]
    out = [[] for _ in range(B)]
    fin = [None] * B
    am = [[] for _ in range(B)]
    # chunked prefill of all but the last prompt position (bounds activation memory for long re-prefills)
    if L > prefill_chunk:
        for c0 in range(0, L - 1, prefill_chunk):
            c1 = min(c0 + prefill_chunk, L - 1)
            model(input_ids=ids[:, c0:c1], attention_mask=mask[:, :c1], position_ids=pos[:, c0:c1], past_key_values=cache,
                  use_cache=True, cache_position=torch.arange(c0, c1, device=dev), logits_to_keep=1)
        cur, cur_pos = ids[:, L - 1:], pos[:, L - 1:]
    else:
        cur, cur_pos = ids, pos
    for t in range(steps):
        cp = torch.arange(cache.len, cache.len + cur.shape[1], device=dev)
        o = model(input_ids=cur, attention_mask=mask[:, :cache.len + cur.shape[1]], position_ids=cur_pos, past_key_values=cache,
                  use_cache=True, cache_position=cp, logits_to_keep=1)
        lg = o.logits[:, -1].float()
        a = lg.argmax(-1)
        if force is None and not greedy:
            pr = torch.softmax(lg / temperature, -1)
            sp, si = torch.sort(pr, descending=True, dim=-1)
            sp = sp * ((sp.cumsum(-1) - sp) < top_p)
            sp = sp / sp.sum(-1, keepdim=True)
            pick = torch.stack([si[i, torch.multinomial(sp[i], 1, generator=gens[i])[0]] for i in range(B)])
            samp = pick.tolist()
        a = a.tolist()
        nxt = []
        for i in range(B):
            am[i].append(a[i])
            if force is not None:
                nxt.append(force[i][t] if t < len(force[i]) else pad)
                continue
            if fin[i] is not None:
                nxt.append(pad)
                continue
            x = a[i] if greedy else samp[i]
            out[i].append(x)
            if x in eos:
                fin[i] = "stop"
            nxt.append(x)
        if force is None and all(f is not None for f in fin):
            break
        cur = torch.tensor(nxt, device=dev)[:, None]
        mask = torch.cat([mask, torch.ones((B, 1), dtype=torch.long, device=dev)], 1)
        cur_pos = cur_pos[:, -1:] + 1
    fin = [f or "length" for f in fin]
    return out, fin, am


@torch.no_grad()
def decode_pool(model, depth, prompts, seeds, cap, eos, kv_bytes, bmax=48, chunk=2048, log=None):
    """Memory-bounded continuous batching for long sampled generations. Jobs advance in rounds of at most `chunk` new
    tokens; each round re-prefills prompt + tokens generated so far (recompute preemption, as in vLLM) into a cache sized
    to the batch's actual length, so batch size follows real lengths instead of the cap. Each job keeps its own seeded
    torch.Generator across rounds. Yields (index, out_ids, finish) as jobs finish."""
    n = len(prompts)
    gens = [torch.Generator(device=DEV).manual_seed(int(s)) for s in seeds]
    gen_ids = [[] for _ in range(n)]
    active = list(range(n))
    while active:
        active.sort(key=lambda i: len(prompts[i]) + len(gen_ids[i]))  # group similar lengths (less padding)
        batch = []
        for i in active:
            Lb = max([len(prompts[j]) + len(gen_ids[j]) for j in batch + [i]])
            step = min(chunk, cap - len(gen_ids[i]))
            if batch and (len(batch) + 1) * (Lb + chunk + 1) * BYTES_PER_TOKEN_STEP * depth > kv_bytes or len(batch) >= bmax:
                break
            batch.append(i)
        steps = min(chunk, max(cap - len(gen_ids[i]) for i in batch))
        t0 = time.time()
        o, f, _ = decode(model, depth, [prompts[i] + gen_ids[i] for i in batch], steps, eos=eos, gens=[gens[i] for i in batch])
        dt = time.time() - t0
        ntok = 0
        for i, oi, fi in zip(batch, o, f):
            room = cap - len(gen_ids[i])
            oi = oi[:room]
            ntok += len(oi)
            gen_ids[i] += oi
            if fi == "stop" and oi and oi[-1] in eos:
                active.remove(i)
                yield i, gen_ids[i], "stop"
            elif len(gen_ids[i]) >= cap:
                active.remove(i)
                yield i, gen_ids[i], "length"
        if log:
            log(f"round B={len(batch)} maxlen={max(len(prompts[i]) + len(gen_ids[i]) for i in batch)} {dt:.0f}s "
                f"{ntok / max(dt, 1e-6):.0f} tok/s active={len(active)}")


@torch.no_grad()
def option_lps(model, prompt_ids, shared, rests, cached, depth):
    """Full label-sequence log-probs. cached=True: prefill prompt+shared once with the static cache, then each label;
    cached=False: one uncached full forward per label sequence (official path)."""
    out = []
    for r in rests:
        seq = prompt_ids + shared + r
        x = torch.tensor([seq], device=DEV)
        if cached:
            cache = static_cache_cls(model)(NL * depth, 1, len(seq) + 1, DEV)
            n0 = len(prompt_ids) + len(shared)
            lp = 0.0
            o = model(input_ids=x[:, :n0], past_key_values=cache, use_cache=True,
                      cache_position=torch.arange(0, n0, device=DEV), logits_to_keep=1)
            lgs = [o.logits[0, -1].float()]
            for i in range(len(r) - 1):
                o = model(input_ids=x[:, n0 + i:n0 + i + 1], past_key_values=cache, use_cache=True,
                          cache_position=torch.arange(n0 + i, n0 + i + 1, device=DEV), logits_to_keep=1)
                lgs.append(o.logits[0, -1].float())
            for lg, t in zip(lgs, r):
                lp += float(torch.log_softmax(lg, -1)[t])
        else:
            o = model(input_ids=x, use_cache=False)
            lg = torch.log_softmax(o.logits[0].float(), -1)
            n0 = len(prompt_ids) + len(shared)
            lp = sum(float(lg[n0 - 1 + i, t]) for i, t in enumerate(r))
        out.append(lp)
    return out


def label_split(tok, K, close="</think>", cue="\\boxed{"):
    encs = [tok(close + cue + L + "}", add_special_tokens=False)["input_ids"] for L in LET[:K]]
    n = 0
    while all(len(e) > n for e in encs) and len({e[n] for e in encs}) == 1:
        n += 1
    return encs[0][:n], [e[n:] for e in encs]


def prompt_ids(tok, text):
    return tok(tok.apply_chat_template([{"role": "user", "content": text}], tokenize=False, add_generation_prompt=True),
               add_special_tokens=False)["input_ids"]


def dev_prompts(n=100):
    Q = [q for q in map(json.loads, open(f"{MAN}/i8_questions.jsonl")) if q["order"] == "canonical" and q["split"] == "dev"]
    Q += [q for q in map(json.loads, open(f"{MAN}/panel.jsonl")) if q["split"] == "dev"]
    Q.sort(key=lambda q: h256("ouro_val", q["qid"]))
    return Q[:n]


@torch.no_grad()
def official_cache_lps(model, prompt_ids, shared, rests):
    """Label-sequence log-probs through the unmodified official cache (UniversalTransformerCache, incremental)."""
    out = []
    for r in rests:
        seq = prompt_ids + shared + r
        x = torch.tensor([seq], device=DEV)
        n0 = len(prompt_ids) + len(shared)
        o = model(input_ids=x[:, :n0], use_cache=True, logits_to_keep=1)
        pkv, lgs = o.past_key_values, [o.logits[0, -1].float()]
        for i in range(len(r) - 1):
            o = model(input_ids=x[:, n0 + i:n0 + i + 1], past_key_values=pkv, use_cache=True, logits_to_keep=1)
            pkv = o.past_key_values
            lgs.append(o.logits[0, -1].float())
        out.append(sum(float(torch.log_softmax(lg, -1)[t]) for lg, t in zip(lgs, r)))
    return out


def revalidate(a, res, path):
    """v2: separate our static cache from the official cache, and both from the uncached official forward (the path
    every Ouro label readout uses). Prefixes = prompt + 48 greedy tokens from our batched decoder (100 at depth 4)."""
    Q = dev_prompts(100)
    for depth in [int(x) for x in a.depths.split(",")]:
        r = res.get(str(depth), {})
        if r.get("v2_complete"):
            continue
        model, tok = load(depth)
        think = tok("<think>\n", add_special_tokens=False)["input_ids"]
        n_val = 100 if depth == 4 else 30
        P = [prompt_ids(tok, q["prompt_text"]) + think for q in Q[:n_val]]
        gen = []
        for b in range(0, len(P), 10):
            o, _, _ = decode(model, depth, P[b:b + 10], 48, greedy=True)
            gen += o
        e_so, e_ou, e_su = [], [], []
        for p, o, q in zip(P, gen, Q):
            shared, rests = label_split(tok, q["n_options"])
            norm = lambda c: [x - math.log(sum(math.exp(y) for y in c)) for x in c]
            st = norm(option_lps(model, p + o, shared, rests, True, depth))
            un = norm(option_lps(model, p + o, shared, rests, False, depth))
            oc = norm(official_cache_lps(model, p + o, shared, rests))
            e_so += [abs(x - y) for x, y in zip(st, oc)]
            e_ou += [abs(x - y) for x, y in zip(oc, un)]
            e_su += [abs(x - y) for x, y in zip(st, un)]
        med = lambda e: sorted(e)[len(e) // 2]
        r.update(v2_static_vs_official_cache_median=med(e_so), v2_static_vs_official_cache_p95=sorted(e_so)[int(.95 * len(e_so))],
                 v2_official_cache_vs_uncached_median=med(e_ou), v2_static_vs_uncached_median=med(e_su),
                 v2_readout_path="uncached official forward (identical to official by construction)", v2_n=len(e_so))
        r["gate_pass_v1"] = r.get("gate_pass_v1", r.get("gate_pass"))
        r["gate_pass"] = bool(r["layer_calls_prefill"] == NL * depth == r["layer_calls_decode"] and r["cache_entries_written"] == NL * depth
                              and (depth != 4 or r["greedy_next_token_agreement"] >= .99)
                              and r["v2_static_vs_official_cache_median"] <= .02)
        r["gate_rule"] = ("v2: iteration counts; greedy agreement >= .99 vs official generate (depth 4); median |option log-prob| "
                          "error <= .02 between our cache and the official cache; readouts use the uncached official forward")
        r["v2_complete"] = True
        res[str(depth)] = r
        json.dump(res, open(path, "w"), indent=1)
        print(json.dumps({k: v for k, v in r.items() if k.startswith(("v2", "gate", "depth"))}), flush=True)
        del model
        torch.cuda.empty_cache()


def validate(a):
    os.makedirs(f"{RES}/i1", exist_ok=True)
    res = {}
    path = f"{RES}/i1/validation.json"
    if os.path.exists(path):
        res = json.load(open(path))
    if a.revalidate:
        return revalidate(a, res, path)
    Q = dev_prompts(100)
    for depth in [int(x) for x in a.depths.split(",")]:
        if str(depth) in res and res[str(depth)].get("complete"):
            continue
        model, tok = load(depth)
        cnt = Counter(model)
        think = tok("<think>\n", add_special_tokens=False)["input_ids"]
        eos = {tok.convert_tokens_to_ids("<|im_end|>")}
        r = dict(depth=depth, config_total_ut_steps=model.config.total_ut_steps,
                 early_exit_threshold=model.config.early_exit_threshold)
        # iteration count: prefill and one decode step
        p = prompt_ids(tok, Q[0]["prompt_text"]) + think
        cnt.reset()
        out, _, _ = decode(model, depth, [p], 1, greedy=True)
        r["layer_calls_prefill"] = cnt.calls
        cache = static_cache_cls(model)(NL * depth, 1, len(p) + 4, DEV)
        model(input_ids=torch.tensor([p], device=DEV), past_key_values=cache, use_cache=True,
              cache_position=torch.arange(0, len(p), device=DEV), logits_to_keep=1)
        cnt.reset()
        model(input_ids=torch.tensor([[out[0][0]]], device=DEV), past_key_values=cache, use_cache=True,
              cache_position=torch.arange(len(p), len(p) + 1, device=DEV), logits_to_keep=1)
        r["layer_calls_decode"] = cnt.calls
        r["cache_entries_written"] = len(cache.touched)
        r["expected_calls"] = NL * depth
        # official generate (default growing cache), greedy, 48 tokens, on 100 dev prompts (single sequence each)
        t0 = time.time()
        offi, exits = [], []
        n_val = 100 if depth == 4 else 30
        for q in Q[:n_val]:
            p = prompt_ids(tok, q["prompt_text"]) + think
            x = torch.tensor([p], device=DEV)
            g = model.generate(x, attention_mask=torch.ones_like(x), max_new_tokens=48, do_sample=False)
            offi.append((p, g[0, len(p):].tolist()))
        r["official_generate_sec"] = round(time.time() - t0, 1)
        # our batched path, teacher forced on the official tokens: next-token agreement
        agree = tot = 0
        for b in range(0, len(offi), 10):
            chunk = offi[b:b + 10]
            cnt.reset()
            _, _, am = decode(model, depth, [c[0] for c in chunk], 0, force=[c[1] for c in chunk])
            for (p, o), m_ in zip(chunk, am):
                for t, tk in enumerate(o):
                    agree += int(m_[t] == tk)
                    tot += 1
        r["greedy_next_token_agreement"] = agree / max(1, tot)
        r["n_tokens_compared"] = tot
        # early-exit step distribution (official rule) on prefill last positions
        st = []
        for p, o in offi[:30]:
            cnt.reset()
            model(input_ids=torch.tensor([p + o], device=DEV), use_cache=False, logits_to_keep=1)
            st += cnt.exit_step()
        r["early_exit_steps_last_pos"] = {str(k): st.count(k) for k in sorted(set(st))}
        # option log-probs: cached (ours) vs uncached official forward, 100 (depth 4) / 30 prefixes
        errs = []
        for (p, o), q in zip(offi, Q):
            shared, rests = label_split(tok, q["n_options"])
            c1 = option_lps(model, p + o, shared, rests, True, depth)
            c0 = option_lps(model, p + o, shared, rests, False, depth)
            n1 = [x - math.log(sum(math.exp(y) for y in c1)) for x in c1]
            n0 = [x - math.log(sum(math.exp(y) for y in c0)) for x in c0]
            errs += [abs(x - y) for x, y in zip(n1, n0)]
        errs.sort()
        r["option_lp_abs_err_median"] = errs[len(errs) // 2]
        r["option_lp_abs_err_p95"] = errs[int(.95 * len(errs))]
        r["n_option_lps"] = len(errs)
        r["gate_pass"] = bool(r["layer_calls_prefill"] == NL * depth == r["layer_calls_decode"] and
                              r["cache_entries_written"] == NL * depth and r["option_lp_abs_err_median"] <= .02 and
                              (depth != 4 or r["greedy_next_token_agreement"] >= .99))
        r["peak_mem_gb"] = round(torch.cuda.max_memory_allocated() / 1e9, 1)
        r["complete"] = True
        res[str(depth)] = r
        json.dump(res, open(path, "w"), indent=1)
        print(json.dumps(r), flush=True)
        del model
        torch.cuda.empty_cache()


def gen_items(which):
    if which == "syn":
        sub = json.load(open(f"{MAN}/ouro_subsets.json"))["syn"]
        rows = {r["base"]: r for r in map(json.loads, open("outputs/phase_h/manifest/h2_instances.jsonl"))}
        return [dict(qid=b, dataset="h2_" + rows[b]["family"], prompt_text=rows[b]["worlds"]["A"]["prompt_text"],
                     gold=rows[b]["worlds"]["A"]["gold"], n_options=4, kind="mc", family=rows[b]["family"],
                     length=rows[b]["length"], split=rows[b]["split"]) for b in sub]
    sub = json.load(open(f"{MAN}/ouro_subsets.json"))[which]
    allq = {q["qid"]: q for q in map(json.loads, open(f"{MAN}/ouro_natural.jsonl"))}
    return [allq[q] for q in sub]


def gen(a):
    depth = a.depth
    model, tok = load(depth)
    eos = {tok.convert_tokens_to_ids("<|im_end|>")}
    think = tok("<think>\n", add_special_tokens=False)["input_ids"]
    end_id = tok.convert_tokens_to_ids("</think>")
    gate = json.load(open(f"{RES}/i1/validation.json")).get(str(depth), {}) if os.path.exists(f"{RES}/i1/validation.json") else {}
    if not gate.get("gate_pass"):
        print(f"[ouro gen {a.set} p{depth}] SKIPPED: depth {depth} did not pass the port validation gate: {gate}", flush=True)
        return
    items = gen_items(a.set)
    if a.limit:
        items = items[:a.limit]  # round-robin order: the first N form balanced blocks
    cap = 8192 if a.set == "syn" else a.cap
    path = f"{GEN}/ouro_{a.set}_p{depth}.jsonl"
    done = {r["key"] for r in load_jsonl(path)}
    seeds = [int(s) for s in a.seeds.split(",")]
    jobs = []
    for s in seeds:
        for q in items:
            k = key(lane=f"ouro_{a.set}", model="ouro", qid=q["qid"], seed=s, writer=depth, budget=cap)
            if k not in done:
                jobs.append((q, s, k))
    print(f"[ouro gen {a.set} p{depth}] todo={len(jobs)}", flush=True)
    # continuous batching bounded by actual KV size (decode_pool); results are appended as each job finishes
    t_all = time.time()
    ntok = 0
    blk = 96  # jobs per pool call (balanced blocks of the round-robin order)
    for b0 in range(0, len(jobs), blk):
        part = jobs[b0:b0 + blk]
        pr = [prompt_ids(tok, q["prompt_text"]) + think for q, _, _ in part]
        seeds_ = [gen_seed("ouro", q["qid"], s, cap) for q, s, _ in part]
        t0 = time.time()
        with open(path, "a") as fh:
            for i, o, f in decode_pool(model, depth, pr, seeds_, cap, eos, (a.kv_gb or max(8.0, torch.cuda.mem_get_info()[0] / 1e9 - 14)) * 1e9, a.bmax,
                                       log=lambda m: print(f"[ouro gen {a.set} p{depth}] {m}", flush=True)):
                q, s, k = part[i]
                p = pr[i]
                text = tok.decode(o, skip_special_tokens=False)
                ntok += len(o)
                fh.write(json.dumps(dict(key=k, cfg=CFG, lane=f"ouro_{a.set}", model="ouro", P=depth, qid=q["qid"],
                                         dataset=q["dataset"], family=q.get("family"), length=q.get("length"),
                                         split=q.get("split"), seed=s, budget=cap, gold=q["gold"], kind=q.get("kind", "mc"),
                                         n_options=q.get("n_options"), n_prompt=len(p), prompt_ids=p, finish=f, out=text,
                                         ids=o, n_gen=len(o), closed=end_id in o,
                                         n_reason=o.index(end_id) if end_id in o else len(o), batch="pool",
                                         t_sec=round(time.time() - t0, 2))) + "\n")
                fh.flush()
        print(f"[ouro gen {a.set} p{depth}] block {b0 // blk + 1}: {len(part)} jobs, {time.time() - t0:.0f}s, "
              f"left={len(jobs) - b0 - len(part)}", flush=True)
    print(f"[ouro gen {a.set} p{depth}] done gpu_hours={(time.time() - t_all) / 3600:.2f} tokens={ntok}", flush=True)


def read(a):
    """I3 label scoring (cuts) and I5 forced answers on the Ouro logic subset; reader = --depth, writers = 1 and 4."""
    from g_grade import extract, mc_pick
    depth = a.depth
    model, tok = load(depth)
    eos = {tok.convert_tokens_to_ids("<|im_end|>")}
    think = tok("<think>\n", add_special_tokens=False)["input_ids"]
    Q = {q["qid"]: q for q in gen_items("logic")}
    W = []
    for wd in (1, 4):
        for r in load_jsonl(f"{GEN}/ouro_logic_p{wd}.jsonl"):
            if r["seed"] == 9101:
                W.append(r)
    path = f"{GEN}/ouro_read_r{depth}.jsonl"
    done = {r["key"] for r in load_jsonl(path)}
    close = tok("</think>", add_special_tokens=False)["input_ids"]
    fh = open(path, "a")
    seen0 = set()
    t_all = time.time()
    for w in sorted(W, key=lambda w: (w["qid"], w["P"])):
        q = Q[w["qid"]]
        reason = w["ids"][:w["n_reason"]]
        for task, cuts in (("i3", (0, 32, 64, 128, 256, 512, 1024, 2048, 4096, "end")), ("i5", (0, 128, 512, 1024, 2048))):
            for cut in cuts:
                if cut == "end" and not w["closed"]:
                    continue
                k = key(lane=f"ouro_{task}", model="ouro", qid=w["qid"], reader=depth, cut=cut,
                        writer=None if cut == 0 else w["P"], seed=None if cut == 0 else w["key"])
                if k in done or (cut == 0 and k in seen0):
                    continue
                seen0.add(k)
                rec = dict(key=k, task=task, model="ouro", reader=depth, qid=w["qid"], dataset=q["dataset"], cut=cut,
                           gold=q["gold"], n_options=q["n_options"], writer=None if cut == 0 else w["P"],
                           n_reason=w["n_reason"], w_closed=w["closed"], w_capped=w["finish"] == "length")
                if cut not in (0, "end") and w["n_reason"] <= cut:
                    from g_grade import grade
                    pred = extract("ouro", w["out"])
                    fh.write(json.dumps(dict(rec, survived=False, natural_correct=bool(grade("mc", pred, q["gold"], q["n_options"])))) + "\n")
                    continue
                base = w["prompt_ids"] + (reason if cut == "end" else reason[:cut] if cut else [])
                if task == "i3":
                    shared, rests = label_split(tok, q["n_options"])
                    lps = option_lps(model, base, shared, rests, False, depth)
                    z = max(lps) + math.log(sum(math.exp(x - max(lps)) for x in lps))
                    p = [math.exp(x - z) for x in lps]
                    gi = LET.index(q["gold"])
                    srt = sorted(p, reverse=True)
                    rec.update(survived=True, label_lp=lps, gold_p=p[gi], margin=lps[gi] - max(x for i, x in enumerate(lps) if i != gi),
                               entropy=-sum(x * math.log(x) for x in p if x > 0), top1=LET[p.index(srt[0])],
                               top2_gap=srt[0] - srt[1], brier=sum((x - (i == gi)) ** 2 for i, x in enumerate(p)))
                else:
                    out, fin, _ = decode(model, depth, [base + close], 64, greedy=True, eos=eos)
                    text = tok.decode(out[0], skip_special_tokens=False)
                    pred = extract("ouro", "</think>" + text)
                    pk = mc_pick(pred, q["n_options"]) if pred is not None else None
                    rec.update(survived=True, out=text, pred=pk, valid=pk is not None, correct=pk == q["gold"])
                fh.write(json.dumps(rec) + "\n")
                fh.flush()
    print(f"[ouro read r{depth}] done gpu_hours={(time.time() - t_all) / 3600:.2f}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True, choices=["validate", "gen", "read"])
    ap.add_argument("--depth", type=int, default=4)
    ap.add_argument("--depths", default="4,1,2,3")
    ap.add_argument("--set", default="syn")
    ap.add_argument("--seeds", default="9101")
    ap.add_argument("--cap", type=int, default=16384)
    ap.add_argument("--kv_gb", type=float, default=0, help="KV budget in GB; 0 = auto (free GPU memory after load - 14 GB)")
    ap.add_argument("--bmax", type=int, default=48)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--revalidate", action="store_true")
    for k in ("model", "backend", "port"):
        ap.add_argument(f"--{k}")
    a = ap.parse_args()
    {"validate": validate, "gen": gen, "read": read}[a.task](a)
