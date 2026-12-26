"""Phase G §G2: synthetic tasks with a known intermediate result and a paired counterfactual world (CPU, frozen once).

Families x chain lengths (2/4/6/8 updates) x 250 base instances = 4,000 base instances, each with two worlds:
  modaff   x <- (a*x + b) mod 97, start value given; ask the final value
  swap     five objects in five boxes, ordered swaps of box contents; ask which object ends in box p
  pointer  unique-key lookup table with distractor entries; follow the pointer L times from a start key; ask the key
  bool     signed implication chain over named variables (v_{i+1} = v_i or NOT v_i by explicit rule); ask the last value
World B = minimal upstream input change (start value / initial arrangement / start key / first truth value) that
changes the midpoint state (after L/2 updates) and the final answer while keeping every downstream rule and the answer
options identical. Options: four single-token labels A-D; both worlds' answers are always among them; the gold position
is balanced over A-D across instances (world A) with world B's answer at a different label. Every instance is re-solved
by an independent text-parsing solver; ambiguous, shortcut (answer equal to a given number / the start) or degenerate
(repeated state) instances are rejected and regenerated with the next seed. Two surface templates per family;
50% development / 50% held out by instance hash. Hints for the four prefix conditions are stored per world:
none / correct midpoint / counterfactual midpoint (the other world's) / length-matched irrelevant true fact.
  python src/g2_tasks.py -> outputs/phase_g/g2/instances.jsonl (+ results/phase_g/manifest/g2_summary.json)
"""
import collections
import hashlib
import json
import os
import random
import re

OUT = "outputs/phase_g/g2"
RES = "results/phase_g/manifest"
FAMILIES = ("modaff", "swap", "pointer", "bool")
LENGTHS = (2, 4, 6, 8)
N = 250
LAB = "ABCD"
OBJ = ["apple", "brick", "candle", "drum", "feather", "glove", "hammer", "kettle", "lantern", "mirror", "needle", "pencil"]
NAMES = ["alpha", "bravo", "cedar", "delta", "ember", "fable", "grove", "harbor", "ivory", "jasper", "kestrel", "lotus",
         "maple", "nectar", "onyx", "pearl", "quartz", "raven", "sable", "tundra"]
FACTS = {  # true, answer-independent statements of graded length; the one closest in length to the correct hint is used
    "modaff": ["Here 97 is prime.", "Note that 97 is a prime.", "Note that 97 is a prime number.",
               "Note that the modulus 97 is a prime number.", "Note that the modulus 97 is a prime number, so it has no divisors.",
               "Note that the modulus 97 is a prime number, so it has no divisors other than 1 and itself."],
    "swap": ["Each box holds one object.", "Note that each box holds one object.",
             "Note that each box holds exactly one object at any time.",
             "Note that each of the five boxes holds exactly one object at any time during the process.",
             "Note that each of the five boxes holds exactly one object at any time during the process, and no object is ever lost.",
             "Note that each of the five boxes holds exactly one object at any time during the process, and no object is ever lost or duplicated by a swap."],
    "pointer": ["Every key appears once.", "Note that every key appears once on the left.",
                "Note that every key in the table appears exactly once on the left-hand side.",
                "Note that every key in the table appears exactly once on the left-hand side of an arrow."],
    "bool": ["Each variable is true or false.", "Note that each variable is either true or false.",
             "Note that each variable is either true or false, and never both at once."]}


def fact_for(fam, ref):
    return min(FACTS[fam], key=lambda f: (abs(len(f) - len(ref)), f))


def h(*x):
    return hashlib.sha256("|".join(map(str, x)).encode()).hexdigest()


# ---------------- generators (world-level simulation) ----------------
def gen_modaff(rng, L):
    ops = [(rng.randrange(2, 97), rng.randrange(0, 97)) for _ in range(L)]
    def run(x0):
        s = [x0]
        for a, b in ops:
            s.append((a * s[-1] + b) % 97)
        return s
    x0 = rng.randrange(97)
    x1 = (x0 + rng.randrange(1, 97)) % 97  # affine maps with a != 0 are bijections: every state changes
    return dict(ops=ops), {"A": dict(start=x0, states=run(x0)), "B": dict(start=x1, states=run(x1))}


