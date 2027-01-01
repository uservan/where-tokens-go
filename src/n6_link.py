"""Phase N6 (CPU): link the N2-N5 findings on common questions (docs/phase-n-cross-model-evidence.md, N6).

Reads whatever per-ID outputs exist, keyed by common ledger IDs (outputs/phase_n/manifest/ledger.jsonl), blind split only,
stress sets excluded; every row carries the status of the inputs it used (available / interim / diagnostic).

Per-ID variables (model-specific; S/D = native extremes):
  predictors (pre-intervention, measured on an independent text / seed from the outcome)
    n3_answer_b0      N3 canonical neutral prefix, depth D: answer preferred before any step (initial uncertainty)
    n5_u0             N5 native arm, seed 14102: mean next-token entropy over the 32 steps after token 64
                      (initial uncertainty; its N5 outcomes are then taken from seed 14103 only)
    n3_cov_pre/post   N3 depth D: next state preferred over foils before / after its first mention (state coverage)
    n3_align          N3 depth D: counterfactual tracking of the changed midpoint after mention (update alignment)
    wsyn_cov_D        N2 synthetic D writer (seed 14101), explicit state coverage (N3 writer accounting, H1 parser)
    n4_conc20         N4 teacher-forced text, native S->D: 1 - sum JS_projected(top-20) / sum JS(S, D) (JS concentration)
    n4_entX           N4 shallow-depth output entropy on the same sites
  outcomes (accuracy and length kept separate; composites labeled)
    n2_acc / n2_len / n2_cost   N2 natural D-writer minus S-writer: P(correct by 1024) / uncapped total tokens /
                                tokens to correct (fail 4608); readers and seeds averaged within ID
    wsyn_acc / wsyn_len         N2 synthetic writers D minus S: correct / reasoning tokens (S minus D)
    n5_rr_* / n5_rn_*           N5 32-site rollback minus matched random / minus native: fp suffix tokens@2048
                                (composite), success@2048 (accuracy), suffix length (length)
    n5_nat_succ / n5_nat_len    N5 native arm success@2048 / suffix length (behavior)
  covariates (adjusted spec): log prompt length; cap (N2 S writer hit 8192 / N5 native seed-14102 capped / synthetic
    S writer capped); shallow difficulty (N2 S writer wrong / 1 - N3 depth-S state readout); token type (share of
    non-ordinary N4 sites; only where the link already uses N4 texts).
Analyses:
  tasks.csv        per model x panel x dataset level of every variable (n, mean, 95% CI), plus the weighted panel value
  links.csv        within-dataset OLS slope of outcome on the within-dataset z-scored predictor (raw and adjusted), per
                   dataset, combined with equal dataset weight within domain then equal domain weight (natural) or equal
                   family x length cell weight (synthetic); cluster bootstrap (passages / base problems, i_boot.Joint,
                   10,000 draws, seed 417, centered plus-one p); one draw matrix per panel so every row resamples jointly
  links_lodo.csv   leave-one-domain-out and per-domain estimates (synthetic: family as domain); stability flags
  subgroups.csv    intervention and writer effects above minus at-or-below the within-dataset median of a
                   pre-intervention predictor
  cross_model.csv  same-ID model differences and within-dataset correlations, behavior (N2) separate from intervention
                   (N5); dataset-level prior panel (N0 / JKL L1) vs new panel (N2) on shared dataset names
  BH within lane over every inferential row of links / subgroups / cross_model. Associations are descriptive, not
  mediation; a null N5 does not establish absence of a distributed mechanism.
  nice .venv/bin/python src/n6_link.py  -> results/phase_n/n6/*.csv, n6_links.png, verdict_parts/n6.md,
                                          claims_parts/n6.csv, outputs/phase_n/n6/per_id.jsonl (private)
"""
import collections
import csv
import glob
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i_boot import B as NDRAW, SEED, Joint, bh, summarize  # noqa: E402

OUTN, RESN = "outputs/phase_n", "results/phase_n"
OUT6, RES6 = f"{OUTN}/n6", f"{RESN}/n6"
LOG = "outputs/phase_i/logs/i.log"
MODELS = ("dory", "ouro", "tml")
SD = {"tml": (1, 5), "dory": (1, 4), "ouro": (1, 4)}
MIN_DS = 10         # units with finite values needed for a dataset to enter a link
MIN_LINK = 20       # total units needed to report a link

# variable registry: name -> (source, role, kind, description)
VARS = {
    "n3_answer_b0": ("n3", "pred", "uncertainty", "N3 depth D answer preferred at boundary 0 (canonical neutral prefix)"),
    "n5_u0": ("n5", "pred", "uncertainty", "N5 native seed 14102 mean entropy, 32 steps after token 64"),
    "n3_cov_pre": ("n3", "pred", "coverage", "N3 depth D next state preferred before mention"),
    "n3_cov_post": ("n3", "pred", "coverage", "N3 depth D next state preferred after mention"),
    "n3_align": ("n3", "pred", "alignment", "N3 depth D counterfactual midpoint tracking after mention"),
    "wsyn_cov_D": ("wsyn", "pred", "coverage", "N2 synthetic D writer explicit state coverage (lower bound)"),
    "n4_conc20": ("n4", "pred", "concentration", "N4 native S->D 1 - sum JS_proj(top20)/sum JS"),
    "n4_entX": ("n4", "pred", "uncertainty", "N4 shallow-depth output entropy at the common sites"),
    "n2_acc": ("n2", "out", "accuracy", "N2 D-S writer P(correct by 1024)"),
    "n2_len": ("n2", "out", "length", "N2 D-S writer uncapped total tokens"),
    "n2_cost": ("n2", "out", "composite", "N2 D-S writer tokens to correct (fail 4608)"),
    "wsyn_acc": ("wsyn", "out", "accuracy", "N2 synthetic D-S writer correct"),
    "wsyn_len": ("wsyn", "out", "length", "N2 synthetic S-D writer reasoning tokens"),
    "n5_rr_cost": ("n5", "out", "composite", "N5 rollback32-random32 fp suffix tokens@2048"),
    "n5_rr_succ": ("n5", "out", "accuracy", "N5 rollback32-random32 success@2048"),
    "n5_rr_len": ("n5", "out", "length", "N5 rollback32-random32 suffix length"),
    "n5_rn_cost": ("n5", "out", "composite", "N5 rollback32-native fp suffix tokens@2048"),
    "n5_rn_succ": ("n5", "out", "accuracy", "N5 rollback32-native success@2048"),
    "n5_nat_succ": ("n5", "out", "accuracy", "N5 native success@2048"),
    "n5_nat_len": ("n5", "out", "length", "N5 native suffix length"),
    "cov_logplen": ("ledger", "cov", "prompt_length", "log prompt characters"),
    "cov_cap": ("mixed", "cov", "cap", "cap status of the model's baseline trace"),
    "cov_shallow": ("mixed", "cov", "shallow_difficulty", "shallow-depth failure"),
    "cov_toktype": ("n4", "cov", "token_type", "share of non-ordinary N4 sites"),
}
PRED = [k for k, v in VARS.items() if v[1] == "pred"]
OUTC = [k for k, v in VARS.items() if v[1] == "out"]
EFFECT_EFFECT = [("n2_acc", "n5_rr_cost"), ("n2_acc", "n5_rr_succ"), ("wsyn_acc", "n5_rr_cost"), ("wsyn_acc", "n5_rr_succ")]
SUBGROUP_OUT = ("n5_rr_cost", "n5_rr_succ", "n5_rn_cost", "n2_acc", "wsyn_acc")
FAMILY = {"writer": ("n2_acc", "n2_len", "wsyn_acc", "wsyn_len")}


