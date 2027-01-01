"""O1 synthetic items: 4 H2 families x lengths 4/8/12/16 x 75 fresh base items (+ 8 pilot per cell) with paired
counterfactual worlds (lane B).

Generator: unchanged Phase H h_tasks.make (G2 renderers/options/independent answer solver), fresh seed range
1000001.. (H 1.., JKL 500001.., M7 800001.., N 900001..). Every state of both worlds is re-derived from the rendered
text by the independent Phase N verifier (n_panel_verify.verify_instance). Rejected if the normalized problem or either
world's trajectory occurs in G2, Phase H, JKL fresh, M7, Phase N or earlier in O1. World B = changed upstream input,
changed midpoint and answer, same rules and options.
Locked before any scoring: midpoint (A state after L/2 updates), distractor (B midpoint), equal-length alternative
(same format, neither A nor B midpoint; none exists for bool), irrelevant true fact (Phase G FACTS, closest length).
"""
import collections
import random
import re

import g2_tasks as G
import h_tasks as H
from o1_common import LET, h256, o2_block

SEED0 = 1000000


def step_text(fam, inst, i, value):
    if fam == "modaff":
        return f"After step {i}, x = {value}."
    if fam == "swap":
        return f"After step {i}, the boxes hold: {value}."
    if fam == "pointer":
        return f"After following the arrow {i} times, the key is {value}."
    return f"The value of {inst['names'][i]} is {value}."


def cue_of(fam, inst, i):
    t = step_text(fam, inst, i, "\x00")
    return t.split(" \x00")[0] if " \x00" in t else t.split("\x00")[0].rstrip()


def alternative(fam, inst, W, k, mA, mB, rng):
    if fam == "modaff":
        c = [str(v) for v in range(97) if len(str(v)) == len(mA) and str(v) not in (mA, mB)]
        return rng.choice(c)
    if fam == "swap":
        st = list(W["A"]["states"][k])
        for _ in range(50):
            i, j = rng.sample(range(5), 2)
            a = st[:]
            a[i], a[j] = a[j], a[i]
            s = ", ".join(f"box {q + 1}: {o}" for q, o in enumerate(a))
            if s not in (mA, mB):
                return s
        return None
    if fam == "pointer":
        c = sorted(k2 for k2 in inst["table"] if k2 not in (mA, mB) and len(k2) == len(mA))
        return rng.choice(c)
    return None  # bool: only two values exist; the distractor is the only alternative


def anchor_for(fam, inst, states, L, foil):
    k = L // 2
    deriv = "\n".join(step_text(fam, inst, i, states[i]) for i in range(1, k))
    cue = cue_of(fam, inst, k)
    stmt = step_text(fam, inst, k, states[k])
    down = step_text(fam, inst, k + 1, states[k + 1])
    a = dict(kind="synthetic_midpoint", derivation=deriv, cue=cue, value=states[k], foil=foil, foil_rule="counterfactual_midpoint",
             terminator=".", statement=stmt, masked=f"{cue} [MASK].", unit=None, unit_source="n/a", expr=None,
             step_index=k - 1, n_steps=L, downstream=down, next_value=states[k + 1], next_is_final=(k + 1 == L),
             provenance=f"h_tasks.make state {k} of {L}", verified=True,
             verifier="n_panel_verify.states_from_text (independent text simulator) == generator states")
    assert stmt == f"{cue} {states[k]}.", (stmt, cue)
    return a


def neutral_for(fam, text, target, banned):
    """restatement of an already visible fact (a given line of the problem), closest in length to the correct note."""
    q = text.split("\n\n", 1)[1].rsplit("\n\n", 1)[0]
    sents = []
    for l in q.split("\n"):
        sents += [x.strip() for x in re.split(r"(?<=\.)\s+", l.strip()) if x.strip()]
    cands = []
    for l in sents:
        if l.endswith("?") or l.endswith(":") or l.endswith("order:"):
            continue
        if fam == "pointer":
            m = re.fullmatch(r"(\w+) -> (\w+)", l)
            if not m:
                continue
            l = f"In the lookup table, key {m.group(1)} points to key {m.group(2)}."
        elif fam == "bool" and not l.startswith("Rule"):
            l = "It is given that " + re.sub(r"^We know that ", "", l)
        elif fam == "swap" and "holds the" in l:
            l = re.sub(r"^(Five boxes are arranged in a row\. )?At the start, ", "Initially ", l)
        if any(re.search(rf"(?<![\w]){re.escape(b)}(?![\w])", l) for b in banned if b):
            continue
        cands.append("Note: " + l[0].upper() + l[1:] if not l[0].islower() or fam != "bool" else "Note: " + l)
    if not cands:
        return None
    return min(cands, key=lambda c: (abs(len(c) - len(target)), c))


def irrelevant_for(fam, target):
    c = []
    for f in G.FACTS[fam]:
        f = f[len("Note that "):] if f.startswith("Note that ") else f
        c.append("Note: " + f[0].upper() + f[1:])
    return min(c, key=lambda x: (abs(len(x) - len(target)), x))


