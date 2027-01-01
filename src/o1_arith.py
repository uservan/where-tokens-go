"""O1 arithmetic anchors: executable derivations from reference solutions / equations (lane B).

Sources of the reference derivation (never guessed):
  gsm8k  reference-solution calculator annotations  <<a*b=c>>  (in line order)
  svamp  `Equation` expression tree                    (post-order of operator nodes)
  asdiv  `formula` expression tree (unit annotations stripped; comparisons / unknowns / multi-formula rejected)
  mawps  Calc-MAWPS `expression` tree (the gadget `chain` is the independent second path used by the audit)
Each step is evaluated exactly with fractions.Fraction and must reproduce the recorded step value and the gold answer.

Anchor rule (frozen order = step order): the earliest step that
  * is not the final step and feeds a later dependent step (tree parent / later annotation using its value),
  * has a terminating decimal value (<= 4 decimals), != final answer,
  * whose value and foil are not visible as numbers in the question (digits or number words) or in the derivation,
  * has a unit (reference text after the value for gsm8k; formula annotation for asdiv; otherwise the noun-phrase
    heuristic below, recorded as unit_source = np_heuristic),
  * has a plausible foil and notes that pass the note checks.
"""
import ast
import re
from fractions import Fraction

WORDNUM = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
    "eighteen nineteen twenty".split())}
WORDNUM.update(thirty=30, forty=40, fifty=50, sixty=60, seventy=70, eighty=80, ninety=90, hundred=100, thousand=1000,
               dozen=12, half=Fraction(1, 2), twice=2, double=2, triple=3, thrice=3, quarter=Fraction(1, 4))
STOP = set("""a an the and or but of in on at to for with from by into onto each per every apiece that which who whom
whose this these those was were is are be been being has have had did does do will would can could should may might must
he she it they we you i his her its their our your him them us me if then than when while as how many much what more less
fewer left total altogether all some so also there here not no yes now after before during over under about around only
just still again already later each long old tall wide high deep away apart late early""".split())
OPS = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b, "/": lambda a, b: a / b}
OPW = {"+": "+", "-": "-", "*": "*", "/": "/"}


# ---------------------------------------------------------------- numbers
def frac(s):
    s = str(s).replace(",", "").strip()
    if re.fullmatch(r"-?\d+/\d+", s):
        a, b = s.split("/")
        return Fraction(int(a), int(b))
    return Fraction(s)


def terminating(v, places=4):
    return (v * 10 ** places).denominator == 1


def fmt(v):
    """canonical value string: integer, or trimmed decimal (terminating values only)."""
    if v.denominator == 1:
        return str(v.numerator)
    if not terminating(v):
        return f"{v.numerator}/{v.denominator}"
    s = f"{float(v):.4f}".rstrip("0").rstrip(".")
    return s


def _hyphen_nums(t):
    out = []
    for m in re.finditer(r"\b(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)-(one|two|three|four|five|six|seven|eight|nine)\b",
                         t.lower()):
        out.append((m.start(), m.end(), Fraction(WORDNUM[m.group(1)] + WORDNUM[m.group(2)])))
    return out


def text_numbers(text):
    """all numbers mentioned in text (digits incl. decimals/commas, fractions a/b, number words)."""
    out = set()
    t = text.replace(",", "")
    for m in re.finditer(r"(?<![\w.])(\d+(?:\.\d+)?)(?:\s*/\s*(\d+))?", t):
        try:
            out.add(Fraction(m.group(1)) / (Fraction(m.group(2)) if m.group(2) else 1))
            out.add(Fraction(m.group(1)))
            if m.group(2):
                out.add(Fraction(m.group(2)))
        except (ValueError, ZeroDivisionError):
            pass
    for w in re.findall(r"[a-z]+", t.lower()):
        if w in WORDNUM:
            out.add(Fraction(WORDNUM[w]))
    for _, _, v in _hyphen_nums(t):
        out.add(v)
    return out


# ---------------------------------------------------------------- expression trees
class Node:
    __slots__ = ("op", "left", "right", "val", "text", "idx")

    def __init__(self, op=None, left=None, right=None, val=None, text=None):
        self.op, self.left, self.right, self.val, self.text, self.idx = op, left, right, val, text, None

    def leaf(self):
        return self.op is None


