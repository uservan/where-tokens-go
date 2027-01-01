"""O1 logic anchors: solver-verified entailed relations (lane B).

Only sources with a deterministic formalization are eligible. BBH logical_deduction (3/5/7 objects) is fully
templated: a regex parser maps every statement to rank constraints on one axis (left->right, oldest->newest,
cheapest->most expensive, first->last), and
  * primary derivation: sound constraint propagation (bounds on '<' constraints, all-different singletons, hidden
    singles) in a fixed rule order; every object fixed by propagation (not stated) is a derived relation, recorded in
    derivation order;
  * verification: enumerate every permutation of ranks; the puzzle must have exactly one model, it must match the gold
    option, and the anchor relation must hold in it (equivalently its negation is contradictory: zero models).
Anchor = earliest derived relation (derivation order) about a position other than the queried one (so it is neither
option text nor a reformulated final answer), derived while the answer object is still undetermined (a dependent step
remains). LogiQA / ReClor / AR-LSAT / LogiQA 2.0 natural-language arguments have no deterministic formalization here:
they are recorded as ineligible (never guessed).
"""
import itertools
import re

ORD = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh"]
NWORD = {"three": 3, "five": 5, "seven": 7}
AXES = {"lr": ("left", "right"), "age": ("oldest", "newest"), "price": ("cheapest", "most expensive"),
        "golf": ("first", "last")}


def parse_ld(text):
    """-> dict(n, noun, objects, axis, facts[(kind, a, b_or_rank, sentence)], options, question_rank) or raise."""
    stem, opt = text.split("\nOptions:\n")
    opts = [re.sub(r"^\([A-Z]\)\s*", "", o).strip() for o in opt.strip().split("\n")]
    sents = re.split(r"(?<=\.)\s+", stem.strip())
    m = re.search(r"there (?:are|were) (three|five|seven) (\w+): (.+)\.$", sents[2]) if len(sents) > 2 else None
    if not m:
        m2 = [re.search(r"(?:there (?:are|were)|sells) (three|five|seven) (\w+): (.+)\.$", s) for s in sents]
        m = next((x for x in m2 if x), None)
        if not m:
            raise ValueError("no_object_list")
    n, noun = NWORD[m.group(1)], m.group(2)
    objs = [re.sub(r"^(a|an|the)\s+", "", x.strip()) for x in re.split(r",\s*(?:and\s+)?|\s+and\s+", m.group(3)) if x.strip()]
    if len(objs) != n:
        raise ValueError("object_count")
    start = next(i for i, s in enumerate(sents) if m.group(0) in s or s.endswith(m.group(0))) + 1
    axis = "golf" if noun == "golfers" else None
    facts = []
    objre = "|".join(sorted(map(re.escape, objs), key=len, reverse=True))
    for s in sents[start:]:
        f = _fact(s, objre, n)
        if f is None:
            raise ValueError("unparsed_statement")
        ax, kind, a, b = f
        if axis is None:
            axis = ax
        if ax != axis:
            raise ValueError("mixed_axes")
        facts.append((kind, a, b, s))
    qr = set()
    for o in opts:
        f = _fact(o + ".", objre, n)
        if f is None or f[1] != "rank":
            raise ValueError("unparsed_option")
        qr.add(f[3])
    if len(qr) != 1:
        raise ValueError("options_not_single_position")
    return dict(n=n, noun=noun, objects=objs, axis=axis, facts=facts, options=opts, question_rank=qr.pop(), sents=sents,
                list_sentence=sents[start - 1])


def _rank_word(w, n):
    w = w.replace("-", " ").strip()
    tbl = {}
    for i, o in enumerate(ORD[:n]):
        tbl[f"{o} from the left"] = i + 1
        tbl[f"{o} from the right"] = n - i
        tbl[f"{o} oldest"] = i + 1
        tbl[f"{o} newest"] = n - i
        tbl[f"{o} cheapest"] = i + 1
        tbl[f"{o} most expensive"] = n - i
        tbl[o] = i + 1
        tbl[f"{o} to last"] = n - i
    tbl.update({"leftmost": 1, "rightmost": n, "oldest": 1, "newest": n, "cheapest": 1, "most expensive": n,
                "last": n, "first": 1})
    tbl["second to last"] = n - 1
    tbl["third to last"] = n - 2
    return tbl.get(w)


