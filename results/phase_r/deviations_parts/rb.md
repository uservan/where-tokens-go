# Lane RB deviations (R3-R6)

- 2027-01-01 14:00 No inputs when the lane started. Q1 had 0 scored rows (all Q1 lanes queued or waiting). Q2 was held
  on the P0 readout verdict. The Q3 grid and spans had 0 rows. P3 and P4 had 0 run rows (held on the P0 intervention
  gate). Every R3-R6 endpoint is therefore `unavailable`, and no analysis is marked complete. The code binds
  automatically when the outputs land (`bash script/phase_r_rb.sh analyze`).
- 2027-01-01 14:00 The R5 "attention JS" is not recorded by P4, which stores the attention mass from the query onto the
  unit slots, not the attention distribution. RB reports the attention mass plus the query next-token JS of P4's causal
  swaps. No new attention-distribution run was added, because it would need a new hook path that has not been validated.
- 2027-01-01 14:00 The R5 extension to earlier intervals can only reach reader depths with a P0 intervention verdict.
  P0's grid is Dory 1/4 and Ouro 1/3/4, so the only reachable new reader depth is Ouro 3, with caps (3,2) and (3,1).
  Dory 2 and Ouro 2 are blocked because they have no P0 verdict; no depth is ever invented, and Dory 3 is never used.
  TML has no validated intervention path. For the same reason, R6 early-vs-late on validated cells is reachable only
  for Ouro (early 2->3 vs late 3->4). Dory's early interval 1->2 needs M(2,1) at unvalidated depth 2, so Dory R6 is
  unavailable except as a diagnostic.
- 2027-01-01 14:00 The R5 pilot uses 8 dev units in Q3 hash order, not 8 excluded pilot-split items. The pilot split has
  no P3 spans, because P3 builds spans on dev and blind only. The pilot checks only identity, repeat, donor
  immutability and reproduction of Q3's final-interval cap. Dev is diagnostic and never blind.
- 2027-01-01 14:00 R4's noise floor comes from Q1 native-runtime dev repeats at the first diverging token (doubled for
  the interval ends). Q2 states are deterministic HF fp32, so their own repeat noise is about 0. The native floor is
  the conservative choice. If no dev repeats exist, the floor falls back to 0.02 nats and is labelled as such.