# ------------------------------------------------------------------ io helpers
def load_jsonl(p):
    if not os.path.exists(p):
        return []
    out = []
    with open(p) as fh:
        for line in fh:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:   # a partially written last line of a running lane
                    pass
    return out


def wcsv(path, rows):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    cols = []
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    with open(path + ".tmp", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in cols})
    os.replace(path + ".tmp", path)


def rcsv(p):
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


_LOGTXT = None


def lane_done(tag):
    global _LOGTXT
    if _LOGTXT is None:
        _LOGTXT = open(LOG).read() if os.path.exists(LOG) else ""
    return f"[i] {tag} all done" in _LOGTXT


def lanes(group_file):
    p = f"script/{group_file}.json"
    return json.load(open(p)).get("lanes", []) if os.path.exists(p) else []


def pending_lanes(group_file, pred):
    """non-held lanes of a lane file matching pred(tag) that have not logged completion."""
    return [t["tag"] for t in lanes(group_file) if pred(t["tag"]) and "hold" not in t and not lane_done(t["tag"])]


# ------------------------------------------------------------------ pure statistics (tested in tests/test_n6.py)
def zscore(x):
    x = np.asarray(x, float)
    sd = x.std()
    return (x - x.mean()) / sd if sd > 0 else None


def slope_draws(Xd, y, W, ridge=1e-9):
    """OLS coefficient of column 1 of the design Xd (n x p, column 0 = intercept) for y (n), point with unit weights and
    per bootstrap draw with count weights W (b x n). Draws whose weighted predictor variance vanishes or that resample
    fewer than p + 3 distinct units -> nan (an unidentified or saturated regression is not an estimate)."""
    Xd = np.asarray(Xd, float)
    y = np.asarray(y, float)
    p = Xd.shape[1]
    pt = np.linalg.lstsq(Xd, y, rcond=None)[0][1]
    W = np.asarray(W, float)
    WX = W[:, :, None] * Xd[None]                       # b x n x p
    A = np.einsum("bnp,nq->bpq", WX, Xd) + ridge * np.eye(p)[None]
    c = np.einsum("bnp,n->bp", WX, y)
    s = W.sum(1)
    mx = (W * Xd[:, 1]).sum(1) / np.maximum(s, 1e-12)
    vx = (W * (Xd[:, 1][None] - mx[:, None]) ** 2).sum(1) / np.maximum(s, 1e-12)
    bad = (vx < 1e-8) | ((W > 0).sum(1) < p + 3)
    A[bad] = np.eye(p)
    beta = np.linalg.solve(A, c[:, :, None])[:, :, 0]
    out = beta[:, 1].copy()
    out[bad] = np.nan
    return float(pt), out


def wmean_draws(v, W):
    v = np.asarray(v, float)
    s = W.sum(1)
    return float(v.mean()), np.where(s > 0, (W * v[None]).sum(1) / np.maximum(s, 1e-12), np.nan)


def corr_draws(x, y, W):
    x, y = np.asarray(x, float), np.asarray(y, float)

    def c(w):
        s = w.sum(-1, keepdims=True)
        mx, my = (w * x).sum(-1, keepdims=True) / s, (w * y).sum(-1, keepdims=True) / s
        cxy = (w * (x - mx) * (y - my)).sum(-1)
        vx, vy = (w * (x - mx) ** 2).sum(-1), (w * (y - my) ** 2).sum(-1)
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where((vx > 1e-12) & (vy > 1e-12), cxy / np.sqrt(vx * vy), np.nan)
    return float(c(np.ones((1, len(x))))[0]), c(np.asarray(W, float))


def combine(per_ds, dom_of, scheme):
    """per_ds: {dataset: (point, draws)} -> (point, draws). scheme 'domain': equal dataset weight within domain then equal
    domain weight; 'cell': equal weight over datasets (synthetic family x length cells)."""
    if not per_ds:
        return None, None
    if scheme == "cell":
        pts = [v[0] for v in per_ds.values()]
        return float(np.mean(pts)), np.nanmean(np.vstack([v[1] for v in per_ds.values()]), 0)
    by = collections.defaultdict(list)
    for d, v in per_ds.items():
        by[dom_of(d)].append(v)
    pts = [np.mean([v[0] for v in x]) for x in by.values()]
    bss = [np.nanmean(np.vstack([v[1] for v in x]), 0) for x in by.values()]
    return float(np.mean(pts)), np.nanmean(np.vstack(bss), 0)


def median_split(x):
    """-> boolean mask of units strictly above the median; None if one side would be empty."""
    x = np.asarray(x, float)
    hi = x > np.median(x)
    return hi if 0 < hi.sum() < len(x) else None


def stat_row(pt, bs, n):
    if pt is None:
        return dict(n=n, estimate=None, lo=None, hi=None, p=None)
    if bs is None or np.sum(np.isfinite(bs)) < 100 or np.nanstd(bs) == 0:
        return dict(n=n, estimate=round(pt, 5), lo=None, hi=None, p=None, note="degenerate bootstrap")
    lo, hi, p = summarize(pt, bs)
    return dict(n=n, estimate=round(pt, 5), lo=round(lo, 5), hi=round(hi, 5), p=round(p, 5))


def combine_status(parts):
    """parts: list of status strings -> worst first word (unavailable > diagnostic > interim > available) + reasons."""
    order = ("unavailable", "diagnostic", "interim", "available")
    words = [s.split(" ")[0] for s in parts if s]
    if not words:
        return "unavailable"
    worst = min(words, key=lambda w: order.index(w) if w in order else 0)
    why = sorted({s[len(s.split(" ")[0]):].strip(" ()") for s in parts if s and not s.startswith("available")} - {""})
    return worst + (f" ({'; '.join(why)})" if why else "")


def bh_all(rows):
    idx = [i for i, r in enumerate(rows) if r.get("p") is not None]
    for i, q in zip(idx, bh([rows[i]["p"] for i in idx])):
        rows[i]["q_bh"] = round(float(q), 5)
    return rows


# ------------------------------------------------------------------ panel
class Panel:
    """Blind common-ledger IDs of one kind; one i_boot draw matrix for the whole panel."""

    def __init__(self, kind, ledger):
        self.kind = kind
        L = {k: v for k, v in ledger.items() if v["kind"] == kind and v["split"] == "blind" and not v.get("stress")}
        self.meta = L
        self.units = sorted(L)
        if kind == "natural":
            self.ds = {u: L[u]["dataset"] for u in self.units}
            self.dom = {L[u]["dataset"]: L[u]["domain"] for u in self.units}
            self.scheme = "domain"
            cl = lambda u: (L[u]["dataset"], L[u]["group"])
        else:
            self.ds = {u: L[u]["dataset"] for u in self.units}
            self.dom = {L[u]["dataset"]: L[u]["family"] for u in self.units}
            self.scheme = "cell"
            cl = lambda u: L[u]["group"]
        self.J = Joint(self.units, self.ds.get, cl) if self.units else None

    def W(self, us):
        return self.J.W[:, [self.J.ix[u] for u in us]]

    def by_ds(self, us):
        g = collections.defaultdict(list)
        for u in us:
            g[self.ds[u]].append(u)
        return g