def parse_expr(s):
    """recursive-descent parser for + - * / ( ) and decimal numbers -> Node (exact Fraction values)."""
    toks = re.findall(r"\d+\.\d+|\d+|[-+*/()]", s.replace(" ", ""))
    if "".join(toks) != s.replace(" ", ""):
        raise ValueError("bad token")
    pos = [0]

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else None

    def eat():
        pos[0] += 1
        return toks[pos[0] - 1]

    def atom():
        t = peek()
        if t == "(":
            eat()
            n = expr()
            if eat() != ")":
                raise ValueError("paren")
            return n
        if t == "-":
            raise ValueError("unary minus")
        if t is None or not re.fullmatch(r"\d+(\.\d+)?", t):
            raise ValueError("atom")
        eat()
        return Node(val=Fraction(t), text=t)

    def term():
        n = atom()
        while peek() in ("*", "/"):
            op = eat()
            n = Node(op, n, atom())
        return n

    def expr():
        n = term()
        while peek() in ("+", "-"):
            op = eat()
            n = Node(op, n, term())
        return n

    n = expr()
    if pos[0] != len(toks):
        raise ValueError("trailing")
    evaluate(n)
    return n


def evaluate(n):
    if n.leaf():
        return n.val
    a, b = evaluate(n.left), evaluate(n.right)
    if n.op == "/" and b == 0:
        raise ZeroDivisionError
    n.val = OPS[n.op](a, b)
    return n.val


def postorder(n, out=None):
    out = [] if out is None else out
    if not n.leaf():
        postorder(n.left, out)
        postorder(n.right, out)
        n.idx = len(out)
        out.append(n)
    return out


def parent_map(root):
    par = {}

    def walk(n):
        if not n.leaf():
            for c in (n.left, n.right):
                par[id(c)] = n
                walk(c)
    walk(root)
    return par


def step_expr(n):
    """display expression of one step: operand values (leaf text or earlier step value)."""
    f = lambda c: fmt(c.val)
    return f"{f(n.left)} {OPW[n.op]} {f(n.right)}"


def ast_eval(s):
    """independent float evaluator (audit second path): Python ast over + - * / only."""
    def ev(x):
        if isinstance(x, ast.Expression):
            return ev(x.body)
        if isinstance(x, ast.Constant) and isinstance(x.value, (int, float)):
            return float(x.value)
        if isinstance(x, ast.BinOp) and type(x.op) in (ast.Add, ast.Sub, ast.Mult, ast.Div):
            a, b = ev(x.left), ev(x.right)
            return {ast.Add: a + b, ast.Sub: a - b, ast.Mult: a * b, ast.Div: a / b if b else float("nan")}[type(x.op)]
        raise ValueError("bad node")
    return ev(ast.parse(s, mode="eval"))


# ---------------------------------------------------------------- units (noun-phrase heuristic)
def singular(w):
    w = w.lower()
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith(("ches", "shes", "xes", "sses")):
        return w[:-2]
    if w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        return w[:-1]
    return w


def mentions(question):
    """-> list of (value, unit_phrase or None, sentence) for every number mention in the question."""
    out = []
    for sent in sentences(re.sub(r"(?<=\d),(?=\d)", "", question)):
        toks = re.findall(r"\d+(?:\.\d+)?|[A-Za-z][A-Za-z'\-]*|[^\sA-Za-z\d]", sent)
        for i, t in enumerate(toks):
            v = None
            hy = _hyphen_nums(t)
            if hy and hy[0][0] == 0 and hy[0][1] == len(t):
                v = hy[0][2]
            elif re.fullmatch(r"\d+(?:\.\d+)?", t):
                v = Fraction(t)
            elif t.lower() in WORDNUM and t.lower() not in ("half", "twice", "double", "triple", "thrice", "quarter", "hundred",
                                                             "thousand", "dozen", "one"):
                v = Fraction(WORDNUM[t.lower()])
            elif t.lower() == "one" and i + 1 < len(toks) and toks[i + 1].lower() not in STOP and toks[i + 1].isalpha():
                v = Fraction(1)
            if v is None:
                continue
            if (i + 1 < len(toks) and toks[i + 1] == ":") or (i > 0 and toks[i - 1] == ":"):
                continue  # clock times (9:45)
            words = []
            j0 = i + 1
            if j0 < len(toks) and toks[j0].lower() in ("more", "fewer", "less", "extra", "additional", "new", "other"):
                j0 += 1  # comparative / additive: '6 fewer yellow envelopes than' -> yellow envelopes
            for u in toks[j0:j0 + 3]:
                if not re.fullmatch(r"[A-Za-z][A-Za-z'\-]+", u) or u.lower() in STOP or u.lower() in WORDNUM:
                    break
                words.append(u.lower())
            out.append((v, " ".join(words) if words else None, sent))
    return out