def gen_swap(rng, L):
    objs = rng.sample(OBJ, 5)
    ops = []
    for _ in range(L):
        i, j = rng.sample(range(5), 2)
        ops.append((i, j))
    p = rng.randrange(5)
    def run(arr):
        s = [arr[:]]
        for i, j in ops:
            a = s[-1][:]
            a[i], a[j] = a[j], a[i]
            s.append(a)
        return s
    i, j = rng.sample(range(5), 2)
    alt = objs[:]
    alt[i], alt[j] = alt[j], alt[i]  # minimal upstream change: two objects start in each other's boxes
    return dict(ops=ops, query=p), {"A": dict(start=objs, states=run(objs)), "B": dict(start=alt, states=run(alt))}


def gen_pointer(rng, L):
    keys = [f"{c}{rng.randrange(10, 100)}" for c in rng.sample("bcdfghjkmnpqrstvwxz", 16)]
    keys = list(dict.fromkeys(keys))
    if len(keys) < 16:
        return None
    nxt = {}
    perm = keys[:]
    rng.shuffle(perm)
    for k, v in zip(keys, perm[1:] + perm[:1]):  # a single 16-cycle: every walk is well defined, no early repeats
        nxt[k] = v
    def run(k0):
        s = [k0]
        for _ in range(L):
            s.append(nxt[s[-1]])
        return s
    k0 = rng.choice(keys)
    k1 = rng.choice([k for k in keys if k != k0])
    return dict(table=nxt), {"A": dict(start=k0, states=run(k0)), "B": dict(start=k1, states=run(k1))}


def gen_bool(rng, L):
    names = rng.sample(NAMES, L + 1)
    signs = [rng.random() < .5 for _ in range(L)]  # True: next = NOT current
    def run(v0):
        s = [v0]
        for sg in signs:
            s.append((not s[-1]) if sg else s[-1])
        return s
    v0 = rng.random() < .5
    return dict(names=names, signs=signs), {"A": dict(start=v0, states=run(v0)), "B": dict(start=not v0, states=run(not v0))}


GEN = {"modaff": gen_modaff, "swap": gen_swap, "pointer": gen_pointer, "bool": gen_bool}


# ---------------- rendering ----------------
def val_str(fam, inst, st, k):
    s = st["states"][k]
    if fam == "modaff":
        return str(s)
    if fam == "swap":
        return ", ".join(f"box {i + 1}: {o}" for i, o in enumerate(s))
    if fam == "pointer":
        return s
    return "true" if s else "false"


def answer(fam, inst, st):
    s = st["states"][-1]
    if fam == "swap":
        return s[inst["query"]]
    if fam == "bool":
        return "true" if s else "false"
    return str(s)