# ------------------------------------------------------------------ loaders (each -> {model: {qid: {var: value}}}, status)
def load_ledger():
    return {r["id"]: r for r in load_jsonl(f"{OUTN}/manifest/ledger.jsonl")}


def prompt_lengths():
    out = {}
    for r in load_jsonl(f"{OUTN}/manifest/n_natural.jsonl"):
        out[r["qid"]] = float(np.log(len(r["prompt_text"])))
    for r in load_jsonl(f"{OUTN}/manifest/n_synth.jsonl"):
        out[r["qid"]] = float(np.log(len(r["worlds"]["A"]["prompt_text"])))
    return out


def val_notes():
    """runtime validity from validation_parts/n1.csv: depths whose batch gate fails (B=1-only) per model."""
    b1 = collections.defaultdict(list)
    for r in rcsv(f"{RESN}/validation_parts/n1.csv"):
        if r["metric"] == "gate_batch" and r["passes"] == "False" and r["variant"] == "hf_fp32":
            b1[r["model"]].append(r["depth"])
    tml_fail = any(r["model"] == "tml" and r["metric"] == "gate_all" and r["passes"] == "False"
                   for r in rcsv(f"{RESN}/validation_parts/n1.csv"))
    tml_pass = any(r["model"] == "tml" and r["metric"] == "gate_all" and r["passes"] == "True"
                   for r in rcsv(f"{RESN}/validation_parts/n1.csv"))
    return b1, (tml_fail and not tml_pass)


def load_n2(models):
    """natural writer effects per blind ID, recomputed from the stored N2 paths with lane C's code (src/n2_stats.py)."""
    import n2_stats as N2
    from n2_common import MAIN_CUT, READER_SEEDS
    res, st, chk = {}, {}, {}
    prior = collections.defaultdict(dict)
    for r in load_jsonl(f"{OUTN}/n2/per_id.jsonl"):
        prior[r["model"]][r["id"]] = r["writer_effect_p1024"]
    for m in models:
        try:
            Q, W, C = N2.load(m)
        except FileNotFoundError:
            continue
        if not C:
            continue
        S, D = SD[m]
        Qb = {k: v for k, v in Q.items() if v["split"] == "blind"}
        cl, stt = N2.cells(m, Qb, W, C, MAIN_CUT, "clean")
        mw = lambda d, w: float(np.mean([d[(w, R, s)] for R in (S, D) for s in READER_SEEDS]))
        out = {}
        for q, c in cl.items():
            succ = {k: float(N2.outcome(r, 1024)[0] == "correct") for k, r in c.items()}
            cost = {k: float(N2.outcome(r, 4608)[1]) for k, r in c.items()}
            unc = {k: float(r["n_total"]) for k, r in c.items()}
            ws = W[(q, S)]
            out[q] = dict(n2_acc=mw(succ, D) - mw(succ, S), n2_len=mw(unc, D) - mw(unc, S),
                          n2_cost=mw(cost, D) - mw(cost, S), n2_s_wrong=float(ws["verdict"] != "correct"),
                          n2_s_capped=float(ws["finish"] != "stop"),
                          n2_closed_any=float(any(v == "closed_before_cut" for v in stt[q].values())))
        res[m] = out
        d = [abs(out[q]["n2_acc"] - prior[m][q]) for q in out if q in prior[m]]
        chk[m] = dict(n_compared=len(d), max_abs_diff=max(d) if d else None)
        pend = pending_lanes("lanes_n2", lambda t, m=m: m in t and t.startswith(("n2w", "n2c")))
        rt = {"dory": "dory_vllm_bf16_native", "tml": "tml_sglang_bf16_native", "ouro": "ouro_hf_bf16_static_cache"}[m]
        st[m] = dict(status=f"interim ({', '.join(pend)} not completed)" if pend else "available",
                     runtime=f"{rt} (native generation, behavior)")
    return res, st, chk


def load_wsyn():
    """N2 synthetic writers accounted by lane D's src/n3_writer.py (outputs/phase_n/n3/writer_acct.jsonl)."""
    A = [r for r in load_jsonl(f"{OUTN}/n3/writer_acct.jsonl") if "error" not in r and r.get("seed", 14101) == 14101]
    nerr = collections.Counter(r["model"] for r in load_jsonl(f"{OUTN}/n3/writer_acct.jsonl") if "error" in r)
    res, st = {}, {}
    for m in MODELS:
        S, D = SD[m]
        by = collections.defaultdict(dict)
        for r in A:
            if r["model"] == m and r["P"] in (S, D):
                by[r["qid"]][r["P"]] = r
        out = {}
        for q, d in by.items():
            if S in d and D in d:
                out[q] = dict(wsyn_acc=float(d[D]["correct"]) - float(d[S]["correct"]),
                              wsyn_len=float(d[S]["n_reason_tok"] - d[D]["n_reason_tok"]),
                              wsyn_cov_D=d[D]["cov_lo"], wsyn_s_capped=float(bool(d[S]["cap"])))
        if not out:
            continue
        res[m] = out
        n_w = sum(1 for P in (S, D) for _ in load_jsonl(f"{OUTN}/n2/gen/w_syn_{m}_p{P}.jsonl"))
        n_a = sum(1 for r in load_jsonl(f"{OUTN}/n3/writer_acct.jsonl") if r["model"] == m and r.get("P") in (S, D))
        pend = pending_lanes("lanes_n2", lambda t, m=m: t.startswith("n2s_") and m in t)
        why = ([f"{', '.join(pend)} not completed"] if pend else []) + \
              ([f"writer accounting {n_a}/{n_w} traces"] if n_a < n_w else [])
        st[m] = dict(status=f"interim ({'; '.join(why)})" if why else "available",
                     runtime=f"N2 native synthetic writers; H1 parser (swap recall .895 exploratory, pointer recall "
                             f"unverified); parser errors {nerr.get(m, 0)}")
    return res, st


def load_n3(b1, tml_diag):
    import n3_stats as N3
    res, st = {}, {}
    for m, src in (("dory", "dory"), ("ouro", "ouro"), ("tml", "tml_serve")):
        S, D = SD[m]
        try:
            rD, rS = N3.load(src, D), N3.load(src, S)
        except FileNotFoundError:
            continue
        if not rD:
            continue
        q_of = {r["base"]: r["qid"] for r in rD + rS}
        pD, _ = N3.per_base(rD)
        pS, _ = N3.per_base(rS) if rS else ({}, None)
        out = {}
        for b, v in pD.items():
            o = dict(n3_answer_b0=v.get("answer_correct_b0"), n3_cov_pre=v.get("pre_correct"),
                     n3_cov_post=v.get("post_correct"), n3_align=v.get("post_mid_track"))
            if b in pS and pS[b].get("post_correct") is not None:
                o["n3_s_post"] = pS[b]["post_correct"]
            out[q_of[b]] = o
        res[m] = out
        tags = {"dory": ["n3_canon_dory"], "ouro": ["n3_canon_ouro"], "tml": ["n3_serve_tml1", "n3_serve_tml5"]}[m]
        pend = [t for t in tags if not lane_done(t)]
        s = f"interim ({', '.join(pend)} not completed)" if pend else "available"
        if m == "tml":
            s = combine_status([s, "diagnostic (TML native serving log-prob readout; TML hook/edit paths not validated"
                                   + ("; N1 TML gates fail)" if tml_diag else ")")])
            rt = "tml_sglang_native_teacher_forced_readout"
        else:
            rt = f"{m}_hf_fp32_readout d{S}/d{D}" + (f"; depth {','.join(b1[m])} validated at B=1 only (N1 batch gate "
                                                     f"fails)" if b1.get(m) else "")
        st[m] = dict(status=s, runtime=rt)
    return res, st


