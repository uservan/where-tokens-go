"""Phase N lane D, N4 panel builder (CPU). Freezes, before any model output is seen:
  items (40 common IDs per actual natural set, 25 per synthetic family x length cell, by frozen hash order),
  one text per item (identical content for every model), per-model token ids, the common word/line boundary sites
  (intersection over models, 32 per text by hash), per-model exclusion counts, per-model token frequency ranks
  (from the panel texts only) and the fixed dev vocabulary subset (K most frequent next tokens at dev sites).

Sources (--source):
  phase_m_dev  development / pilot only: Phase M dev items (natural: m1 panel dev, Dory depth-4 writer text;
               synthetic: m7_synth dev, neutral solver trace). Never used for N4 statistics.
  phase_n_syn  lane C frozen synthetic panel, 25 per cell, neutral solver traces (world A)
  phase_n_nat  lane C frozen natural panel, 40 per set, N2 writer texts (built once the N2 writers exist)
Text sources: 'neutral' = canonical solver trace (h_gen.step_line for every update, then the answer sentence);
'writer:<model>:<depth>' = a stored native generation, reasoning part only, first MAXC characters.
  PYTHONPATH=src python src/n4_panel.py --source phase_m_dev
  -> outputs/phase_n/n4/panel_{source}.jsonl, vocab_{source}_{model}.npz, results/phase_n/n4/panel_{source}_summary.json
"""
import argparse
import collections
import glob
import json
import os

import numpy as np

from n4_common import (KS, MODELS, OUTN, RESN, append, candidates, hrank, load_jsonl, reason_tokens, select_sites,
                       sha, site_map, tokenizer, truncate, word_class, wrapper_ids)

OUT = f"{OUTN}/n4"
N_NAT, N_SYN = 40, 25


def neutral_trace(r, world="A"):
    from h_gen import step_line
    W = r["worlds"][world]
    st = W["states"]
    lines = [step_line(r, i, st[i], st[i - 1]) for i in range(1, r["length"] + 1)]
    return ("Let me work through the steps one at a time.\n" + "\n".join(lines) +
            f"\nSo the final answer is {W['answer']}, which is option ({W['gold']}).")


def src_phase_m_dev(n_nat=10, n_syn=3):
    pan = [r for r in load_jsonl("outputs/phase_m/manifest/m1_panel_dory.jsonl") if r["kind"] == "natural" and r["split"] == "dev"]
    q = {r["qid"]: r for r in load_jsonl("outputs/phase_jkl/manifest/discovery_dory.jsonl")}
    tr = {(t["qid"], t["writer"]): t for t in load_jsonl("outputs/phase_jkl/manifest/discovery_traces_dory.jsonl") if t["role"] == "main"}
    tok = tokenizer("dory")
    items = []
    by = collections.defaultdict(list)
    for r in pan:
        if r["writer"] == 4 and (r["qid"], 4) in tr and r["qid"] in q:
            by[r["dataset"]].append(r)
    for ds, rs in sorted(by.items()):
        rs = sorted({r["qid"]: r for r in rs}.values(), key=lambda r: hrank("n4_order", r["qid"]))[:n_nat]
        for r in rs:
            t = tr[(r["qid"], 4)]
            R = tok.decode(t["ids"][:t["n_reason"]], skip_special_tokens=False)
            items.append(dict(qid=r["qid"], kind="natural", set=ds, cell=ds, group=r["group"], split="dev",
                              text_src="writer:dory:4", prompt_text=q[r["qid"]]["prompt_text"], reasoning=truncate(R)))
    syn = [r for r in load_jsonl("outputs/phase_m/manifest/m7_synth.jsonl") if r["split"] == "dev"]
    cells = collections.defaultdict(list)
    for r in syn:
        cells[(r["family"], r["length"])].append(r)
    for (f, L), rs in sorted(cells.items()):
        for r in sorted(rs, key=lambda r: hrank("n4_order", r["base"]))[:n_syn]:
            items.append(dict(qid=r["qid"], kind="synthetic", set="synthetic", cell=f"{f}_{L}", group=r["base"], split="dev",
                              text_src="neutral", prompt_text=r["worlds"]["A"]["prompt_text"], reasoning=neutral_trace(r),
                              family=f, length=L))
    return items


def src_phase_n(part):
    """lane C frozen panels (outputs/phase_n/manifest/n_natural.jsonl, n_synth.jsonl; stress sets never used).
    part 'syn': 25 per family x length cell by frozen hash order, neutral solver trace of world A.
    part 'nat': 40 per actual natural set by frozen hash order among items with an N2 writer text (D writer; when
    several models wrote one, the text source is chosen by a frozen hash of (qid, source))."""
    man = f"{OUTN}/manifest"
    items = []
    if part == "nat":
        nat = load_jsonl(f"{man}/n_natural.jsonl")
        texts = writer_texts()
        by = collections.defaultdict(list)
        for r in nat:
            by[r["dataset"]].append(r)
        for ds, rs in sorted(by.items()):
            rs = [r for r in sorted(rs, key=lambda r: hrank("n4_order", r["qid"])) if r["qid"] in texts][:N_NAT]
            for r in rs:
                src, R = texts[r["qid"]]
                items.append(dict(qid=r["qid"], kind="natural", set=ds, cell=ds, group=r.get("group", r["qid"]),
                                  split=r.get("split", "blind"), text_src=src, prompt_text=r["prompt_text"], reasoning=truncate(R)))
        return items
    syn = load_jsonl(f"{man}/n_synth.jsonl")
    cells = collections.defaultdict(list)
    for r in syn:
        cells[(r["family"], r["length"])].append(r)
    for (f, L), rs in sorted(cells.items()):
        for r in sorted(rs, key=lambda r: hrank("n4_order", r["base"]))[:N_SYN]:
            items.append(dict(qid=r["qid"], kind="synthetic", set="synthetic", cell=f"{f}_{L}", group=r["base"],
                              split=r.get("split", "blind"), text_src="neutral", prompt_text=r["worlds"]["A"]["prompt_text"],
                              reasoning=neutral_trace(r), family=f, length=L))
    return items