def render(fam, tpl, inst, st, L, opts):
    if fam == "modaff":
        steps = "\n".join(f"Step {i + 1}: replace x by ({a} * x + {b}) mod 97." for i, (a, b) in enumerate(inst["ops"]))
        head = (f"Start with x = {st['start']}.\n{steps}\nWhat is the value of x after step {L}?" if tpl == 0 else
                f"A register holds the number {st['start']}. The following {L} updates are applied in order:\n{steps}\n"
                f"Which number does the register hold at the end?")
    elif fam == "swap":
        init = ", ".join(f"box {i + 1} holds the {o}" for i, o in enumerate(st["start"]))
        steps = "\n".join(f"Step {k + 1}: swap the contents of box {i + 1} and box {j + 1}." for k, (i, j) in enumerate(inst["ops"]))
        head = (f"Initially {init}.\n{steps}\nWhich object is in box {inst['query'] + 1} after step {L}?" if tpl == 0 else
                f"Five boxes are arranged in a row. At the start, {init}. The following swaps are done in order:\n{steps}\n"
                f"At the end, what does box {inst['query'] + 1} contain?")
    elif fam == "pointer":
        items = sorted(inst["table"].items(), key=lambda kv: h(kv[0]))
        table = "\n".join(f"{k} -> {v}" for k, v in items)
        head = (f"Lookup table:\n{table}\nStart at key {st['start']}. Follow the arrow {L} times. Which key do you reach?"
                if tpl == 0 else
                f"Each line maps a key to the next key:\n{table}\nBeginning with {st['start']}, apply the mapping {L} times "
                f"in a row. What is the resulting key?")
    else:
        n = inst["names"]
        rules = "\n".join(
            (f"Rule {i + 1}: if {n[i]} is true then {n[i + 1]} is false, and if {n[i]} is false then {n[i + 1]} is true."
             if sg else
             f"Rule {i + 1}: if {n[i]} is true then {n[i + 1]} is true, and if {n[i]} is false then {n[i + 1]} is false.")
            for i, sg in enumerate(inst["signs"]))
        v0 = "true" if st["start"] else "false"
        head = (f"{n[0]} is {v0}.\n{rules}\nIs {n[L]} true or false?" if tpl == 0 else
                f"We know that {n[0]} is {v0}. The variables are linked by these rules:\n{rules}\nWhat is the truth value of {n[L]}?")
    body = head + "\n\n" + "\n".join(f"({LAB[i]}) {o}" for i, o in enumerate(opts))
    return "Answer the following multiple-choice question. Put the letter of your final answer in \\boxed{}.\n\n" + body


def hint_text(fam, inst, L, value):
    k = L // 2
    if fam == "modaff":
        return f"After step {k}, x = {value}."
    if fam == "swap":
        return f"After step {k}, the boxes hold: {value}."
    if fam == "pointer":
        return f"After following the arrow {k} times, the key is {value}."
    return f"The value of {inst['names'][k]} is {value}."


# ---------------- independent solver (parses the rendered text) ----------------
def solve(fam, text):
    q = text.split("\n\n", 1)[1].rsplit("\n\n", 1)[0]
    if fam == "modaff":
        x = int(re.search(r"(?:x =|holds the number) (\d+)", q).group(1))
        for a, b in re.findall(r"\((\d+) \* x \+ (\d+)\) mod 97", q):
            x = (int(a) * x + int(b)) % 97
        return str(x)
    if fam == "swap":
        box = {int(i): o for i, o in re.findall(r"box (\d) holds the (\w+)", q)}
        for i, j in re.findall(r"swap the contents of box (\d) and box (\d)", q):
            box[int(i)], box[int(j)] = box[int(j)], box[int(i)]
        p = int(re.findall(r"box (\d) (?:after|contain)", q)[-1])
        return box[p]
    if fam == "pointer":
        tab = dict(re.findall(r"^(\w+) -> (\w+)$", q, re.M))
        k = re.search(r"(?:Start at key|Beginning with) (\w+)", q).group(1)
        n = int(re.search(r"(?:arrow|mapping) (\d+) times", q).group(1))
        for _ in range(n):
            k = tab[k]
        return k
    v0 = re.search(r"(\w+) is (true|false)\.", q)
    val = {v0.group(1): v0.group(2) == "true"}
    for a, x, b, y, a2, x2, b2, y2 in re.findall(
            r"if (\w+) is (true|false) then (\w+) is (true|false), and if (\w+) is (true|false) then (\w+) is (true|false)", q):
        val[b] = (y == "true") if val[a] == (x == "true") else (y2 == "true")
    last = re.search(r"(?:Is|value of) (\w+)(?: true or false)?\?", q).group(1)
    return "true" if val[last] else "false"


