# D1 feasibility (TML, HF eager attention, 5 short prompts)

Split = prefill prompt[:-1] at P_prompt, extend cache if needed, decode from the assistant cue at P_decode.
`validation.json` holds the raw checks.

- SS and DD split execution vs ordinary full execution: first-token argmax identical on 5/5; greedy 32-token
  continuations identical on 4/5 at both depths; max |Δ first-token logit| 1.9 (SS) / 2.3 (DD).
  The one divergence and the logit gap are consistent with bf16 batched-vs-incremental numerics, not with a
  wrong cache layout (that would change argmax and all continuations). Judged valid, with this caveat:
  arm comparisons use the split path for all four arms, so SS/DD are not compared against full execution.
- Executed core passes (hook counts): SS 1/1, DS 5 prefill / 1 per decode step, SD 1/5, DD 5/5 — as designed.
  Cache layers 24 (SS) / 72 (others).
- First-token KL: DS‖SS 0.004, SD‖SS 0.012, SD‖DD 0.010, DS‖DD 0.029 — prompt-side depth barely moves the first
  token. SD with zeroed synthesized values ("novalue") vs copied pass-1 states ("last"): KL 1.67, so the
  synthesized-state policy matters a lot for SD; both policies are run in the pilot.
- Blockers solved: Inkling2Loop has no flash-attn or SDPA path in HF (eager only); cache deepcopy needs no_grad.

Pilot launched: 20 MATH questions (frame ranks 50–69, disjoint from D2 and old C3) × SS/DS/SD/DD × 2 seeds,
policy "last", plus SD with policy "novalue"; max 16384 new tokens.