def build(exclude_probs, exclude_trajs, per_cell, npilot, split_of, subsets, item_hash):
    from n_panel_verify import verify_instance
    rows, rej = [], collections.Counter()
    seen_p, seen_t = set(), set()
    for fam in G.FAMILIES:
        for L in H.LENGTHS:
            made, pil, seed = 0, 0, SEED0
            while made < per_cell:
                seed += 1
                r, why = H.make(fam, L, seed, (made + pil) % 4)
                if r is None:
                    rej[why] += 1
                    continue
                npA = H.norm_problem(r["worlds"]["A"]["prompt_text"])
                npB = H.norm_problem(r["worlds"]["B"]["prompt_text"])
                if npA in exclude_probs or npB in exclude_probs or r["_traj"] in exclude_trajs or r["_trajB"] in exclude_trajs:
                    rej["overlaps_prior"] += 1
                    continue
                if npA in seen_p or npB in seen_p or r["_traj"] in seen_t or r["_trajB"] in seen_t:
                    rej["duplicate"] += 1
                    continue
                bad = verify_instance(r)
                if bad:
                    rej["verify:" + bad] += 1
                    continue
                base = h256("o1syn", fam, L, seed)[:12]
                sp = split_of("syn-" + base)
                if sp == "dev" and pil < npilot:
                    sp = "pilot"
                elif made >= per_cell:
                    continue
                seen_p.update((npA, npB))
                seen_t.update((r["_traj"], r["_trajB"]))
                del r["_traj"], r["_trajB"]
                inst = r["inst"]
                if fam == "swap":
                    inst = dict(inst)
                WA, WB = r["worlds"]["A"], r["worlds"]["B"]
                stA, stB = WA["states"], WB["states"]
                k = L // 2
                rng = random.Random(int(h256("o1syn_alt", base)[:8], 16))
                sim = dict(A=dict(states=[_state_obj(fam, s) for s in stA]))
                alt = alternative(fam, inst, sim, k, WA["mid"], WB["mid"], rng)
                aA = anchor_for(fam, inst, stA, L, WB["mid"])
                aB = anchor_for(fam, inst, stB, L, WA["mid"])
                notes = dict(correct="Note: " + aA["statement"], wrong="Note: " + step_text(fam, inst, k, WB["mid"]))
                notes["irrelevant"] = irrelevant_for(fam, notes["correct"])
                banned = [WA["mid"], WB["mid"], WA["answer"]] if fam != "swap" else []
                if fam == "bool":
                    banned = [inst["names"][k]]
                notes["neutral"] = neutral_for(fam, WA["prompt_text"], notes["correct"], banned)
                if notes["neutral"] is None:
                    rej["no_neutral"] += 1
                    continue
                Ln = {a: len(t) for a, t in notes.items()}
                checks = dict(syntax=all(t.startswith("Note: ") and t.endswith(".") for t in notes.values()), unit=True,
                              plausible=WB["mid"] != WA["mid"] and (alt is None or alt not in (WA["mid"], WB["mid"])),
                              no_leak=(not _has(notes["neutral"], WA["answer"]) or fam in ("bool", "swap"))
                              and (fam == "bool" or not any(_has(notes[x], v) for x in ("irrelevant", "neutral")
                                                            for v in (WA["mid"], WB["mid"]))),
                              len_ratio=round(max(Ln.values()) / min(Ln.values()), 3))
                checks["len_ratio_ok"] = checks["len_ratio"] <= 1.5
                notes["len_chars"] = Ln
                iid = f"o1s-{fam}-{L}-{base}"
                q = WA["prompt_text"].split("\n\n", 1)[1].rsplit("\n\n", 1)[0]
                row = dict(id=iid, hash=item_hash(iid), kind="synthetic", dataset=f"h2_{fam}_{L}", domain="synthetic",
                           stratum=f"{fam}_{L}", group="syn-" + base, split=sp, source=f"h_tasks.make:{fam}:{L}:seed{seed}",
                           source_split="generated", revision="h_tasks@phase_h", exploratory=None,
                           question=q, options=r["options"], prompt_text=WA["prompt_text"], answer=WA["gold"],
                           answer_text=WA["answer"],
                           grader=dict(type="mc", letter=WA["gold"], n_options=4, text=WA["answer"]),
                           anchor=aA, cf_anchor=aB, notes=notes, note_checks=checks,
                           o2=o2_block(aA["derivation"], aA["cue"], aA["statement"], aA["downstream"]),
                           family=fam, length=L, template=r["template"], gen_seed=r["gen_seed"], gen_index=seed,
                           inst=r["inst"], worlds=r["worlds"],
                           locked=dict(midpoint=WA["mid"], distractor=WB["mid"], alternative=alt,
                                       irrelevant_fact=notes["irrelevant"][len("Note: "):]),
                           counterfactual=dict(world="B", mid_changed=True, answer_changed=WA["answer"] != WB["answer"],
                                               label_changed=WA["gold"] != WB["gold"], mid_step=k),
                           **subsets(iid))
                assert LET[r["options"].index(WA["answer"])] == WA["gold"]
                rows.append(row)
                if sp == "pilot":
                    pil += 1
                else:
                    made += 1
    return rows, dict(rej)


def _has(text, tok):
    return re.search(rf"(?<![\w]){re.escape(tok)}(?![\w])", text) is not None


def _state_obj(fam, s):
    if fam == "swap":
        return [x.split(": ")[1] for x in s.split(", ")]
    return s
