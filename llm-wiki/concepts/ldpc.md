---
id: ldpc
type: concept
spec_refs: [38.212]
related: [[turbo-codes]], [[channel-coding]], [[layer:phy]]
last_updated: 2026-06-14
sources_processed: 1
---

# LDPC — Low-Density Parity-Check (NR)

NR data channels use **LDPC codes**.

## Why LDPC in NR?

- Parallel decoding → lower latency
- Better throughput at large block sizes
- Simpler encoder/decoder at high data rates

## Differences from LTE

LTE used turbo codes (see [[turbo-codes]]).
NR's choice of LDPC was driven by 5G's higher data rate requirements (up to 20 Gbps).