RATE = re.compile(r"\b(each|per|every|apiece|an hour|a day|a week|a month|a year|an? [a-z]+ each)\b", re.I)


def plural(w):
    if w.endswith(("s", "x", "ch", "sh")):
        return w + "es" if not w.endswith("s") else w
    if w.endswith("y") and w[-2:-1] not in "aeiou":
        return w[:-1] + "ies"
    if w.endswith("f"):
        return w[:-1] + "ves"
    return w + "s"


def leaf_unit(v, question, ment):
    """(unit phrase, is_rate, rate_of) of a leaf value: unique over its mentions; (None, ..) if absent,
    ("AMBIG", ..) if its mentions carry different units. rate_of = noun after each/per/every in the mention sentence."""
    hits = [(u, s) for x, u, s in ment if x == v]
    us = {u for u, _ in hits if u}
    rate = any(RATE.search(s) for _, s in hits)
    ro = None
    for _, s in hits:
        m = re.search(r"\b(?:each|per|every|a|an)\s+([a-z]+)\b", s.lower()[s.lower().find(str(v)) if str(v) in s else 0:])
        if m and m.group(1) not in STOP:
            ro = m.group(1)
            break
    if not hits:
        return "ABSENT", False, None  # implicit constant (not mentioned as a number)
    if len(us) == 1:
        return next(iter(us)), rate, ro
    if not us:
        return None, rate, ro
    heads = {singular(u.split()[-1]) for u in us}
    if len(heads) == 1:
        return sorted(us, key=len)[0].split()[-1], rate, ro
    return "AMBIG", False, None


def node_units(root, question, leaf_override=None):
    """bottom-up unit assignment (np_heuristic); returns {id(node): unit or None}. leaf_override: {id(leaf): unit}
    from formula annotations (compound units 'cent/quarter' cancel under *)."""
    ment = mentions(question)
    U, R, RO = {}, {}, {}

    def head(u):
        return singular(u.split()[-1].split("/")[-1])

    def walk(n):
        if n.leaf():
            if leaf_override and leaf_override.get(id(n)):
                U[id(n)], R[id(n)], RO[id(n)] = leaf_override[id(n)], False, None
            else:
                U[id(n)], R[id(n)], RO[id(n)] = leaf_unit(n.val, question, ment)
            return
        walk(n.left)
        walk(n.right)
        ua, ub = U[id(n.left)], U[id(n.right)]
        ra, rb = R[id(n.left)], R[id(n.right)]
        u = None
        absent_a, absent_b = ua == "ABSENT", ub == "ABSENT"
        if n.op in "+-" and (absent_a or absent_b):
            ua = ub = "AMBIG"  # an implicit addend has no recoverable unit
        if n.op in "*/" and (absent_a or absent_b):
            c = n.right.val if absent_b else n.left.val
            mult = {Fraction(2): ("twice", "double", "half", "two times"), Fraction(3): ("triple", "thrice", "three times"),
                    Fraction(4): ("quarter", "four times"), Fraction(1, 2): ("half",)}
            if not any(w in question.lower() for w in mult.get(c, ())):
                ua = ub = "AMBIG"  # unmentioned constant (e.g. 7 days/week): a unit conversion, unit not recoverable
        if absent_a and ua != "AMBIG":
            ua = None
        if absent_b and ub != "AMBIG":
            ub = None
        if "AMBIG" in (ua, ub):
            u = None
        elif ua and "/" in ua and ub and n.op == "*" and singular(ua.split("/")[1]) == singular(ub):
            u = ua.split("/")[0]
        elif ub and "/" in ub and ua and n.op == "*" and singular(ub.split("/")[1]) == singular(ua):
            u = ub.split("/")[0]
        elif n.op in "+-":
            if ua and ub and head(ua) == head(ub):
                u = ua if ua == ub else ua.split()[-1]
            elif ua and ub is None and n.right.leaf():
                u = ua  # elided unit ('spent 19 on', '21 more')
            elif ub and ua is None and n.left.leaf():
                u = ub
        elif n.op == "*":
            if ua and not ub and n.right.leaf():
                u = ua  # scaling by an implicit constant / unitless factor
            elif ub and not ua and n.left.leaf():
                u = ub
            elif ua and ub and (ra != rb):
                u = ua if ra else ub
        else:  # "/"
            if ua and not ub and n.right.leaf():
                u = ua
            elif ua and ub and head(ua) != head(ub):
                if singular(ua.split()[-1]) in [singular(w) for w in ub.split()[:-1]]:
                    u = ub.split()[-1]  # price: 45 dollars / 5 (dollar games) -> games
                else:
                    u = f"{ua} per {head(ub)}"
            elif ua and ub and n.right.leaf() and RO.get(id(n.right)):
                u = plural(RO[id(n.right)])  # 54 games / 8 (games into each box) -> boxes
        U[id(n)], R[id(n)], RO[id(n)] = u, False, None
    walk(root)
    return {k: (None if v in ("AMBIG", "ABSENT") else v) for k, v in U.items()}


