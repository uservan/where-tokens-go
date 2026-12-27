"""Phase G §G6: counterfactual activation patching at maximum depth (local HF forward passes, no KV cache).

Validation (--validate, must pass before causal claims for a model; bf16 first, then an fp32 reference; if both fail
the fp32 patching still runs but is reported as a diagnostic without causal claims):
  * depth indexing: the loaded model reports the requested loop count; logits differ across depths
  * greedy agreement >= 99% on 100 fixed prefixes: HF argmax at every position of the serving backend's 16 greedy
    tokens (g6_ref.py), teacher-forced
  * median |label log-prob error| <= 0.02 against the G2 server scores (world A, no hint, maximum depth)
  * identity patch (recipient's own activations) reproduces logits within the measured repeat noise
Patch: the residual = output of every shared-core layer at one query position during core pass i (TML: the loop
layers, whose outputs also feed the block-attention snapshots and the next pass's messages; Dory: the recurrent
layers). Patching pass i replaces those outputs of the recipient with the donor's at the aligned position; later
passes and the readout recompute normally. Positions: the last query token (answer boundary, after the answer opener)
and an irrelevant position (middle of the shared suffix of donor and recipient tokens, aligned from the end).
Donors per recipient (held-out G2 instances, 50 per family x length, both directions A->B and B->A):
  cf          the paired counterfactual world (main)
  identity    the recipient itself
  unrelated   world A/B of another held-out instance with the same family and length (same options are NOT shared)
  same_mid    same midpoint state, changed upstream surface (modaff: new first-half updates and start; swap: new
              first-half swaps and initial arrangement; bool: start and first rule flipped); pointer: unavailable
  diff_mid    different midpoint, same final answer (swap only: a transposition of the initial arrangement that
              leaves the queried box unchanged); other families: unavailable
Outcome at the answer boundary: log-odds of the donor's answer label vs the recipient's (cf/unrelated), change from the
unpatched recipient, and flips (argmax over A-D becomes the donor label); for same_mid / diff_mid: change in the
recipient-gold log-prob and total-variation distance over the four labels. Explicit midpoint insertion is taken from
the G2 scores (counterfactual hint vs none, maximum depth). Decodability or flips alone are not internalization.
  bash script/run_local.sh G g6_tml 'g6_patch.py --model tml --validate' 'g6_patch.py --model tml'
"""
import argparse
import copy
import json
import os
import random
import statistics as st
import time

import torch

import g2_tasks as G
from force_answer import prefix_text
from loops import MODELS, get_loops, load, load_tokenizer, set_loops

OUT = "outputs/phase_g/g6"
LAB = "ABCD"
DEEP = {"tml": 5, "dory": 4}


def core(model, key):
    for mod in model.modules():
        n = type(mod).__name__
        if key == "tml" and n == "Inkling2LoopTextModel":
            c = mod.config
            return mod, list(mod.layers[c.loop_layer_index_start:c.loop_layer_index_end])
        if key == "dory" and n == "DoryModel":
            c = mod.config
            return mod, list(mod.layers[c.n_input_layers:c.n_input_layers + c.n_recurrent_layers])
    raise RuntimeError("core not found")


class Patcher:
    def __init__(self, layers):
        self.layers, self.mode, self.store, self.calls = layers, None, {}, {}
        self.target, self.pos, self.donor = None, None, None
        for li, L in enumerate(layers):
            L.register_forward_hook(self._hook(li))

    def _hook(self, li):
        def f(mod, inp, out):
            p = self.calls.get(li, 0)
            self.calls[li] = p + 1
            h = out[0] if isinstance(out, tuple) else out
            if self.mode == "record":
                self.store[(li, p)] = h[0, self.pos].detach().clone()
            elif self.mode == "patch" and p == self.target:
                h = h.clone()
                h[0, self.pos] = self.donor[(li, p)]
                return (h,) + tuple(out[1:]) if isinstance(out, tuple) else h
            return None
        return f

    def run(self, model, ids, mode=None, pos=-1, target=None, donor=None):
        self.mode, self.pos, self.target, self.donor, self.calls = mode, pos, target, donor, {}
        if mode == "record":
            self.store = {}
        with torch.no_grad():
            lg = model(torch.tensor([ids], device="cuda"), use_cache=False, logits_to_keep=1).logits[0, -1].float()
        self.mode = None
        return torch.log_softmax(lg, -1), dict(self.store) if mode == "record" else None