def options(fam, inst, ansA, ansB, rng, pos_a):
    if fam == "modaff":
        given = {str(inst_v) for a, b in inst["ops"] for inst_v in (a, b)}
        pool = [str(v) for v in range(97) if str(v) not in {ansA, ansB} | given]
    elif fam == "swap":
        pool = [o for o in inst["objs"] if o not in (ansA, ansB)]
    elif fam == "pointer":
        pool = [k for k in inst["table"] if k not in (ansA, ansB)]
    else:
        pool = ["cannot be determined", "both true and false"]
    d = rng.sample(pool, 2)
    slots = [None] * 4
    slots[pos_a] = ansA
    pos_b = (pos_a + 1 + rng.randrange(3)) % 4
    slots[pos_b] = ansB
    it = iter(d)
    return [s if s is not None else next(it) for s in slots], pos_b


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(RES, exist_ok=True)
    path = f"{OUT}/instances.jsonl"
    assert not os.path.exists(path), "frozen"
    rows, rej = [], collections.Counter()
    for fam in FAMILIES:
        for L in LENGTHS:
            made, seed = 0, 0
            while made < N:
                seed += 1
                gs = int(h("g2", fam, L, seed)[:12], 16)
                rng = random.Random(gs)
                g = GEN[fam](rng, L)
                if g is None:
                    rej["gen"] += 1
                    continue
                inst, W = g
                if fam == "swap":
                    inst["objs"] = W["A"]["start"]
                k = L // 2
                aA, aB = answer(fam, inst, W["A"]), answer(fam, inst, W["B"])
                mA, mB = val_str(fam, inst, W["A"], k), val_str(fam, inst, W["B"], k)
                if aA == aB or mA == mB:
                    rej["no_change"] += 1
                    continue
                if fam == "modaff" and (aA in (str(W["A"]["start"]),) or aB in (str(W["B"]["start"]),)
                                        or len(set(W["A"]["states"])) < len(W["A"]["states"])):
                    rej["shortcut_or_degenerate"] += 1
                    continue
                if fam == "swap" and (aA == W["A"]["start"][inst["query"]] or aB == W["B"]["start"][inst["query"]]):
                    rej["shortcut_or_degenerate"] += 1  # answer readable from the initial arrangement
                    continue
                if fam == "pointer" and (aA in (W["A"]["start"],) or aB in (W["B"]["start"],)):
                    rej["shortcut_or_degenerate"] += 1
                    continue
                pos_a = made % 4
                opts, pos_b = options(fam, inst, aA, aB, rng, pos_a)
                tpl = int(h("tpl", fam, L, seed)[:4], 16) % 2
                base = h("g2base", fam, L, seed)[:12]
                wl = {}
                ok = True
                for w, st, ans, pos, mid, cf in (("A", W["A"], aA, pos_a, mA, mB), ("B", W["B"], aB, pos_b, mB, mA)):
                    txt = render(fam, tpl, inst, st, L, opts)
                    if solve(fam, txt) != ans or opts.count(ans) != 1:
                        ok = False
                        break
                    correct = hint_text(fam, inst, L, mid)
                    fact = fact_for(fam, correct)
                    wl[w] = dict(prompt_text=txt, gold=LAB[pos], answer=ans, mid=mid,
                                 hints={"none": "", "correct": correct, "counterfactual": hint_text(fam, inst, L, cf),
                                        "irrelevant": fact})
                if not ok:
                    rej["solver_mismatch"] += 1
                    continue
                rows.append(dict(base=base, family=fam, length=L, template=tpl, gen_seed=gs,
                                 split="heldout" if int(h("g2split", base)[:8], 16) % 2 else "dev",
                                 cf_label={"A": wl["B"]["gold"], "B": wl["A"]["gold"]}, worlds=wl))
                made += 1
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    summ = dict(n=len(rows), rejected=dict(rej), sha=h(open(path).read())[:16],
                by_cell={f"{f}_{L}": sum(r["family"] == f and r["length"] == L for r in rows) for f in FAMILIES for L in LENGTHS},
                heldout=sum(r["split"] == "heldout" for r in rows),
                gold_pos=dict(collections.Counter(r["worlds"]["A"]["gold"] for r in rows)))
    json.dump(summ, open(f"{RES}/g2_summary.json", "w"), indent=1)
    print(json.dumps(summ))


if __name__ == "__main__":
    main()