def load_n4(source, b1):
    import n4_stats as N4
    pan = {r["pid"]: r for r in load_jsonl(f"{OUTN}/n4/panel_{source}.jsonl")}
    res, st = {}, {}
    for m in ("dory", "ouro"):
        files = N4.load_model(source, m) if os.path.exists(f"{OUTN}/n4/{source}/{m}/index.jsonl") else {}
        out = {}
        for pid, f in files.items():
            if pid not in pan:
                continue
            z = np.load(f)
            if "nat_S_D|js_XY" not in z.files:
                continue
            cls = np.asarray(pan[pid]["site_class"])
            v = N4.item_values(z, "nat_S_D", cls)
            den = v.get("S_JSok_top20")
            conc = 1 - v["S_JP_top20"] / den if den and np.isfinite(den) and den > 0 else None
            out[pan[pid]["qid"]] = dict(n4_conc20=conc, n4_entX=v["ent_X"] if np.isfinite(v["ent_X"]) else None,
                                        cov_toktype=float(np.mean(cls != "ordinary")))
        if not out:
            continue
        res[m] = out
        tag = {"dory": "n4_syn_main", "ouro": "n4_syn_ouro"}[m]
        s = "available" if lane_done(tag) else f"interim ({tag} not completed)"
        st[m] = dict(status=s, runtime=f"n4_fp32_hooks (N4 gates pass)" +
                     (f"; depth {','.join(b1[m])} B=1 only" if b1.get(m) else ""))
    return res, st


def load_n5(block):
    from n5_stats import fp_cost, success
    res, st = {}, {}
    for m in MODELS:
        recs = [r for r in load_jsonl(f"{OUTN}/n5/{block}_{m}.jsonl") if r["split"] == "blind"]
        if not recs:
            continue
        out = {}
        for rec in recs:
            a = collections.defaultdict(dict)
            for x in rec["rows"]:
                a[x["arm"]][x["seed"]] = x
            if not all(k in a for k in ("native", "rollback32", "random32")):
                continue
            seeds = sorted(set(a["native"]) & set(a["rollback32"]) & set(a["random32"]))
            if not seeds:
                continue
            f = {"cost": lambda r: fp_cost(r, 2048), "succ": lambda r: success(r, 2048), "len": lambda r: r["n_suffix"]}
            o = {}
            for sfx, ss in (("", seeds), ("@s14103", [s for s in seeds if s == 14103])):
                if not ss:
                    continue
                for k, fn in f.items():
                    o[f"n5_rr_{k}{sfx}"] = float(np.mean([fn(a["rollback32"][s]) - fn(a["random32"][s]) for s in ss]))
                    if k != "len":
                        o[f"n5_rn_{k}{sfx}"] = float(np.mean([fn(a["rollback32"][s]) - fn(a["native"][s]) for s in ss]))
                o[f"n5_nat_succ{sfx}"] = float(np.mean([f["succ"](a["native"][s]) for s in ss]))
                o[f"n5_nat_len{sfx}"] = float(np.mean([f["len"](a["native"][s]) for s in ss]))
            n0 = a["native"].get(14102)
            if n0 is not None and n0.get("own_entropy"):
                o["n5_u0"] = float(np.mean(n0["own_entropy"][:32]))
                o["n5_cap0"] = float(bool(n0["capped"]))
            out[rec["qid"]] = o
        res[m] = out
        pat = {"core": f"n5_core_{m}", "nat": f"n5_nat_{m}"}[block]
        pend = pending_lanes("lanes_n5", lambda t, pat=pat: t.startswith(pat))
        rt = {"dory": "dory_fp32_hf_packed", "ouro": "ouro_fp32_hf_packed_static"}.get(m, f"{m} (not validated)")
        s = f"interim ({', '.join(pend)} not completed)" if pend else "available"
        if m == "tml":
            s = combine_status([s, "diagnostic (TML edit paths not validated)"])
        st[m] = dict(status=s, runtime=f"{rt} (N5 gate pass; packed vs B=1 checked; depth 4 B=1-only in N1)")
    return res, st


# ------------------------------------------------------------------ joining
def build(ledger, n2=None, wsyn=None, n3=None, n4n=None, n4s=None, n5c=None, n5n=None, plen=None):
    """-> data[(panel, model)][qid] = {var: value}; src_status[(panel, model)][source] = status dict.
    Arguments are (values, status) pairs from the loaders (None = not loaded)."""
    data = collections.defaultdict(lambda: collections.defaultdict(dict))
    sst = collections.defaultdict(dict)
    plan = [("natural", "n2", n2), ("natural", "n4", n4n), ("natural", "n5", n5n),
            ("synthetic", "wsyn", wsyn), ("synthetic", "n3", n3), ("synthetic", "n4", n4s), ("synthetic", "n5", n5c)]
    for panel, src, pack in plan:
        if not pack:
            continue
        vals, st = pack
        for m, d in vals.items():
            for q, v in d.items():
                if q in ledger:
                    data[(panel, m)][q].update({k: x for k, x in v.items() if x is not None and np.isfinite(x)})
            sst[(panel, m)][src] = st.get(m, {})
    for (panel, m), d in data.items():
        for q, v in d.items():
            if plen and q in plen:
                v["cov_logplen"] = plen[q]
            # cap and shallow difficulty of the model's own baseline trace
            if panel == "natural":
                if "n2_s_capped" in v:
                    v["cov_cap"] = v["n2_s_capped"]
                elif "n5_cap0" in v:
                    v["cov_cap"] = v["n5_cap0"]
                if "n2_s_wrong" in v:
                    v["cov_shallow"] = v["n2_s_wrong"]
            else:
                if "n5_cap0" in v:
                    v["cov_cap"] = v["n5_cap0"]
                elif "wsyn_s_capped" in v:
                    v["cov_cap"] = v["wsyn_s_capped"]
                if "n3_s_post" in v:
                    v["cov_shallow"] = 1.0 - v["n3_s_post"]
    return data, sst


def link_specs(data):
    """prespecified predictor -> outcome links present in the data. N5 outcomes use seed 14103 only when the predictor
    comes from N5 native seed 14102; the same writer trace never supplies both predictor and outcome."""
    specs = []
    for (panel, m), d in sorted(data.items()):
        have = collections.Counter(k for v in d.values() for k in v)
        for p in PRED:
            if have[p] < MIN_LINK:
                continue
            for o in OUTC:
                ps, os_ = VARS[p][0], VARS[o][0]
                if ps == os_ and ps != "n5":
                    continue
                oo = f"{o}@s14103" if ps == "n5" and os_ == "n5" else o
                if have[oo] < MIN_LINK:
                    continue
                shared = (p.startswith("n4") and o.startswith("n2") and m == "dory" and panel == "natural")
                specs.append(dict(panel=panel, model=m, predictor=p, outcome=oo, kind="predictor_outcome",
                                  shared_trace=shared))
        for x, y in EFFECT_EFFECT:
            if have[x] >= MIN_LINK and have[y] >= MIN_LINK:
                specs.append(dict(panel=panel, model=m, predictor=x, outcome=y, kind="effect_effect", shared_trace=False))
    return specs


def src_of(v):
    return VARS[v.split("@")[0]][0]