# ---------------------------------------------------------------- foils and notes
def foil_for(a, b, op, value, final, visible):
    """deterministic plausible foil: other operator on the same operands, then small offsets."""
    cands = []
    for o in ("+", "-", "*", "/"):
        if o != op:
            try:
                cands.append(("op_swap:" + o, OPS[o](a, b)))
            except ZeroDivisionError:
                pass
    cands += [("op_swap:rev-", b - a)] if op == "-" else []
    step = 10 if abs(value) >= 100 else (2 if abs(value) >= 10 else 1)
    cands += [("offset:+%d" % step, value + step), ("offset:-%d" % step, value - step), ("offset:+1", value + 1),
              ("offset:-1", value - 1)]

    def ok(v):
        return (v != value and v != final and v not in visible and v > 0 and terminating(v, 2)
                and (value.denominator != 1 or v.denominator == 1) and (abs(v) <= 10 * abs(value) + 10))
    same_len = [(r, v) for r, v in cands if ok(v) and len(fmt(v)) == len(fmt(value))]
    anyok = [(r, v) for r, v in cands if ok(v)]
    pick = (same_len or anyok or [(None, None)])[0]
    return pick


ABBR = re.compile(r"\b(Mrs|Mr|Ms|Dr|St|Jr|Sr|vs|etc|No)\.$")


def sentences(text):
    parts, cur = [], ""
    for p in re.split(r"(?<=[.?!])\s+", text.strip()):
        cur = (cur + " " + p) if cur else p
        if not ABBR.search(cur):
            parts.append(cur.strip())
            cur = ""
    if cur:
        parts.append(cur.strip())
    return [x for x in parts if x]


SUBORD = set("if when but and for then so because after before while although though since unless until or as".split())


def neutral_note(question, target_len, banned, operands=()):
    """restatement of a visible quantity: 'Note: The problem gives <n> <unit phrase>.' using a mentioned number with its
    noun phrase (preferring non-operands of the anchor), closest in length; fallback: a full declarative sentence."""
    c1 = []
    for v, u, _ in mentions(question):
        if u and v not in banned:
            c1.append((v in operands, f"Note: The problem gives {fmt(v)} {u}."))
    if c1:
        best = min(c1, key=lambda t: (t[0], abs(len(t[1]) - target_len), t[1]))
        if abs(len(best[1]) - target_len) <= target_len * .5:
            return best[1]
    return neutral_sentence(question, target_len, banned)


def neutral_sentence(question, target_len, banned):
    """restatement of a visible fact: the question sentence (or comma clause) closest in length to the target, that
    states a fact (no question mark) and contains no banned number."""
    cands = []
    for s in sentences(question):
        if s.endswith("?"):
            continue
        for c in [s]:
            c = c.rstrip(".").strip()
            if c.split()[0].lower() in SUBORD:
                continue
            if not c or text_numbers(c) & banned:
                continue
            c = c[0].upper() + c[1:]
            cands.append("Note: " + c + ".")
    if not cands:
        return None
    return min(cands, key=lambda c: (abs(len(c) - target_len), c))