def _fact(s, objre, n):
    """-> (axis, kind, a, b) with kind 'lt' (rank a < rank b) or 'rank' (rank a == b)."""
    s = s.strip()
    m = re.fullmatch(rf"The ({objre}) (?:is|are) to the (left|right) of the ({objre})\.", s)
    if m:
        a, b = m.group(1), m.group(3)
        return ("lr", "lt", a, b) if m.group(2) == "left" else ("lr", "lt", b, a)
    m = re.fullmatch(rf"The ({objre}) (?:is|are) (older|newer) than the ({objre})\.", s)
    if m:
        a, b = m.group(1), m.group(3)
        return ("age", "lt", a, b) if m.group(2) == "older" else ("age", "lt", b, a)
    m = re.fullmatch(rf"The ({objre}) (?:is|are) (less|more) expensive than the ({objre})\.", s)
    if m:
        a, b = m.group(1), m.group(3)
        return ("price", "lt", a, b) if m.group(2) == "less" else ("price", "lt", b, a)
    m = re.fullmatch(rf"({objre}) finished (above|below) ({objre})\.", s)
    if m:
        a, b = m.group(1), m.group(3)
        return ("golf", "lt", a, b) if m.group(2) == "above" else ("golf", "lt", b, a)
    m = re.fullmatch(rf"({objre}) finished ([\w\- ]+)\.", s)
    if m and _rank_word(m.group(2), n):
        return ("golf", "rank", m.group(1), _rank_word(m.group(2), n))
    m = re.fullmatch(rf"The ({objre}) (?:is|are) the ([\w\- ]+)\.", s)
    if m:
        w = m.group(2)
        r = _rank_word(w, n)
        if r is None:
            return None
        ax = ("lr" if ("left" in w or "right" in w) else "age" if ("old" in w or "new" in w) else "price")
        return (ax, "rank", m.group(1), r)
    return None


def models(P):
    """all rank assignments (dict obj -> rank 1..n) satisfying the facts (exhaustive enumeration)."""
    objs, n = P["objects"], P["n"]
    out = []
    for perm in itertools.permutations(range(1, n + 1)):
        r = dict(zip(objs, perm))
        if all((r[a] < r[b]) if k == "lt" else (r[a] == b) for k, a, b, _ in P["facts"]):
            out.append(r)
    return out


def propagate(P):
    """sound propagation in fixed rule order; -> list of (obj, rank, rule) in the order objects become fixed,
    with stated ranks marked rule='given'."""
    objs, n = P["objects"], P["n"]
    D = {o: set(range(1, n + 1)) for o in objs}
    order, fixed = [], set()
    for k, a, b, _ in P["facts"]:
        if k == "rank":
            D[a] = {b}
            order.append((a, b, "given"))
            fixed.add(a)
    changed = True
    while changed:
        changed = False
        for rule in ("lt", "alldiff", "hidden"):
            before = {o: set(D[o]) for o in objs}
            if rule == "lt":
                for k, a, b, _ in P["facts"]:
                    if k == "lt":
                        D[a] = {x for x in D[a] if x < max(D[b])}
                        D[b] = {y for y in D[b] if y > min(D[a])}
            elif rule == "alldiff":
                for o in objs:
                    if len(D[o]) == 1:
                        for p in objs:
                            if p != o:
                                D[p] -= D[o]
            else:
                for r in range(1, n + 1):
                    hold = [o for o in objs if r in D[o]]
                    if len(hold) == 1 and len(D[hold[0]]) > 1:
                        D[hold[0]] = {r}
            if any(not D[o] for o in objs):
                raise ValueError("inconsistent")
            for o in objs:
                if len(D[o]) == 1 and o not in fixed:
                    fixed.add(o)
                    order.append((o, next(iter(D[o])), rule))
            if any(D[o] != before[o] for o in objs):
                changed = True
                break
    return order, D


def pos_phrase(axis, r, n):
    if axis == "lr":
        if r == 1:
            return "the leftmost"
        if r == n:
            return "the rightmost"
        return f"the {ORD[r - 1]} from the left" if r <= (n + 1) // 2 else f"the {ORD[n - r]} from the right"
    if axis == "age":
        if r == 1:
            return "the oldest"
        if r == n:
            return "the newest"
        return f"the {ORD[r - 1]}-oldest" if r <= (n + 1) // 2 else f"the {ORD[n - r]}-newest"
    if axis == "price":
        if r == 1:
            return "the cheapest"
        if r == n:
            return "the most expensive"
        return f"the {ORD[r - 1]}-cheapest" if r <= (n + 1) // 2 else f"the {ORD[n - r]}-most expensive"
    if r == n:
        return "last"
    return ORD[r - 1]


