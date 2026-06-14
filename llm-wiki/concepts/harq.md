---
id: harq
type: concept
spec_refs: [38.331, 36.331, 38.300, 36.300]
related: [[mac]], [[phy]], [[transport-channel]]
release_introduced: 8
last_updated: 2026-06-14
sources_processed: 4
---

# HARQ — Hybrid Automatic Repeat reQuest

**HARQ** is a combination of forward error correction (FEC) and ARQ used at the MAC layer in both LTE and 5G NR.

## Definition

HARQ combines:
- **FEC**: Forward Error Correction via channel coding (turbo codes in LTE, LDPC in NR)
- **ARQ**: Automatic Repeat reQuest via ACK/NACK feedback

Each HARQ process has a unique identifier and operates semi-independently.

## LTE (36.xxx)

- Up to **8 HARQ processes** in FDD
- **4-15 processes** in TDD (depends on UL/DL configuration)
- Fixed timing (e.g., 4ms round-trip in FDD)
- 1-bit ACK/NACK per process on PUCCH

## NR (38.xxx)

- Up to **16 HARQ processes**
- Configurable timing (numerology-dependent)
- More flexible codebook feedback (Type 1/2/3)
- Can bundle multiple processes in one feedback

## Where it lives

HARQ is implemented at the MAC sublayer ([[layer:mac]]) and operates on transport channels ([[transport-channel]]).

See [[layer:phy]] for the underlying physical channels.
