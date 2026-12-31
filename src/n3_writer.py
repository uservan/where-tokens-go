"""Phase N lane D, N3 natural-writer state accounting (CPU) on lane C's N2 synthetic S/D generations.

Reuses the Phase H H1 parser and exact token partition (src/h1_parse.py, unchanged; same audit status: swap coverage
exploratory (recall .895), pointer recall unverified) on every N2 synthetic writer trace
(outputs/phase_n/n2/gen/w_syn_{model}_p{P}.jsonl, world A, seed 14101). Per trace: explicit state coverage (present /
eligible updates 1..L-1; ambiguous upper bound), first-update tokens per step, repeated updates, wrong steps,
corrected steps, token buckets, correctness (original MC grader) and cap. Incremental by key; aggregates only.
  PYTHONPATH=src python src/n3_writer.py  -> outputs/phase_n/n3/writer_acct.jsonl
"""
import glob
import json
import os
import re

from n4_common import OUTN, append, load_jsonl

OUT = f"{OUTN}/n3"
_TOK = {}


def tok_of(m):
    if m not in _TOK:
        from transformers import AutoTokenizer
        from loops import MODELS as LM
        import h1_parse as H
        repo = LM[m]["repo"] if m in LM else "ByteDance/Ouro-2.6B-Thinking"
        t = AutoTokenizer.from_pretrained(repo, trust_remote_code=m != "ouro")
        _TOK[m] = (t, t(H.END[m], add_special_tokens=False)["input_ids"][0])
    return _TOK[m]


def grade(m, out, gold):
    from g_grade import extract, mc_pick
    p = extract(m, out)
    return p is not None and mc_pick(p, 4) == gold


def main():
    import h1_parse as H
    man = {r["qid"]: r for r in load_jsonl(f"{OUTN}/manifest/n_synth.jsonl")}
    os.makedirs(OUT, exist_ok=True)
    path = f"{OUT}/writer_acct.jsonl"
    done = {r["key"] for r in load_jsonl(path)}
    n = 0
    for f in sorted(glob.glob(f"{OUTN}/n2/gen/w_syn_*_p*.jsonl")):
        for r in load_jsonl(f):
            if r["key"] in done or r["qid"] not in man:
                continue
            m = r["model"]
            I = man[r["qid"]]
            A = I["worlds"]["A"]["states"]
            L = I["length"]
            tok, end = tok_of(m)
            try:
                a = H.account(m, tok, I["family"], I["inst"], A, r["out"], r["ids"], end, L)
            except Exception as e:  # parser failure is recorded, never dropped silently
                append(path, dict(key=r["key"], model=m, P=r["P"], qid=r["qid"], error=repr(e)[:200]))
                continue
            fu = a["fu_tok"]
            append(path, dict(key=r["key"], model=m, P=r["P"], qid=r["qid"], base=I["base"], family=I["family"], length=L,
                              split=I["split"], seed=r.get("seed"), correct=grade(m, r["out"], I["worlds"]["A"]["gold"]),
                              cap=r.get("finish") == "length" or not r.get("closed", True), n_gen=r.get("n_gen"),
                              n_reason_tok=a["n_reason_tok"], buckets=a["buckets"], eligible=a["eligible"],
                              present=a["present"], ambiguous=a["ambiguous"], cov_lo=a["cov_lo"], cov_hi=a["cov_hi"],
                              n_wrong=a["n_wrong"], n_repeats=a["n_repeats"], n_corrected=a["n_corrected"],
                              fu_tok={str(k): v for k, v in fu.items()},
                              first_tok_pos={str(k): v for k, v in a["first_tok_pos"].items()}))
            n += 1
    print(f"[n3 writer] {n} new traces")


if __name__ == "__main__":
    main()
