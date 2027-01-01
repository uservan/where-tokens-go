# Phase P deviations (assembled from deviations_parts; do not edit here)

<!-- deviations_parts/pa.md -->
# Phase P lane PA deviations (timestamped)

- 2027-01-01 12:50 EST: P0 validation reuses the 100 excluded N1 BBH prefixes per model x depth (outputs/phase_n/n1/prefixes, 20 per generated-length bin 32-8192) and their native references (Dory vLLM teacher-forced rep a/b; Ouro official bf16 uncached forward). These items are excluded from every P analysis (N1 BBH panel, disjoint from N3 / O1 items). No new prefixes were generated.
- 2027-01-01 12:50 EST: TML has no validated intervention path (N1: HF port greedy .972; SGLang hooks fail identity / in-batch identity). P0 builds no new TML hook path in this wave: TML is readout-only (native SGLang scoring) and the TML P1/P3 primaries are `unavailable` (p = 1 for Holm) unless an independent path later passes the same P0 gate.