def fit_link(P, d, spec, covs):
    """-> (per-dataset {ds: (pt, draws)}, n, used covariates, datasets dropped)."""
    x, y = spec["predictor"], spec["outcome"]
    need = [x, y] + covs
    us = [u for u in P.units if u in d and all(k in d[u] for k in need)]
    per, dropped, n = {}, [], 0
    used = set()
    for ds, g in sorted(P.by_ds(us).items()):
        if len(g) < MIN_DS:
            dropped.append(f"{ds}:n<{MIN_DS}")
            continue
        zx = zscore([d[u][x] for u in g])
        if zx is None:
            dropped.append(f"{ds}:constant predictor")
            continue
        cols = [np.ones(len(g)), zx]
        for c in covs:
            zc = zscore([d[u][c] for u in g])
            if zc is not None:
                cols.append(zc)
                used.add(c)
        Xd = np.column_stack(cols)
        if np.linalg.matrix_rank(Xd) < Xd.shape[1]:
            Xd = Xd[:, :2]
        per[ds] = slope_draws(Xd, [d[u][y] for u in g], P.W(g))
        n += len(g)
    return per, n, sorted(used), dropped


def cov_source(c, panel, have_src):
    """which input supplies a covariate (mirrors build())."""
    if c == "cov_toktype":
        return "n4"
    if c == "cov_cap":
        return ("n2" if "n2" in have_src else "n5") if panel == "natural" else ("n5" if "n5" in have_src else "wsyn")
    if c == "cov_shallow":
        return "n2" if panel == "natural" else "n3"
    return "ledger"


def run_links(panels, data, sst, specs):
    rows, lodo = [], []
    for sp in specs:
        P, d = panels[sp["panel"]], data[(sp["panel"], sp["model"])]
        x, y = sp["predictor"], sp["outcome"]
        srcs = {src_of(x), src_of(y)}
        for spec_name in ("raw", "adjusted"):
            covs = []
            if spec_name == "adjusted":
                covs = ["cov_logplen", "cov_cap", "cov_shallow"] + (["cov_toktype"] if "n4" in srcs else [])
                have = collections.Counter(k for v in d.values() for k in v)
                covs = [c for c in covs if have[c] >= MIN_LINK]
            per, n, used, dropped = fit_link(P, d, dict(predictor=x, outcome=y), covs)
            if n < MIN_LINK or not per:
                continue
            have_src = sst[(sp["panel"], sp["model"])]
            csrc = set(srcs) | {cov_source(c, sp["panel"], have_src) for c in used} - {"ledger", None}
            status = combine_status([sst[(sp["panel"], sp["model"])].get(s, {}).get("status", "unavailable")
                                     for s in sorted(csrc)])
            runtime = " | ".join(f"{s}: {sst[(sp['panel'], sp['model'])].get(s, {}).get('runtime', '')}" for s in sorted(srcs))
            pt, bs = combine(per, P.dom.get, P.scheme)
            base = dict(panel=sp["panel"], model=sp["model"], kind=sp["kind"], predictor=x, outcome=y,
                        outcome_measure=VARS[y.split("@")[0]][2], predictor_construct=VARS[x.split("@")[0]][2],
                        spec=spec_name, covariates=";".join(used) or "none",
                        covariates_requested=";".join(covs) or "none", shared_trace=sp["shared_trace"])
            r = dict(base, **stat_row(pt, bs, n), n_datasets=len(per), n_by_dataset=";".join(
                f"{k}:{len(P.by_ds([u for u in P.units if u in d and all(q in d[u] for q in [x, y] + covs)])[k])}"
                for k in sorted(per)), dropped=";".join(dropped), status=status, runtime=runtime)
            rows.append(r)
            # held-out-domain stability
            doms = sorted({P.dom[k] for k in per})
            signs, lsigns = [], []
            for dm in doms:
                inn = {k: v for k, v in per.items() if P.dom[k] == dm}
                out = {k: v for k, v in per.items() if P.dom[k] != dm}
                p1, b1 = combine(inn, P.dom.get, P.scheme)
                lodo.append(dict(base, view="domain_only", domain=dm, **stat_row(p1, b1, None), status=status))
                if out:
                    p2, b2 = combine(out, P.dom.get, P.scheme)
                    lodo.append(dict(base, view="leave_out", domain=dm, **stat_row(p2, b2, None), status=status))
                    lsigns.append(np.sign(p2))
                signs.append(np.sign(p1))
            s0 = np.sign(pt)
            r.update(n_domains=len(doms), domains_same_sign=int(sum(s == s0 for s in signs)),
                     lodo_same_sign=int(sum(s == s0 for s in lsigns)),
                     lodo_stable=bool(len(doms) >= 3 and all(s == s0 for s in lsigns) and s0 != 0))
    return rows, lodo


def run_subgroups(panels, data, sst, specs):
    rows = []
    seen = set()
    for sp in specs:
        if sp["kind"] != "predictor_outcome" or sp["outcome"].split("@")[0] not in SUBGROUP_OUT:
            continue
        assert VARS[sp["predictor"]][1] == "pred", "subgroups use pre-intervention predictors only"
        key = (sp["panel"], sp["model"], sp["predictor"], sp["outcome"])
        if key in seen:
            continue
        seen.add(key)
        P, d = panels[sp["panel"]], data[(sp["panel"], sp["model"])]
        x, y = sp["predictor"], sp["outcome"]
        us = [u for u in P.units if u in d and x in d[u] and y in d[u]]
        per, n = {}, 0
        for ds, g in P.by_ds(us).items():
            if len(g) < MIN_DS:
                continue
            hi = median_split([d[u][x] for u in g])
            if hi is None:
                continue
            g = np.asarray(g)
            yv = np.array([d[u][y] for u in g])
            ph, bh_ = wmean_draws(yv[hi], P.W(list(g[hi])))
            pl, bl = wmean_draws(yv[~hi], P.W(list(g[~hi])))
            per[ds] = (ph - pl, bh_ - bl)
            n += len(g)
        if n < MIN_LINK:
            continue
        pt, bs = combine(per, P.dom.get, P.scheme)
        status = combine_status([sst[(sp["panel"], sp["model"])].get(s, {}).get("status", "unavailable")
                                 for s in sorted({src_of(x), src_of(y)})])
        rows.append(dict(panel=sp["panel"], model=sp["model"], subgroup_by=x, outcome=y,
                         contrast="above_minus_at_or_below_within_dataset_median", **stat_row(pt, bs, n),
                         n_datasets=len(per), status=status))
    return rows


