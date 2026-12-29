# M7 resume commands (lane D)

All runners skip keys already written (outputs/phase_m/m7/{B,C,N,L}_{model}.jsonl); a killed run resumes by rerunning the same command. The dispatcher (script/lanes_m7.json) relaunches unfinished lanes automatically.

    # panel (frozen; refuses to rebuild)          python src/m7_panel.py
    # D writers (serving runtime)                  bash script/run_i.sh GPU PORT dory 4 m7_w_dory4 'm7_gen.py'
    # sites (frozen once per model)                PYTHONPATH=src .venv/bin/python src/m7_run.py --model dory --task sites
    # determinism / integrity gate                 JKL_DTYPE=fp32 bash script/run_hf.sh GPU m7_det2_dory 'm7_run.py --model dory --task det'
    # block B (primary)                            JKL_DTYPE=fp32 bash script/run_hf.sh GPU m7_B_dory_s0 'm7_run.py --model dory --task run --block B --split blind --shard 0/2'
    # blocks C / N / L                             JKL_DTYPE=fp32 bash script/run_hf.sh GPU m7_C_dory 'm7_run.py --model dory --task run --block C --split blind'
    # statistics                                   PYTHONPATH=src .venv/bin/python src/m7_stats.py

TML lanes are held until lane B writes outputs/phase_m/manifest/tml_backend.json with pass = true; then set the runtime env in the TML lane commands, remove "hold", and the dispatcher starts m7_det_tml first.