def irrelevant_note(op, avoid, target_len, seed):
    """true, non-informative arithmetic identity of the same type (same operator), length-matched, on numbers absent
    from the problem (and != value, foil, answer)."""
    import random
    rng = random.Random(seed)
    best = None
    for _ in range(400):
        a, b = rng.randint(2, 99), rng.randint(2, 20)
        if op == "-" and a <= b:
            a, b = b + a, b
        if op == "/":
            a = a * b
        c = OPS[op](Fraction(a), Fraction(b))
        if {Fraction(a), Fraction(b), c} & avoid:
            continue
        s = f"Note: {a} {op} {b} = {fmt(c)} in general."
        if best is None or abs(len(s) - target_len) < abs(len(best) - target_len):
            best = s
        if abs(len(s) - target_len) <= 1:
            break
    return best


NOTE_RE = re.compile(r"^Note: (\d+(?:\.\d+)?) ([-+*/]) (\d+(?:\.\d+)?) = (\d+(?:\.\d+)?) (.+)\.$")


def check_notes(notes, value, foil, final, unit, visible):
    c = {}
    m1, m2 = NOTE_RE.match(notes["correct"]), NOTE_RE.match(notes["wrong"])
    c["syntax"] = bool(m1 and m2 and notes["neutral"].startswith("Note: ") and notes["neutral"].endswith(".")
                       and notes["irrelevant"].startswith("Note: ") and notes["irrelevant"].endswith("in general."))
    c["unit"] = bool(m1 and m2 and m1.group(5) == unit == m2.group(5) and re.search(r"[a-z]", unit or ""))
    c["plausible"] = bool(m1 and m2 and frac(m1.group(4)) == value and frac(m2.group(4)) == foil and foil > 0
                          and OPS[m1.group(2)](frac(m1.group(1)), frac(m1.group(3))) == value)
    nums = {k: text_numbers(v) for k, v in notes.items()}
    ir = NOTE_RE.sub("", "")  # noqa: F841
    leak = (final in nums["correct"] or final in nums["wrong"] or final in nums["neutral"] or final in nums["irrelevant"]
            or (nums["neutral"] & {value, foil}) or (nums["irrelevant"] & ({value, foil} | visible)))
    c["no_leak"] = not leak
    L = {k: len(v) for k, v in notes.items()}
    c["len_ratio"] = round(max(L.values()) / max(1, min(L.values())), 3)
    c["len_ratio_ok"] = c["len_ratio"] <= 1.5
    return c, L


# ---------------------------------------------------------------- step sources
def steps_from_tree(root):
    """-> list of step dicts in post-order; each with expr, value, node, parent index."""
    nodes = postorder(root)
    par = parent_map(root)
    out = []
    for n in nodes:
        p = par.get(id(n))
        out.append(dict(expr=step_expr(n), value=n.val, op=n.op, a=n.left.val, b=n.right.val, node=n,
                        parent=None if p is None else p.idx))
    return out


def gsm8k_steps(solution):
    """calculator annotations -> steps with the reference unit (text after the printed value on the same line)."""
    out = []
    for li, line in enumerate(solution.split("\n")):
        for m in re.finditer(r"<<([^=<>]+)=([^<>]+)>>", line):
            expr, res = m.group(1).strip(), m.group(2).strip()
            after = line[m.end():]
            before = line[:m.start()]
            ma = re.match(r"\s*\$?\s*[\d.,]+\s*(%?)\s*([A-Za-z][A-Za-z'\-]*(?:\s+[A-Za-z][A-Za-z'\-]*)?)?", after)
            unit = None
            if ma:
                words = [w for w in (ma.group(2) or "").split() if w.lower() not in STOP]
                ws = []
                for w in (ma.group(2) or "").split():
                    if w.lower() in STOP:
                        break
                    ws.append(w.lower())
                unit = " ".join(ws) if ws else None
                if ma.group(1) == "%":
                    unit = "percent"
                del words
            if re.search(r"\$\s*$", before) or re.match(r"\s*\$", after):
                unit = "dollars"
            out.append(dict(expr_raw=expr, res_raw=res, unit=unit, line=li, line_text=line))
    return out


def clean_gsm_line(s):
    return re.sub(r"<<[^<>]*>>", "", s).strip()


# ---------------------------------------------------------------- anchor construction
def _statement(expr, v, unit):
    return f"{expr} = {fmt(v)}" + (f" {unit}" if unit else "") + "."


