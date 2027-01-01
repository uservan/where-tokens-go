"""Phase N lane D: prespecified N3/N4 test table with one lane-wide BH family (CPU, reads aggregates only).

Collects every contrast row already written by n3_stats.py (canonical D - S, writer-accounting D - S) and n4_stats.py
(top minus control, minus recurrent native S->D) and adds a lane-wide BH q (q_lane) next to each file's own q_bh.
Level rows (tests of a level against 0) are not hypotheses and are excluded from the family. Runtime status per row:
  validated   runtime / edit path passes its gate (N1 or the lane's own gate) in the regime used (B = 1 where relevant)
  diagnostic  backend or edit path not validated in results/phase_n/validation_parts/n1.csv
  PYTHONPATH=src python src/nd_verdict.py  -> results/phase_n/verdict_parts/n3_n4_tests.csv
"""
import csv
import os

from i_boot import bh
from jkl_common import wcsv

RES = "results/phase_n"

RUNTIME = {  # model -> (runtime string, status)
    "dory": ("dory_hf_fp32 B=1 (N1 passes at depths 1/2/4 except depth-4 batch gate; all N3/N4 passes are B=1)", "validated"),
    "ouro": ("ouro_hf_fp32 B=1 (N1 passes at depths 1-3; depth 4 fails batch gate only; all N3/N4 passes are B=1)", "validated"),
    "dory_serve": ("dory_vllm_bf16_native teacher-forced readout (cross-check of HF fp32)", "validated"),
    "tml_serve": ("tml_sglang_native unhooked teacher-forced readout (N1 gate_reference passes; no hooks or edits)", "validated"),
    "tml": ("tml_sglang_bf16_native generation traces (N1 gate_reference passes; parser-based accounting only)", "validated"),
    "qwen3": ("qwen3_hf_fp32 dense, N4 gate passes", "validated"),
    "olmo2": ("olmo2_hf_fp32 dense, N4 gate passes", "validated"),
    "phi4m": ("phi4m_hf_fp32 dense, N4 gate passes", "validated"),
}


def rd(p):
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []


def main():
    out = []
    for r in rd(f"{RES}/n3/canon_readout.csv"):
        if r["contrast"] == "D_minus_S":
            out.append(dict(part="N3_canon", test=f"N3 canon {r['measure']} D-S", model=r["model"], pair=r["depth"],
                            other="", K="", n=r["n"], estimate=r["estimate"], lo=r["lo"], hi=r["hi"], p=r["p"],
                            q_file=r.get("q_bh", "")))
    for r in rd(f"{RES}/n3/writer_accounting.csv"):
        if "minus" in r["measure"]:
            out.append(dict(part="N3_writer", test=f"N3 writer {r['measure']} [{r['sample']},{r['families']}]",
                            model=r["model"], pair="S/D", other=r.get("equivalent_pm3pp", ""), K="", n=r["n"],
                            estimate=r["estimate"], lo=r["lo"], hi=r["hi"], p=r["p"], q_file=r.get("q_bh", "")))
    for src in ("phase_n_syn", "phase_n_nat"):
        for r in rd(f"{RES}/n4/contrasts_{src}.csv"):
            out.append(dict(part=f"N4_{src}", test=f"N4 {r['kind']} {r['contrast']}", model=r["model"], pair=r["pair"],
                            other=r["other"], K=r["K"], n=r["n"], estimate=r["estimate"], lo=r["lo"], hi=r["hi"],
                            p=r["p"], q_file=r.get("q_bh", "")))
    idx = [i for i, r in enumerate(out) if r["p"] not in ("", None)]
    for i, q in zip(idx, bh([float(out[i]["p"]) for i in idx])):
        out[i]["q_lane"] = round(float(q), 5)
    for r in out:
        rt, st = RUNTIME.get(r["model"], ("unknown", "diagnostic"))
        r["runtime"], r["status"] = rt, st
    os.makedirs(f"{RES}/verdict_parts", exist_ok=True)
    wcsv(f"{RES}/verdict_parts/n3_n4_tests.csv", out)
    print(f"[nd verdict] {len(out)} tests, lane-wide BH over {len(idx)}")


if __name__ == "__main__":
    main()