def writer_texts():
    """qid -> (text_src, reasoning) from lane C N2 natural writer generations of the native deep writer
    (outputs/phase_n/n2/gen/w_nat_{model}_p{D}.jsonl, seed 14101). Reasoning = generated text before the model's
    end-of-thinking marker (whole text if capped / unclosed). When several models wrote one qid, the source is the
    one with the smallest frozen hash of (qid, source); text availability, never outcomes, decides."""
    from jkl_common import END, SD
    out = {}
    # frozen 2026-12-31 04:55 from availability only: the Dory depth-4 writer set was the only complete deep-writer
    # set (800 / 800); TML depth 5 and Ouro depth 4 were still generating. One source for every model.
    for m, (_, D) in [("dory", SD["dory"])]:
        for r in load_jsonl(f"{OUTN}/n2/gen/w_nat_{m}_p{D}.jsonl"):
            if r.get("seed", 14101) != 14101 or not r.get("out"):
                continue
            R = r["out"].split(END[m])[0]
            for h in ("<|message_model|>", "<|content_thinking|>"):
                R = R.replace(h, "")
            src = f"writer:{m}:{D}"
            q = r["qid"]
            if q not in out or hrank("n4_writer", q, src) < hrank("n4_writer", q, out[q][0]):
                out[q] = (src, R)
    return out


def build(items, models, source):
    toks = {m: tokenizer(m) for m in models}
    os.makedirs(OUT, exist_ok=True)
    path = f"{OUT}/panel_{source}.jsonl"
    assert not os.path.exists(path), f"{path} is frozen; remove only if no outputs were computed from it"
    excl = collections.Counter()
    counts = {m: np.zeros(len(toks[m]) + 512, np.int64) for m in models}
    nxt_dev = {m: collections.Counter() for m in models}
    summ = collections.Counter()
    for it in items:
        R = it["reasoning"]
        pid = sha([it["qid"], it["text_src"], source])
        cands = candidates(R)
        per = {}
        for m in models:
            head = wrapper_ids(toks[m], m, it["prompt_text"])
            ids, starts = reason_tokens(toks[m], R)
            per[m] = dict(head=head, ids=ids, map=site_map(starts, len(head), cands), starts=starts)
            np.add.at(counts[m], np.asarray(ids, np.int64), 1)
        common = set(cands)
        for m in models:
            ok = set(per[m]["map"])
            excl[(m, "boundary_without_token_start")] += len(set(cands) - ok)
            common &= ok
        excl[("all", "candidates")] += len(cands)
        excl[("all", "common")] += len(common)
        sites = select_sites(common, pid)
        row = dict(pid=pid, **{k: v for k, v in it.items()}, n_cand=len(cands), n_common=len(common), sites=sites,
                   site_class=[word_class(R, b) for b in sites], site_rel=[round(b / max(1, len(R)), 4) for b in sites],
                   models={})
        for m in models:
            P = per[m]
            pos = [P["map"][b] for b in sites]
            row["models"][m] = dict(head=P["head"], ids=P["ids"], pos=pos, n_tok=len(P["head"]) + len(P["ids"]))
            if it["split"] == "dev":
                full = P["head"] + P["ids"]
                nxt_dev[m].update(full[j + 1] for j in pos)
        summ[(it["kind"], it["cell"])] += 1
        append(path, row)
    for m in models:
        cnt = counts[m]
        order = np.argsort(-cnt, kind="stable")
        rk = np.empty(len(cnt), np.int64)
        rk[order] = np.arange(len(cnt))
        fixed = [t for t, _ in nxt_dev[m].most_common(max(KS))]
        if len(fixed) < max(KS):  # pad with the most frequent panel tokens
            fixed += [int(t) for t in order if int(t) not in fixed][:max(KS) - len(fixed)]
        np.savez(f"{OUT}/vocab_{source}_{m}.npz", freq_rank=rk, fixed=np.asarray(fixed, np.int64))
    os.makedirs(f"{RESN}/n4", exist_ok=True)
    s = dict(source=source, n_items=len(items), cells={f"{k[0]}|{k[1]}": v for k, v in sorted(summ.items())},
             boundary_exclusions={f"{k[0]}|{k[1]}": v for k, v in sorted(excl.items())},
             models={m: MODELS[m]["repo"] for m in models}, n_sites=sum(len(r["sites"]) for r in load_jsonl(path)))
    json.dump(s, open(f"{RESN}/n4/panel_{source}_summary.json", "w"), indent=1)
    print(json.dumps(s, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="phase_m_dev", choices=("phase_m_dev", "phase_n_syn", "phase_n_nat"))
    ap.add_argument("--models", default="dory,ouro,qwen3,olmo2,phi4m")
    a = ap.parse_args()
    items = src_phase_m_dev() if a.source == "phase_m_dev" else src_phase_n(a.source[-3:])
    build(items, a.models.split(","), a.source)


if __name__ == "__main__":
    main()