def canon(tok, m, prompt):
    """Shared ids before the label token and the four label token ids (same rule as g2_score.canon, no hint)."""
    p = tok(tok.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True),
            add_special_tokens=False)["input_ids"]
    encs = [p + tok(prefix_text(m, "") + x, add_special_tokens=False)["input_ids"] for x in LAB]
    c = 0
    while len({e[c] for e in encs}) == 1:
        c += 1
    assert all(len(e) == c + 1 for e in encs)
    return encs[0][:c], [e[c] for e in encs]


def build_ids(tok, m, prompt):
    return canon(tok, m, prompt)[0]


def regen(r):
    rng = random.Random(r["gen_seed"])
    inst, W = G.GEN[r["family"]](rng, r["length"])
    if r["family"] == "swap":
        inst["objs"] = W["A"]["start"]
    return inst, W


def opts_of(prompt):
    return [l[4:] for l in prompt.split("\n") if l[:1] == "(" and l[2:4] == ") "]


def same_mid(r, w, inst, W, rng):
    """Same midpoint state as world w, changed upstream surface. -> prompt or None."""
    fam, L = r["family"], r["length"]
    k = L // 2
    st_ = W[w]
    opts = opts_of(r["worlds"][w]["prompt_text"])
    if fam == "modaff":
        ops = [(rng.randrange(2, 97), rng.randrange(0, 97)) for _ in range(k)] + inst["ops"][k:]
        y = st_["states"][k]
        for a, b in reversed(ops[:k]):
            y = ((y - b) * pow(a, -1, 97)) % 97
        inst2 = dict(inst, ops=ops)
        states = [y]
        for a, b in ops:
            states.append((a * states[-1] + b) % 97)
        if y == st_["start"] or states[k] != st_["states"][k]:
            return None
        return G.render(fam, r["template"], inst2, dict(start=y, states=states), L, opts)
    if fam == "swap":
        ops = []
        for _ in range(k):
            i, j = rng.sample(range(5), 2)
            ops.append((i, j))
        ops += inst["ops"][k:]
        arr = st_["states"][k][:]
        for i, j in reversed(ops[:k]):
            arr[i], arr[j] = arr[j], arr[i]
        if arr == st_["start"]:
            return None
        inst2 = dict(inst, ops=ops)
        states = [arr[:]]
        for i, j in ops:
            a = states[-1][:]
            a[i], a[j] = a[j], a[i]
            states.append(a)
        assert states[k] == st_["states"][k]
        return G.render(fam, r["template"], inst2, dict(start=arr, states=states), L, opts)
    if fam == "bool":
        signs = [not inst["signs"][0]] + inst["signs"][1:]
        v0 = not st_["start"]
        inst2 = dict(inst, signs=signs)
        states = [v0]
        for sg in signs:
            states.append((not states[-1]) if sg else states[-1])
        assert states[k] == st_["states"][k]
        return G.render(fam, r["template"], inst2, dict(start=v0, states=states), L, opts)
    return None