def build_anchor(question, steps, final, provenance, seed, unit_source):
    """steps: list of dict(expr, value, op, a, b, unit, parent, deps) in frozen order; parent = index of the first later
    dependent step (None for the final step). Returns (anchor, notes, checks, None) or (None, None, None, reason)."""
    qnums = text_numbers(question)
    reasons = []
    for k, s in enumerate(steps):
        if s["parent"] is None:
            reasons.append("final_step")
            continue
        v = s["value"]
        deriv_lines = [_statement(t["expr"], t["value"], t.get("unit")) for t in steps[:k]]
        derivation = "\n".join(deriv_lines)
        visible = qnums | text_numbers(derivation)
        why = None
        if not terminating(v):
            why = "non_terminating"
        elif v == final:
            why = "value_is_final_answer"
        elif v in visible:
            why = "value_visible"
        elif v <= 0:
            why = "nonpositive_value"
        elif not s.get("unit") or "/" in s["unit"]:
            why = "no_unit"
        elif final in text_numbers(derivation):
            why = "final_in_derivation"
        if why:
            reasons.append(why)
            continue
        rule, foil = foil_for(s["a"], s["b"], s["op"], v, final, visible)
        if foil is None:
            reasons.append("no_foil")
            continue
        unit = s["unit"]
        cue = f"{s['expr']} ="
        statement = _statement(s["expr"], v, unit)
        p = steps[s["parent"]]
        downstream = _statement(p["expr"], p["value"], p.get("unit"))
        notes = dict(correct="Note: " + statement, wrong="Note: " + _statement(s["expr"], foil, unit))
        banned = {v, foil, final}
        notes["neutral"] = neutral_note(question, len(notes["correct"]), banned, (s["a"], s["b"]))
        notes["irrelevant"] = irrelevant_note(s["op"], visible | banned | {p["value"]}, len(notes["correct"]), seed)
        if not notes["neutral"] or not notes["irrelevant"]:
            reasons.append("no_neutral_note" if not notes["neutral"] else "no_irrelevant_note")
            continue
        checks, L = check_notes(notes, v, foil, final, unit, visible)
        if not all(checks[x] for x in ("syntax", "unit", "plausible", "no_leak")):
            reasons.append("note_check:" + ",".join(x for x in ("syntax", "unit", "plausible", "no_leak") if not checks[x]))
            continue
        notes["len_chars"] = L
        anchor = dict(kind="arith_equation", derivation=derivation, cue=cue, value=fmt(v), foil=fmt(foil),
                      foil_rule=rule, terminator=f" {unit}.", statement=statement,
                      masked=f"{cue} [MASK] {unit}.", unit=unit, unit_source=s.get("unit_source", unit_source),
                      expr=s["expr"], step_index=k, n_steps=len(steps), downstream=downstream,
                      next_value=fmt(p["value"]), next_is_final=s["parent"] == len(steps) - 1 and p["value"] == final,
                      provenance=f"{provenance} step {k}", verified=True,
                      verifier="o1_arith: exact Fraction re-evaluation of every step + gold check + dependency to final step")
        return anchor, notes, checks, None
    return None, None, None, (reasons[0] if len(set(reasons)) == 1 else "no_valid_step:" + ",".join(dict.fromkeys(reasons)))


def tree_steps(root, question, leaf_units=None):
    return multi_tree_steps([(root, leaf_units)], question)


def multi_tree_steps(parts, question):
    """parts: [(root, {id(leaf): unit})] in reference order. Steps = concatenated post-order operator nodes; the root
    of an earlier part feeds the first later step that uses its value as a direct operand."""
    steps = []
    for root, ov in parts:
        U = node_units(root, question, ov)
        base = len(steps)
        for s in steps_from_tree(root):
            s["unit"] = U.get(id(s["node"]))
            s["parent"] = None if s["parent"] is None else s["parent"] + base
            s["part_root"] = s["node"] is root
            steps.append(s)
    for i, s in enumerate(steps):
        if s["parent"] is None and i < len(steps) - 1:
            s["parent"] = next((j for j in range(i + 1, len(steps)) if s["value"] in (steps[j]["a"], steps[j]["b"])), None)
    # required: must reach the last step
    reach = {len(steps) - 1}
    for i in range(len(steps) - 2, -1, -1):
        if steps[i]["parent"] in reach:
            reach.add(i)
    for i, s in enumerate(steps):
        if i not in reach:
            s["parent"] = None
    return steps