def cue_for(P, r):
    noun = P["noun"].rstrip("s") if P["noun"] != "golfers" else "golfer"
    if P["axis"] == "golf":
        return f"The golfer who finished {pos_phrase('golf', r, P['n'])} is"
    return f"The {noun} that is {pos_phrase(P['axis'], r, P['n'])} is the"


IRREL = {"lr": "Note: The leftmost {noun} is to the left of the rightmost {noun}.",
         "age": "Note: The oldest {noun} is older than the newest {noun}.",
         "price": "Note: The cheapest {noun} costs less than the most expensive {noun}.",
         "golf": "Note: The golfer who finished first finished above the golfer who finished last."}


def ld_anchor(text, gold_letter):
    """-> (anchor, notes, checks, extra, None) or (None, None, None, None, reason)."""
    try:
        P = parse_ld(text)
    except (ValueError, StopIteration) as e:
        return None, None, None, None, f"parse:{e}"
    M = models(P)
    if len(M) != 1:
        return None, None, None, None, f"models={len(M)}"
    sol = M[0]
    qr = P["question_rank"]
    ans_obj = next(o for o in P["objects"] if sol[o] == qr)
    gi = "ABCDEFG".index(gold_letter)
    if ans_obj not in P["options"][gi]:
        return None, None, None, None, "gold_mismatch"
    try:
        order, D = propagate(P)
    except ValueError as e:
        return None, None, None, None, f"propagate:{e}"
    for o, r, rule in order:
        if sol[o] != r:
            return None, None, None, None, "propagation_unsound"
    derived = [(i, o, r, rule) for i, (o, r, rule) in enumerate(order) if rule != "given"]
    ans_time = next((i for i, (o, r, _) in enumerate(order) if o == ans_obj), None)
    stated = {(a, b) for k, a, b, _ in P["facts"] if k == "rank"}
    for j, (i, o, r, rule) in enumerate(derived):
        if r == qr or (o, r) in stated:
            continue
        if ans_time is not None and ans_time < i:
            return None, None, None, None, "answer_fixed_before_any_anchor"
        # negation must be contradictory: no model with rank(o) != r
        neg = [m for m in M if m[o] != r]
        if neg:
            continue
        nxt = next(((o2, r2) for (o2, r2, rl) in order[i + 1:]), None)
        if nxt is None:
            nxt = (ans_obj, qr)  # final step determined by the remaining enumeration
        cue = cue_for(P, r)
        stmt = f"{cue} {o}."
        # foil: nearest-ranked other object in the solution, not the answer object, not stated at rank r
        cands = sorted((o2 for o2 in P["objects"] if o2 not in (o, ans_obj)), key=lambda o2: (abs(sol[o2] - r), o2))
        if not cands:
            return None, None, None, None, "no_foil"
        foil = cands[0]
        notes = dict(correct="Note: " + stmt, wrong=f"Note: {cue} {foil}.")
        noun = P["noun"].rstrip("s") if P["noun"] != "golfers" else "golfer"
        notes["irrelevant"] = IRREL[P["axis"]].format(noun=noun)
        prem = [s for k, a, b, s in P["facts"] if not re.search(rf"\b{re.escape(o)}\b", s)]
        if not prem:  # every premise mentions the anchor object: restate the (symmetric) object-list sentence
            prem = [P["list_sentence"]]
        notes["neutral"] = "Note: " + min(prem, key=lambda s: (abs(len(s) + 6 - len(notes["correct"])), s))
        L = {k: len(v) for k, v in notes.items()}
        checks = dict(syntax=all(v.startswith("Note: ") and v.endswith(".") for v in notes.values()), unit=True,
                      plausible=foil in P["objects"] and sol[foil] != r,
                      no_leak=((not re.search(rf"\b{re.escape(o)}\b", notes["neutral"]) or all(x in notes["neutral"] for x in P["objects"]))
                               and all(f"{pos_phrase(P['axis'], qr, P['n'])}" not in v
                                                                for v in (notes["correct"], notes["wrong"], notes["neutral"]))
                               and not any(stmt.rstrip(".") in op for op in P["options"])),
                      len_ratio=round(max(L.values()) / min(L.values()), 3))
        checks["len_ratio_ok"] = checks["len_ratio"] <= 1.5
        if not checks["no_leak"]:
            continue
        down = f"{cue_for(P, nxt[1])} {nxt[0]}."
        notes["len_chars"] = L
        anchor = dict(kind="logic_relation", derivation="", cue=cue, value=o, foil=foil, foil_rule="nearest_rank_object",
                      terminator=".", statement=stmt, masked=f"{cue} [MASK].", unit=None, unit_source="n/a", expr=None,
                      step_index=j, n_steps=len(derived), downstream=down, next_value=nxt[0],
                      next_is_final=nxt == (ans_obj, qr), provenance=f"bbh_ld propagation order {i} rule {rule}",
                      relation=dict(obj=o, rank=r, axis=P["axis"]), verified=True,
                      verifier="o1_logic: permutation enumeration (unique model = gold) + negation has 0 models")
        return anchor, notes, checks, dict(n_models=len(M), answer_obj=ans_obj), None
    return None, None, None, None, "no_derived_relation"


