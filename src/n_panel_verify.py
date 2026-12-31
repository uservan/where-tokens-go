"""Phase N independent intermediate-state verifier for H2 synthetic instances.

Re-derives EVERY state (0..L) from the rendered prompt text alone (regex parsing + its own simulator; no generator
code, no stored instance fields), in the same string format as g2_tasks.val_str, and checks it against the stored
world states, answer, gold label and the counterfactual (world B: midpoint and answer both changed).
"""
import re

LAB = "ABCD"


def _q(text):
    return text.split("\n\n", 1)[1].rsplit("\n\n", 1)[0]


def options_from_text(text):
    return re.findall(r"^\(([A-D])\) (.+)$", text.rsplit("\n\n", 1)[1], re.M)


def states_from_text(fam, text):
    q = _q(text)
    if fam == "modaff":
        m = re.search(r"(?:Start with x =|holds the number) (\d+)", q)
        x = int(m.group(1))
        ops = [(int(a), int(b)) for a, b in re.findall(r"^Step \d+: replace x by \((\d+) \* x \+ (\d+)\) mod 97\.$", q, re.M)]
        out = [str(x)]
        for a, b in ops:
            x = (a * x + b) % 97
            out.append(str(x))
        return out, out[-1]
    if fam == "swap":
        init = re.findall(r"box (\d) holds the (\w+)", q)
        box = [None] * 5
        for i, o in init:
            box[int(i) - 1] = o
        fmt = lambda b: ", ".join(f"box {i + 1}: {o}" for i, o in enumerate(b))
        out = [fmt(box)]
        for i, j in re.findall(r"^Step \d+: swap the contents of box (\d) and box (\d)\.$", q, re.M):
            i, j = int(i) - 1, int(j) - 1
            box[i], box[j] = box[j], box[i]
            out.append(fmt(box))
        p = int(re.findall(r"box (\d) (?:after step|contain\?)", q)[-1]) - 1
        return out, box[p]
    if fam == "pointer":
        tab = {}
        for k, v in re.findall(r"^(\w+) -> (\w+)$", q, re.M):
            assert k not in tab, "duplicate key"
            tab[k] = v
        k = re.search(r"(?:Start at key|Beginning with) (\w+)", q).group(1)
        n = int(re.search(r"(?:the arrow|the mapping) (\d+) times", q).group(1))
        out = [k]
        for _ in range(n):
            k = tab[k]
            out.append(k)
        return out, k
    if fam == "bool":
        first = re.search(r"^(?:We know that )?(\w+) is (true|false)\.", q, re.M)
        val = first.group(2) == "true"
        cur = first.group(1)
        out = ["true" if val else "false"]
        for a, x, b, y, a2, x2, b2, y2 in re.findall(
                r"^Rule \d+: if (\w+) is (true|false) then (\w+) is (true|false), and if (\w+) is (true|false) then (\w+) is (true|false)\.$",
                q, re.M):
            assert a == a2 == cur and b == b2 and x != x2, "rule chain"
            val = (y == "true") if val == (x == "true") else (y2 == "true")
            cur = b
            out.append("true" if val else "false")
        last = re.search(r"(?:Is|value of) (\w+)(?: true or false)?\?", q).group(1)
        assert last == cur, "query is the chain end"
        return out, out[-1]
    raise KeyError(fam)


def verify_instance(r):
    """-> None if every check passes, else a short reason."""
    fam, L = r["family"], r["length"]
    got = {}
    for w in ("A", "B"):
        W = r["worlds"][w]
        try:
            st, ans = states_from_text(fam, W["prompt_text"])
        except Exception as e:  # noqa: BLE001
            return f"parse_{w}:{type(e).__name__}"
        if len(st) != L + 1:
            return f"n_states_{w}"
        if st != W["states"]:
            return f"states_{w}"
        if ans != W["answer"]:
            return f"answer_{w}"
        if st[L // 2] != W["mid"]:
            return f"mid_{w}"
        opts = options_from_text(W["prompt_text"])
        if [o for _, o in opts].count(ans) != 1 or dict(opts).get(W["gold"]) != ans:
            return f"gold_{w}"
        got[w] = (st, ans, [o for _, o in opts])
    if got["A"][2] != got["B"][2]:
        return "options_differ"
    if got["A"][0][L // 2] == got["B"][0][L // 2]:
        return "cf_mid_same"
    if got["A"][1] == got["B"][1]:
        return "cf_answer_same"
    if r["worlds"]["A"]["gold"] == r["worlds"]["B"]["gold"]:
        return "cf_label_same"
    return None
