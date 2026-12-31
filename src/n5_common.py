"""Phase N5 (lane E) shared constants, arms, keys and panel adapters (docs/phase-n-cross-model-evidence.md, N5).

Private data (prefix / suffix token ids, vectors) under outputs/phase_n/n5 and outputs/phase_n/manifest; aggregates,
figures and docs under results/phase_n/. Keys: sha([CFG, model revision, ...]) - runners skip keys already written.
"""
import hashlib
import json
import os

from jkl_common import REV, append_jsonl, done_keys, h256, load_jsonl, wcsv, wjsonl  # noqa: F401

CFG = "phase-n5-v1"
OUT = "outputs/phase_n/n5"
MAN = "outputs/phase_n/manifest"
RES = "results/phase_n"
RES5 = f"{RES}/n5"
LOG = "outputs/phase_i/logs/i.log"
PREFIX_TOK = 64                 # live D prefix: 64 generated (reasoning) tokens after the prompt
N_SITES = 32                    # core: 32 consecutive prediction sites, step 0 = last prefix token
CAP = 2048
CAP_LONG = 4096
WRITER_SEED = 14101             # Phase N writer seed (own HF prefix generation if lane C has no D-writer trace)
ROW_SEEDS = (14102, 14103)      # Phase N reader seeds = the two suffix seeds (common random numbers across arms)
CAPS = (512, 1024, 2048)
NAT_PER_SET = 40
MODELS = ("dory", "ouro", "tml")
VALIDATED = {"dory": "dory_fp32_hf_packed", "ouro": "ouro_fp32_hf_packed_static"}  # N5 runtime strings (validation variant)


def sha(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True).encode()).hexdigest()[:16]


def key(**kw):
    return sha([CFG, REV.get(kw.get("model"))] + [[k, kw[k]] for k in sorted(kw)])


def gen_seed(*parts):
    return int(sha([CFG, *parts])[:7], 16)


def sub_frac(qid, salt, mod):
    """frozen hash subset (independent of outcomes)."""
    return int(h256(salt, qid)[:8], 16) % mod == 0


def sub25(qid):
    return sub_frac(qid, "n5_sub25", 4)


def sub10(qid):
    return sub_frac(qid, "n5_sub10", 10)


def lane_done(tag):
    return os.path.exists(LOG) and f"[i] {tag} all done" in open(LOG).read()


# ------------------------------------------------------------------------------------------------- arms
def consec(n, start=0):
    return frozenset(range(start, start + n))


DISPERSED = frozenset(range(0, 128, 4))  # 32 sites spread over 128 steps


def arm_specs(block, split):
    """-> list of (arm name, spec). spec: kind native|edit, alpha, dir u|random|donor, sites, normpres, fixed, rscale."""
    E = lambda **k: {**dict(kind="edit", alpha=1.0, dir="u"), **k}
    core = [("native", dict(kind="native", alpha=0.0, sites=frozenset())),
            ("identity", E(alpha=0.0, sites=consec(N_SITES))),
            ("rollback32", E(sites=consec(N_SITES))),
            ("random32", E(dir="random", sites=consec(N_SITES)))]
    if block in ("core", "nat", "long"):
        arms = list(core)
        if block == "core" and split == "dev":  # dev only: random at larger norms for immediate-JS matching
            arms += [(f"random32_x{s}", E(dir="random", sites=consec(N_SITES), rscale=float(s))) for s in (2, 4, 8)]
        return arms
    if block == "dose":
        return [core[0],
                ("rollback1", E(sites=consec(1))), ("random1", E(dir="random", sites=consec(1))),
                ("rollback8", E(sites=consec(8))), ("random8", E(dir="random", sites=consec(8))),
                ("rollback128", E(sites=consec(128))), ("random128", E(dir="random", sites=consec(128))),
                ("rollback32disp", E(sites=DISPERSED)), ("random32disp", E(dir="random", sites=DISPERSED)),
                ("rollback32_half", E(alpha=0.5, sites=consec(N_SITES))),
                ("rollback32_np", E(sites=consec(N_SITES), normpres=True)),
                ("donor32", E(dir="donor", sites=consec(N_SITES))),
                ("fixed_first32", E(sites=consec(N_SITES), fixed="first"))]
    if block == "stress":
        return [core[0], ("rollback512", E(sites=consec(512))), ("random512", E(dir="random", sites=consec(512)))]
    raise ValueError(block)


# ------------------------------------------------------------------------------------------------- panels
def n_panel_paths():
    """lane C's frozen Phase N panel (synthetic + natural), if present."""
    c = [f"{MAN}/n_synth.jsonl", f"{MAN}/n2_synth.jsonl", f"{MAN}/panel_synth.jsonl"]
    n = [f"{MAN}/n_natural.jsonl", f"{MAN}/n2_natural.jsonl", f"{MAN}/panel_natural.jsonl"]
    return next((p for p in c if os.path.exists(p)), None), next((p for p in n if os.path.exists(p)), None)


def m7_dev_panel():
    """development panel before lane C's freeze: Phase M7 synthetic items (dev split only is ever run here)."""
    out = []
    for r in load_jsonl("outputs/phase_m/manifest/m7_synth.jsonl"):
        out.append(dict(qid=r["qid"], kind="synth", family=r["family"], length=r["length"], split=r["split"],
                        group=r["base"], prompt_text=r["worlds"]["A"]["prompt_text"], gold=r["worlds"]["A"]["gold"],
                        n_options=4, grader="mc", src="m7", inst=r["inst"], states=r["worlds"]["A"]["states"]))
    return out


def cell_of(x):
    return f"{x['family']}_{x['length']}" if x["kind"] == "synth" else x["dataset"]