def ld_verify2(text, gold_letter, anchor):
    """independent audit path: token-level re-parse of the statements (no shared regexes), brute-force rank search,
    checks uniqueness, gold, anchor relation and that its negation is unsatisfiable."""
    stem, opt = text.split("\nOptions:\n")
    opts = [o[4:].strip() for o in opt.strip().split("\n")]
    body = stem.split(":", 1)[1]
    lst, rest = body.split(".", 1)
    names = [w.strip() for w in lst.replace(" and ", ",").split(",") if w.strip()]
    names = [" ".join(x.split()[1:]) if x.split()[0] in ("a", "an", "the") else x for x in names]
    n = len(names)
    cons = []
    for s in [x.strip() for x in rest.split(".") if x.strip()]:
        found = sorted([(s.find(nm), nm) for nm in names if re.search(rf"\b{re.escape(nm)}\b", s)], key=lambda t: t[0])
        low = s.lower()
        if len(found) == 2:
            a, b = found[0][1], found[1][1]
            if any(k in low for k in ("left of", "older than", "less expensive", "above")):
                cons.append(("<", a, b))
            elif any(k in low for k in ("right of", "newer than", "more expensive", "below")):
                cons.append(("<", b, a))
            else:
                return "unsupported", "unknown binary"
        elif len(found) == 1:
            r = _rank2(low, n)
            if r is None:
                return "unsupported", "unknown unary"
            cons.append(("=", found[0][1], r))
        else:
            return "unsupported", "statement objects"
    sols = []
    for perm in itertools.permutations(range(1, n + 1)):
        rk = dict(zip(names, perm))
        if all((rk[a] < rk[b]) if c == "<" else (rk[a] == b) for c, a, b in cons):
            sols.append(rk)
    if len(sols) != 1:
        return "ambiguous", f"{len(sols)} models"
    o, r = anchor["relation"]["obj"], anchor["relation"]["rank"]
    if sols[0].get(o) != r:
        return "unsupported", "anchor false"
    gi = "ABCDEFG".index(gold_letter)
    gobj = [nm for nm in names if re.search(rf"\b{re.escape(nm)}\b", opts[gi])]
    qr = _rank2(opts[gi].lower(), n)
    if not gobj or sols[0][gobj[0]] != qr:
        return "unsupported", "gold"
    if r == qr or any(anchor["statement"].rstrip(".").lower().endswith(x.lower()) for x in opts):
        return "leaking", "anchor is the queried position"
    if any(c == "=" and a == o and b == r for c, a, b in cons):
        return "leaking", "anchor stated"
    if anchor["foil"] == gobj[0]:
        return "leaking", "foil is answer"
    return "correct", "unique model; negation unsat"


def _rank2(low, n):
    words = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7}
    if "leftmost" in low or low.endswith("the oldest") or low.endswith("the cheapest") or low.endswith("finished first"):
        return 1
    if "rightmost" in low or low.endswith("the newest") or low.endswith("the most expensive") or low.endswith("finished last"):
        return n
    for w, k in words.items():
        if f"{w} from the left" in low or f"{w}-oldest" in low or f"{w}-cheapest" in low or low.endswith(f"finished {w}"):
            return k
        if f"{w} from the right" in low or f"{w}-newest" in low or f"{w}-most expensive" in low:
            return n + 1 - k
        if f"{w}-to-last" in low:
            return n + 1 - k if w != "second" else n - 1
    return None