def run_cross(panels, data, sst):
    rows = []
    for panel, var, family in (("natural", "n2_acc", "behavior"), ("natural", "n2_len", "behavior"),
                               ("natural", "n2_cost", "behavior"), ("synthetic", "wsyn_acc", "behavior"),
                               ("synthetic", "wsyn_len", "behavior"), ("synthetic", "n5_rr_cost", "intervention"),
                               ("synthetic", "n5_rr_succ", "intervention"), ("synthetic", "n5_rn_cost", "intervention"),
                               ("natural", "n5_rr_cost", "intervention")):
        P = panels[panel]
        ms = [m for m in MODELS if sum(var in v for v in data.get((panel, m), {}).values()) >= MIN_LINK]
        for i, a in enumerate(ms):
            for b in ms[i + 1:]:
                da, db = data[(panel, a)], data[(panel, b)]
                us = [u for u in P.units if u in da and u in db and var in da[u] and var in db[u]]
                status = combine_status([sst[(panel, m)].get(src_of(var), {}).get("status", "unavailable") for m in (a, b)])
                pdiff, pcor = {}, {}
                for ds, g in P.by_ds(us).items():
                    if len(g) < MIN_DS:
                        continue
                    xa, xb = np.array([da[u][var] for u in g]), np.array([db[u][var] for u in g])
                    Wg = P.W(g)
                    pdiff[ds] = wmean_draws(xa - xb, Wg)
                    c = corr_draws(xa, xb, Wg)
                    if np.isfinite(c[0]):
                        pcor[ds] = c
                n = sum(len(g) for ds, g in P.by_ds(us).items() if ds in pdiff)
                if n < MIN_LINK:
                    continue
                for nm, per in (("difference_a_minus_b", pdiff), ("within_dataset_correlation", pcor)):
                    pt, bs = combine(per, P.dom.get, P.scheme)
                    if pt is None:
                        continue
                    ea = combine({k: wmean_draws([da[u][var] for u in g], P.W(g)) for k, g in P.by_ds(us).items()
                                  if k in pdiff}, P.dom.get, P.scheme)[0]
                    eb = combine({k: wmean_draws([db[u][var] for u in g], P.W(g)) for k, g in P.by_ds(us).items()
                                  if k in pdiff}, P.dom.get, P.scheme)[0]
                    agree = sum(np.sign(np.mean([da[u][var] for u in g])) == np.sign(np.mean([db[u][var] for u in g]))
                                for k, g in P.by_ds(us).items() if k in pdiff)
                    nds = len(pdiff)
                    rows.append(dict(family=family, panel=panel, measure=var, model_a=a, model_b=b, statistic=nm,
                                     **stat_row(pt, bs, n), effect_a_same_ids=round(ea, 5), effect_b_same_ids=round(eb, 5),
                                     n_datasets=len(per), datasets_same_sign=f"{int(agree)}/{nds}", status=status))
    return rows


def n0_link(data, ledger):
    """dataset-level: prior-panel JKL L1 writer D-S success@1024 (N0, blind, full policy) vs N2 D-S p_correct@1024 on
    new IDs of the same dataset name. Different questions; never counted as new confirmations of the same items."""
    prior_ids = set()
    for line in open(f"{OUTN}/manifest/prior_qids.txt") if os.path.exists(f"{OUTN}/manifest/prior_qids.txt") else []:
        line = line.strip().strip(",")
        if line.startswith('"qid"'):
            prior_ids.add(line.split(":", 1)[1].strip().strip('"'))
    nat = {r["qid"]: r for r in load_jsonl(f"{OUTN}/manifest/n_natural.jsonl")}
    overlap = sum(1 for q, r in nat.items() if r.get("native_id") in prior_ids or q in prior_ids)
    rows = []
    l1 = [r for r in rcsv(f"{RESN}/n0/l1_lodo.csv") if r["split"] == "blind" and r["budget"] == "1024"
          and r["policy"] == "full" and r["contrast"] == "writer_D_minus_S_success" and not r["left_out"]]
    for m in ("tml", "dory"):
        ov = [r for r in l1 if r["model"] == m and r["view"] == "overall"]
        bys = [r for r in l1 if r["model"] == m and r["view"] == "by_set"]
        if not ov:
            continue
        sets = [s.split(":")[0] for s in ov[0]["n_by_set"].split(";")]
        d = data.get(("natural", m), {})
        if [r["n"] for r in bys] != [x.split(":")[1] for x in ov[0]["n_by_set"].split(";")]:
            continue   # by_set rows not in the overall row's order: do not guess the set names
        for s, r in zip(sets, bys):
            new = [v["n2_acc"] for q, v in d.items() if "n2_acc" in v and ledger[q]["dataset"] == s]
            rows.append(dict(model=m, dataset=s, prior_n=r["n"], prior_estimate=r["estimate"], prior_lo=r["lo"],
                             prior_hi=r["hi"], new_n=len(new), new_estimate=round(float(np.mean(new)), 5) if new else None,
                             id_overlap_with_prior_panel=overlap, note="dataset-level; different questions"))
    return rows, overlap


def task_table(panels, data, sst):
    rows = []
    for (panel, m), d in sorted(data.items()):
        P = panels[panel]
        vs = sorted({k for v in d.values() for k in v if k.split("@")[0] in VARS and not k.startswith("cov_")})
        for var in vs:
            us = [u for u in P.units if u in d and var in d[u]]
            if not us:
                continue
            per = {}
            for ds, g in sorted(P.by_ds(us).items()):
                pt, bs = wmean_draws([d[u][var] for u in g], P.W(g))
                per[ds] = (pt, bs)
                lo, hi = (np.nanpercentile(bs, [2.5, 97.5]) if np.nanstd(bs) > 0 else (None, None))
                rows.append(dict(panel=panel, model=m, variable=var, construct=VARS[var.split("@")[0]][2],
                                 dataset=ds, domain=P.dom[ds], n=len(g), mean=round(pt, 5),
                                 lo=None if lo is None else round(float(lo), 5),
                                 hi=None if hi is None else round(float(hi), 5),
                                 status=sst[(panel, m)].get(src_of(var), {}).get("status", "")))
            pt, bs = combine(per, P.dom.get, P.scheme)
            ok = np.nanstd(bs) > 0
            rows.append(dict(panel=panel, model=m, variable=var, construct=VARS[var.split("@")[0]][2], dataset="ALL",
                             domain="weighted", n=len(us), mean=round(pt, 5),
                             lo=round(float(np.nanpercentile(bs, 2.5)), 5) if ok else None,
                             hi=round(float(np.nanpercentile(bs, 97.5)), 5) if ok else None,
                             status=sst[(panel, m)].get(src_of(var), {}).get("status", "")))
    return rows


# ------------------------------------------------------------------ figure
COL = {"dory": "#257de0", "ouro": "#f47230", "tml": "#00b894"}


