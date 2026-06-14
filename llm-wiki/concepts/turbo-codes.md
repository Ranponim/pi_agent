---
id: turbo-codes
type: concept
spec_refs: [36.212]
related: [[ldpc]], [[layer:phy]], [[channel-coding]]
last_updated: 2026-06-14
sources_processed: 1
---

# Turbo codes (LTE)

LTE data channels use **turbo codes** with 1/3 native rate and 8-state constituent encoders.

## Why turbo in LTE?

Turbo codes were the best-performing practical codes in the late 1990s when LTE was designed.

## NR replacement

NR replaced turbo with **LDPC** (see [[ldpc]]) for:
- Higher throughput at large block sizes
- Lower latency (parallel decoding)
- Better scaling with multi-Gbps data rates