def diff_mid(r, w, inst, W):
    if r["family"] != "swap":
        return None
    L, k = r["length"], r["length"] // 2
    st_ = W[w]
    opts = opts_of(r["worlds"][w]["prompt_text"])
    for i in range(5):
        for j in range(i + 1, 5):
            arr = st_["start"][:]
            arr[i], arr[j] = arr[j], arr[i]
            states = [arr[:]]
            for a, b in inst["ops"]:
                x = states[-1][:]
                x[a], x[b] = x[b], x[a]
                states.append(x)
            if states[k] != st_["states"][k] and states[-1][inst["query"]] == st_["states"][-1][inst["query"]]:
                return G.render("swap", r["template"], inst, dict(start=arr, states=states), L, opts)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--validate", action="store_true")
    ap.add_argument("--per_cell", type=int, default=50)
    ap.add_argument("--dtype", default="bf16", choices=["bf16", "fp32"])
    ap.add_argument("--shard", type=int, default=None)
    ap.add_argument("--nshard", type=int, default=1)
    a = ap.parse_args()
    m, P = a.model, DEEP[a.model]
    os.makedirs(OUT, exist_ok=True)
    tok = load_tokenizer(m)
    inst = [json.loads(l) for l in open("outputs/phase_g/g2/instances.jsonl")]
    lab_ids = canon(tok, m, inst[0]["worlds"]["A"]["prompt_text"])[1]
    model = load(m, P, dtype=torch.float32 if a.dtype == "fp32" else torch.bfloat16)
    assert get_loops(model, m) == P
    _, layers = core(model, m)
    pt = Patcher(layers)
    inst = [json.loads(l) for l in open("outputs/phase_g/g2/instances.jsonl")]
    vpath = f"{OUT}/validation_{m}_{a.dtype}.json"
    if a.validate:
        V = {}
        # depth indexing
        r0 = inst[0]
        ids = build_ids(tok, m, r0["worlds"]["A"]["prompt_text"])
        lp = {}
        for d in MODELS[m]["passes"]:
            set_loops(model.config, m, d)
            lp[d], _ = pt.run(model, ids)
        set_loops(model.config, m, P)
        V["depth_logit_maxdiff_vs_1"] = {d: float((lp[d] - lp[1]).abs().max()) for d in lp}
        V["depth_indexing_ok"] = all(V["depth_logit_maxdiff_vs_1"][d] > 1e-3 for d in lp if d != 1)
        # greedy agreement vs serving backend
        agree = tot = 0
        for r in map(json.loads, open(f"{OUT}/ref_{m}.jsonl")):
            x = r["prompt_ids"] + r["greedy"]
            with torch.no_grad():
                lg = model(torch.tensor([x], device="cuda"), use_cache=False).logits[0].float()
            n0 = len(r["prompt_ids"])
            pred = lg[n0 - 1:n0 - 1 + len(r["greedy"])].argmax(-1).tolist()
            agree += sum(int(p == g) for p, g in zip(pred, r["greedy"]))
            tot += len(r["greedy"])
        V["greedy_agreement"] = agree / max(1, tot)
        V["greedy_positions"] = tot
        # label log-prob error vs G2 server scores (world A, none, max depth)
        ref = {}
        for s in map(json.loads, open(f"outputs/phase_g/g2/scores_{m}_p{P}.jsonl")):
            if s["world"] == "A" and s["cond"] == "none":
                ref[s["base"]] = s["lp"]
        errs, noise, ident = [], [], []
        for r in inst[::40][:100]:
            if r["base"] not in ref:
                continue
            ids = build_ids(tok, m, r["worlds"]["A"]["prompt_text"])
            lp1, _ = pt.run(model, ids)
            lp2, rec = pt.run(model, ids, mode="record", pos=-1)
            noise.append(float((lp1 - lp2).abs().max()))
            for i in range(P):
                lp3, _ = pt.run(model, ids, mode="patch", pos=-1, target=i, donor=rec)
                ident.append(float((lp3 - lp1).abs().max()))
            for k, L_ in enumerate(LAB):
                if ref[r["base"]][L_] is not None:
                    errs.append(abs(float(lp1[lab_ids[k]]) - ref[r["base"]][L_]))
        V["label_lp_median_abs_err"] = st.median(errs) if errs else None
        V["label_lp_p90_abs_err"] = sorted(errs)[int(.9 * len(errs))] if errs else None
        V["repeat_noise_max"] = max(noise)
        V["identity_patch_max"] = max(ident)
        V["identity_ok"] = max(ident) <= max(1e-4, 2 * max(noise))
        V["pass"] = bool(V["depth_indexing_ok"] and V["greedy_agreement"] >= .99 and V["label_lp_median_abs_err"] is not None
                         and V["label_lp_median_abs_err"] <= .02 and V["identity_ok"])
        json.dump(V, open(vpath, "w"), indent=1)
        os.makedirs("results/phase_g/g6", exist_ok=True)
        json.dump(V, open(f"results/phase_g/g6/validation_{m}_{a.dtype}.json", "w"), indent=1)
        print(f"[g6 {m}] validation {json.dumps(V)}", flush=True)
        return
    V = json.load(open(vpath))
    if not V["pass"]:
        if a.dtype == "bf16":
            print(f"[g6 {m}] bf16 validation failed; patching left to the fp32 lane: {V}", flush=True)
            return
        print(f"[g6 {m}] fp32 validation failed too: patching runs as a diagnostic only (no causal claims)", flush=True)
    held = [r for r in inst if r["split"] == "heldout"]
    cells = {}
    for r in held:
        cells.setdefault((r["family"], r["length"]), []).append(r)
    rng = random.Random(417)
    sel = []
    for k_, v in sorted(cells.items()):
        sel += v[:a.per_cell]
    import glob
    path = f"{OUT}/patch_{m}.jsonl" if a.shard is None else f"{OUT}/patch_{m}.s{a.shard}of{a.nshard}.jsonl"
    if a.shard is not None:
        import hashlib
        sel = [r for r in sel if int(hashlib.sha1(r["base"].encode()).hexdigest(), 16) % a.nshard == a.shard]
    print(f"[g6 {m}] patching with dtype {a.dtype}", flush=True)
    done = {(x["base"], x["recipient"]) for f in glob.glob(f"{OUT}/patch_{m}*.jsonl") for x in map(json.loads, open(f))}
    t0 = time.time()
    n = 0
    for r in sel:
        inst_, W = regen(r)
        cell = cells[(r["family"], r["length"])]
        other = cell[(cell.index(r) + 1) % len(cell)]
        for w, wd in (("A", "B"), ("B", "A")):
            if (r["base"], w) in done:
                continue
            rec_ids = build_ids(tok, m, r["worlds"][w]["prompt_text"])
            donors = {"cf": build_ids(tok, m, r["worlds"][wd]["prompt_text"]), "identity": rec_ids,
                      "unrelated": build_ids(tok, m, other["worlds"][w]["prompt_text"])}
            sm = same_mid(r, w, inst_, W, random.Random(f"{r['base']}{w}"))
            dm = diff_mid(r, w, inst_, W)
            if sm:
                donors["same_mid"] = build_ids(tok, m, sm)
            if dm:
                donors["diff_mid"] = build_ids(tok, m, dm)
            gold, cfl = LAB.index(r["worlds"][w]["gold"]), LAB.index(r["worlds"][wd]["gold"])
            unrel_gold = LAB.index(other["worlds"][w]["gold"])
            base_lp, _ = pt.run(model, rec_ids)
            bl = base_lp[lab_ids]

            def summ(lp, donor_lab):
                l4 = lp[lab_ids]
                p4, q4 = torch.softmax(l4, 0), torch.softmax(bl, 0)
                return dict(lo=float(l4[donor_lab] - l4[gold]) if donor_lab is not None else None,
                            gold_lp=float(torch.log_softmax(l4, 0)[gold]), argmax=int(l4.argmax()),
                            tv=float(0.5 * (p4 - q4).abs().sum()))

            out = dict(base=r["base"], recipient=w, family=r["family"], length=r["length"], gold=gold, cf=cfl,
                       base_rec=summ(base_lp, cfl), available=sorted(donors), patches=[])
            common = 0
            dc = donors["cf"]
            while common < min(len(dc), len(rec_ids)) and dc[-1 - common] == rec_ids[-1 - common]:
                common += 1
            irr = -(common // 2) - 1
            for dname, dids in donors.items():
                dl = cfl if dname == "cf" else unrel_gold if dname == "unrelated" else None
                positions = [("last", -1)] + ([("irrelevant", irr)] if dname == "cf" else [])
                for pname, pos in positions:
                    _, rec = pt.run(model, dids, mode="record", pos=pos)
                    for i in range(P):
                        lp, _ = pt.run(model, rec_ids, mode="patch", pos=pos, target=i, donor=rec)
                        s = summ(lp, dl)
                        out["patches"].append(dict(donor=dname, pos=pname, pass_=i + 1, **s))
            with open(path, "a") as fh:
                fh.write(json.dumps(out) + "\n")
            n += 1
            if n % 50 == 0:
                print(f"[g6 {m}] {n} recipients {(time.time() - t0) / 60:.1f}m", flush=True)
    print(f"[g6 {m}] done {n} gpu_hours={(time.time() - t0) / 3600:.2f}", flush=True)


if __name__ == "__main__":
    main()