def figure(links, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sel = [r for r in links if r["spec"] == "adjusted" and r["kind"] == "predictor_outcome" and r["estimate"] is not None
           and r["lo"] is not None and r["outcome"].split("@")[0] in ("n5_rr_cost", "n5_rr_succ", "n2_acc", "wsyn_acc")]
    if not sel:
        return False
    outs = ["n5_rr_cost", "n5_rr_succ", "n2_acc", "wsyn_acc"]
    outs = [o for o in outs if any(r["outcome"].split("@")[0] == o for r in sel)]
    fig, axes = plt.subplots(1, len(outs), figsize=(4.2 * len(outs), 0.32 * max(8, max(
        sum(r["outcome"].split("@")[0] == o for r in sel) for o in outs)) + 1.4), squeeze=False)
    for ax, o in zip(axes[0], outs):
        rs = sorted([r for r in sel if r["outcome"].split("@")[0] == o], key=lambda r: (r["panel"], r["predictor"], r["model"]))
        for i, r in enumerate(rs):
            y = len(rs) - 1 - i
            ax.plot([r["lo"], r["hi"]], [y, y], color=COL[r["model"]], lw=2, solid_capstyle="round")
            sig = r.get("q_bh") is not None and r["q_bh"] < .05
            ax.plot([r["estimate"]], [y], "o", ms=7, color=COL[r["model"]] if sig else "white",
                    mec=COL[r["model"]], mew=2)
        ax.set_yticks(range(len(rs)))
        ax.set_yticklabels([f"{r['predictor']} [{r['panel'][:3]}, {r['model']}]" +
                            (" *" if str(r["status"]).split(" ")[0] != "available" else "") for r in rs][::-1], fontsize=7,
                           color="#191919")
        ax.axvline(0, color="#999999", lw=1)
        ax.set_title(f"{o}: {VARS[o][3]}", fontsize=8, color="#191919")
        ax.set_xlabel("within-dataset slope per 1 SD of predictor (adjusted)", fontsize=7, color="#666666")
        ax.tick_params(axis="x", labelsize=7, colors="#666666")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.grid(axis="x", color="#eeeeee", lw=.8)
    from matplotlib.lines import Line2D
    h = [Line2D([], [], color=c, marker="o", lw=2, label=m) for m, c in COL.items()]
    h.append(Line2D([], [], color="#666666", marker="o", mfc="white", lw=0, label="open: BH q >= .05"))
    fig.legend(handles=h, loc="lower center", ncol=4, fontsize=7, frameon=False)
    fig.suptitle("N6 descriptive links (95% cluster-bootstrap CI; * = interim or diagnostic input; not mediation)",
                 fontsize=9, color="#191919")
    fig.tight_layout(rect=(0, .06, 1, .95))
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return True


# ------------------------------------------------------------------ verdict
def fmt(r):
    ci = f"[{r['lo']}, {r['hi']}]" if r.get("lo") is not None else "[n/a]"
    q = f", q={r['q_bh']}" if r.get("q_bh") is not None else ""
    return f"{r['estimate']} {ci}, p={r['p']}{q}, n={r['n']}"


def verdict(links, lodo, subs, cross, n0rows, overlap, sst, chk, path):
    ts = time.strftime("%Y-%m-%d %H:%M %Z")
    L = []
    w = L.append
    w("### N6")
    w("")
    w(f"Run {ts} (src/n6_link.py; rerun picks up whatever exists). Blind common-ledger IDs only, stress sets excluded.")
    w("All estimates are descriptive within-dataset associations (slope of the outcome per 1 SD of the predictor; "
      "datasets equal within domain, domains equal; synthetic cells equal), cluster bootstrap 10,000 draws seed 417, "
      "BH within lane over every inferential N6 row. They are not mediation and not causal.")
    w("")
    w("**Inputs and runtime validity**")
    w("")
    w("| panel | model | source | status | runtime |")
    w("|---|---|---|---|---|")
    for (panel, m), d in sorted(sst.items()):
        for s, v in sorted(d.items()):
            w(f"| {panel} | {m} | {s} | {v.get('status', '')} | {v.get('runtime', '')} |")
    w("")
    if chk:
        w("N2 per-ID recomputation check against lane C's outputs/phase_n/n2/per_id.jsonl (p_correct@1024, D-S): " +
          "; ".join(f"{m} {v['n_compared']} IDs, max |diff| {v['max_abs_diff']}" for m, v in chk.items()) +
          " (Ouro differences are expected while its N2 lanes run: per_id.jsonl is a snapshot).")
        w("")
    adj = [r for r in links if r["spec"] == "adjusted"]
    po = [r for r in adj if r["kind"] == "predictor_outcome"]
    sig = [r for r in po if r.get("q_bh") is not None and r["q_bh"] < .05]
    w(f"**Predictor -> outcome links** (adjusted spec): {len(po)} links; {len(sig)} with BH q < .05; "
      f"{len(po) - len(sig)} null or unresolved. Raw-spec rows, per-domain and leave-one-domain-out estimates are in "
      "links.csv / links_lodo.csv.")
    w("")
    w("| panel | model | predictor | outcome (measure) | estimate [95% CI], p, q, n | datasets | LODO stable | status |")
    w("|---|---|---|---|---|---|---|---|")
    for r in sorted(po, key=lambda r: (r.get("q_bh") or 1, r["panel"], r["model"])):
        w(f"| {r['panel']} | {r['model']} | {r['predictor']} | {r['outcome']} ({r['outcome_measure']}) | {fmt(r)} | "
          f"{r['n_datasets']} | {r['lodo_stable']} ({r['lodo_same_sign']}/{r['n_domains']}) | "
          f"{r['status']}{'; shared trace' if r['shared_trace'] else ''} |")
    w("")
    ee = [r for r in adj if r["kind"] == "effect_effect"]
    if ee:
        w("**Effect-effect associations** (both post-outcome; descriptive only):")
        w("")
        for r in ee:
            w(f"- {r['panel']} {r['model']}: {r['outcome']} on {r['predictor']}: {fmt(r)}; {r['status']}")
        w("")
    if subs:
        ss = [r for r in subs if r.get("q_bh") is not None and r["q_bh"] < .05]
        w(f"**Subgroups by pre-intervention predictors** (above minus at-or-below the within-dataset median): "
          f"{len(subs)} rows, {len(ss)} with q < .05.")
        for r in ss:
            w(f"- {r['panel']} {r['model']}: {r['outcome']} by {r['subgroup_by']}: {fmt(r)}; {r['status']}")
        w("")
    w("**Cross-model replication of behavior (N2) and of intervention (N5), kept separate; same IDs**")
    w("")
    w("| family | panel | measure | a - b | statistic | estimate [95% CI], p, q, n | a, b on same IDs | datasets same sign | status |")
    w("|---|---|---|---|---|---|---|---|---|")
    for r in cross:
        w(f"| {r['family']} | {r['panel']} | {r['measure']} | {r['model_a']} - {r['model_b']} | {r['statistic']} | "
          f"{fmt(r)} | {r['effect_a_same_ids']}, {r['effect_b_same_ids']} | {r['datasets_same_sign']}/{r['n_datasets']} | "
          f"{r['status']} |")
    w("")
    if n0rows:
        w(f"**N0 link (dataset level, different questions).** Prior-panel JKL L1 writer D-S success@1024 vs new-panel N2 "
          f"D-S p_correct@1024 on the same dataset name; ID overlap between the new natural panel and prior-phase IDs: "
          f"{overlap}. Only " + ", ".join(sorted({r['dataset'] for r in n0rows if r['new_n']})) +
          " appear(s) in both panels; the prior sets are logic only.")
        for r in n0rows:
            if r["new_n"]:
                w(f"- {r['model']} {r['dataset']}: prior {r['prior_estimate']} [{r['prior_lo']}, {r['prior_hi']}] "
                  f"(n={r['prior_n']}) vs new {r['new_estimate']} (n={r['new_n']})")
        w("")
    w("### Verdicts")
    w("")
    rr = [r for r in po if r["outcome"].split("@")[0].startswith("n5_rr")]
    rr_sig = [r for r in rr if r.get("q_bh") is not None and r["q_bh"] < .05]
    w(f"- N5 rollback-minus-random effects vs pre-intervention predictors: {len(rr_sig)} of {len(rr)} adjusted links "
      "survive BH. " + ("No predictor reliably marks where rollback is more costly than random."
                         if not rr_sig else "Significant links: " + "; ".join(
                             f"{r['model']} {r['panel']} {r['predictor']}->{r['outcome']} {r['estimate']}" for r in rr_sig)
                         + ". These are subgroup descriptions of an intervention contrast, not mechanism evidence."))
    wb = [r for r in po if r["outcome"].split("@")[0] in ("n2_acc", "wsyn_acc")]
    wb_sig = [r for r in wb if r.get("q_bh") is not None and r["q_bh"] < .05]
    w(f"- Writer benefit (accuracy) vs predictors: {len(wb_sig)} of {len(wb)} adjusted links survive BH" +
      (": " + "; ".join(f"{r['model']} {r['panel']} {r['predictor']}->{r['outcome']} {r['estimate']} "
                        f"(LODO stable {r['lodo_stable']})" for r in wb_sig) if wb_sig else "") + ".")
    st_ = [r for r in sig if r["lodo_stable"]]
    w(f"- Held-out-domain stability: {len(st_)} of {len(sig)} BH-significant adjusted links keep their sign in every "
      "leave-one-domain-out fit with >= 3 domains (synthetic: family as domain).")
    beh = [r for r in cross if r["family"] == "behavior" and r["statistic"] == "within_dataset_correlation"]
    itv = [r for r in cross if r["family"] == "intervention" and r["statistic"] == "within_dataset_correlation"]
    w("- Cross-model behavior replication (per-ID writer effects, same questions): " + ("; ".join(
        f"{r['measure']} {r['model_a']}~{r['model_b']} r={r['estimate']} [{r['lo']}, {r['hi']}] ({r['status'].split(' ')[0]})"
        for r in beh) or "none available") + ". Replication of behavior is not replication of intervention.")
    w("- Cross-model intervention replication (N5 per-ID rollback effects): " + ("; ".join(
        f"{r['measure']} {r['model_a']}~{r['model_b']} r={r['estimate']} [{r['lo']}, {r['hi']}] ({r['status'].split(' ')[0]})"
        for r in itv) or "none available (needs two validated N5 models on shared IDs)") + ".")
    w("- Interim rows stay interim until every input lane completes; diagnostic rows (TML readout) are never pooled "
      "with validated models. A null N5 association cannot establish absence of a distributed mechanism.")
    w("")
    w("### Untested hypotheses (N6)")
    w("")
    have = {(r["panel"], r["model"], r["predictor"].split("@")[0], r["outcome"].split("@")[0]) for r in links}
    miss = []
    for panel in ("natural", "synthetic"):
        for m in MODELS:
            srcs = set(sst.get((panel, m), {}))
            for need, txt in (("n5", "N5 intervention effects"), ("n4", "N4 JS concentration"),
                              ("n3", "N3 state coverage / alignment"), ("wsyn", "synthetic writer benefit"),
                              ("n2", "natural writer benefit")):
                if panel == "natural" and need in ("n3", "wsyn"):
                    continue
                if panel == "synthetic" and need == "n2":
                    continue
                if need not in srcs:
                    miss.append(f"{m} {panel}: {txt} (no data)")
    for x in miss:
        w(f"- {x}")
    w("- Natural-panel state coverage and update alignment: N3 is synthetic-only, so links of coverage/alignment to natural "
      "writer benefit are untested.")
    w("- N5 dose (1/8/128/dispersed sites), half-strength, donor and fixed-first-token arms are not linked here (dose "
      "block running / frozen 25% subset); the optional internal-subspace experiment is not linked.")
    w("- Mediation (whether coverage, alignment or concentration carries the writer or rollback effect) is not tested by "
      "design.")
    w("")
    with open(path + ".tmp", "w") as fh:
        fh.write("\n".join(L) + "\n")
    os.replace(path + ".tmp", path)


def claims(links, cross):
    out = []
    for r in links:
        if r["spec"] == "adjusted" and r.get("q_bh") is not None and r["q_bh"] < .05:
            out.append(dict(claim=f"N6 association: {r['outcome']} per SD of {r['predictor']} ({r['panel']})",
                            model=r["model"], dataset=r["n_by_dataset"], n=r["n"], estimate=r["estimate"], lo=r["lo"],
                            hi=r["hi"], status=r["status"],
                            limitation="descriptive within-dataset association, not mediation"
                                       + ("; shared trace" if r["shared_trace"] else "")
                                       + f"; LODO stable {r['lodo_stable']}",
                            source="results/phase_n/n6/links.csv"))
    for r in cross:
        if r["statistic"] == "difference_a_minus_b":
            out.append(dict(claim=f"N6 cross-model {r['family']}: {r['measure']} {r['model_a']} minus {r['model_b']}",
                            model=f"{r['model_a']}-{r['model_b']}", dataset=r["panel"], n=r["n"], estimate=r["estimate"],
                            lo=r["lo"], hi=r["hi"], status=r["status"], limitation="same IDs; model difference",
                            source="results/phase_n/n6/cross_model.csv"))
    return out


# ------------------------------------------------------------------ main
def main():
    import warnings
    warnings.filterwarnings("ignore", message="Mean of empty slice")
    warnings.filterwarnings("ignore", message="All-NaN slice")
    t0 = time.time()
    os.makedirs(RES6, exist_ok=True)
    os.makedirs(OUT6, exist_ok=True)
    ledger = load_ledger()
    plen = prompt_lengths()
    b1, tml_diag = val_notes()
    print("[n6] loading N2 natural (recomputed from stored paths)", flush=True)
    n2v, n2s, chk = load_n2(MODELS)
    print("[n6] loading N2 synthetic writer accounting, N3, N4, N5", flush=True)
    wsyn = load_wsyn()
    n3 = load_n3(b1, tml_diag)
    n4n, n4s = load_n4("phase_n_nat", b1), load_n4("phase_n_syn", b1)
    n5c, n5n = load_n5("core"), load_n5("nat")
    data, sst = build(ledger, (n2v, n2s), wsyn, n3, n4n, n4s, n5c, n5n, plen)
    with open(f"{OUT6}/per_id.jsonl.tmp", "w") as fh:     # private: ledger IDs and numbers only
        for (panel, m), d in sorted(data.items()):
            for q, v in sorted(d.items()):
                fh.write(json.dumps(dict(id=q, panel=panel, model=m, **v)) + "\n")
    os.replace(f"{OUT6}/per_id.jsonl.tmp", f"{OUT6}/per_id.jsonl")
    panels = {k: Panel(k, ledger) for k in ("natural", "synthetic")}
    specs = link_specs(data)
    print(f"[n6] {len(specs)} link specs; fitting", flush=True)
    links, lodo = run_links(panels, data, sst, specs)
    subs = run_subgroups(panels, data, sst, specs)
    cross = run_cross(panels, data, sst)
    allrows = links + subs + cross
    bh_all(allrows)
    n0rows, overlap = n0_link(data, ledger)
    tasks = task_table(panels, data, sst)
    cov = [dict(panel=p, model=m, source=s, n_ids=sum(1 for v in data[(p, m)].values()
                                                       if any(src_of(k) == s for k in v if k.split("@")[0] in VARS)),
                status=v.get("status"), runtime=v.get("runtime")) for (p, m), d in sorted(sst.items()) for s, v in sorted(d.items())]
    wcsv(f"{RES6}/links.csv", links)
    wcsv(f"{RES6}/links_lodo.csv", lodo)
    wcsv(f"{RES6}/subgroups.csv", subs)
    wcsv(f"{RES6}/cross_model.csv", cross)
    wcsv(f"{RES6}/n0_dataset_link.csv", n0rows)
    wcsv(f"{RES6}/tasks.csv", tasks)
    wcsv(f"{RES6}/inputs.csv", cov)
    figure(links, f"{RES6}/n6_links.png")
    os.makedirs(f"{RESN}/verdict_parts", exist_ok=True)
    verdict(links, lodo, subs, cross, n0rows, overlap, sst, chk, f"{RESN}/verdict_parts/n6.md")
    cl = claims(links, cross)
    if cl:
        wcsv(f"{RESN}/claims_parts/n6.csv", cl)
    print(f"[n6] {len(links)} link rows, {len(subs)} subgroup rows, {len(cross)} cross-model rows; "
          f"{time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