def _close(v, gold_s):
    g = frac(gold_s)
    if v == g:
        return True
    d = len(gold_s.split(".")[1]) if "." in gold_s else 0
    return d > 0 and abs(v - g) <= Fraction(1, 2 * 10 ** d)


def annotated_part(raw):
    """'1.2 (dollar) * 100 (cent/dollar)' -> (root, {id(leaf): unit})."""
    units, order = [], []
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(\(\s*([A-Za-z][A-Za-z /\-.']*)\))?", raw):
        order.append(m.group(3).strip().lower() if m.group(3) else None)
    expr = re.sub(r"\(\s*[A-Za-z][A-Za-z /\-.']*\)", " ", raw)
    root = parse_expr(expr.strip())
    leaves = _leaves(root)
    ov = {}
    if len(leaves) == len(order):
        for lf, u in zip(leaves, order):
            if u:
                ov[id(lf)] = u
    del units
    return root, ov


def asdiv_steps(formula, question, gold_s):
    """ASDiv `formula` (possibly several ';'-separated equations) -> steps. Raises ValueError(reason)."""
    f = formula.strip().rstrip(";")
    if re.search(r"(^|;)\s*[a-z]\s*:|[<>]|\br\d|LCM|GCD|\d\s*:\s*\d|%|\^|sqrt", f):
        raise ValueError("formula_shape")
    parts = []
    for part in f.split(";"):
        if part.count("=") != 1:
            raise ValueError("formula_shape")
        lhs, rhs = part.split("=")
        rv = re.sub(r"\(.*?\)|[A-Za-z].*$", "", rhs).strip()
        if not re.fullmatch(r"-?\d+(\.\d+)?(/\d+)?", rv):
            raise ValueError("formula_shape")
        if re.search(r"[A-Za-z]", re.sub(r"\(\s*[A-Za-z][A-Za-z /\-.']*\)", "", lhs)):
            raise ValueError("unknown_in_formula")
        root, ov = annotated_part(lhs)
        if root.leaf():
            raise ValueError("trivial_part")
        if not _close(root.val, rv):
            raise ValueError("part_mismatch")
        parts.append((root, ov))
    if not _close(parts[-1][0].val, gold_s):
        raise ValueError("gold_mismatch")
    return multi_tree_steps(parts, question)


def gsm8k_anchor(question, solution, gold, seed):
    raw = gsm8k_steps(solution)
    if len(raw) < 2:
        return None, None, None, "single_step"
    steps = []
    for r in raw:
        try:
            n = parse_expr(r["expr_raw"].replace("x", "*"))
        except Exception:  # noqa: BLE001
            return None, None, None, "unparsable_annotation"
        try:
            res = frac(r["res_raw"])
        except Exception:  # noqa: BLE001
            return None, None, None, "unparsable_result"
        if n.val != res:
            return None, None, None, "annotation_mismatch"
        if n.leaf():
            return None, None, None, "trivial_annotation"
        ops = postorder(n)
        expr = " ".join(re.findall(r"\d+\.\d+|\d+|[-+*/()]", r["expr_raw"].replace("x", "*")))
        top = ops[-1]
        steps.append(dict(expr=expr, value=res, op=top.op if len(ops) == 1 else None, a=top.left.val, b=top.right.val,
                          unit=r["unit"], unit_source="reference_text", leaves={x.val for x in _leaves(n)}))
    if steps[-1]["value"] != gold:
        return None, None, None, "last_annotation_not_gold"
    # dependency: a step feeds the first later step that uses its value as an operand; must reach the final step
    for i, s in enumerate(steps):
        s["parent"] = next((j for j in range(i + 1, len(steps)) if s["value"] in steps[j]["leaves"]), None)
    reach = {len(steps) - 1}
    for i in range(len(steps) - 2, -1, -1):
        uses = [j for j in range(i + 1, len(steps)) if steps[i]["value"] in steps[j]["leaves"]]
        if any(j in reach for j in uses):
            reach.add(i)
    for i, s in enumerate(steps):
        if i not in reach and s["parent"] is not None:
            s["parent"] = None  # not required for the final answer
        if s["op"] is None:
            s["unit"] = None  # multi-operator annotation: not a single equation (skipped by build_anchor via no_unit)
    return build_anchor(question, steps, gold, "gsm8k reference calculator annotation", seed, "reference_text")


def _leaves(n):
    return [n] if n.leaf() else _leaves(n.left) + _leaves(n.right)
