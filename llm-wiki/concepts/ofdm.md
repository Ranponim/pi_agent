---
id: ofdm
type: concept
spec_refs: [38.211, 36.211, 38.300, 36.300]
related: [[layer:phy]], [[numerology]]
last_updated: 2026-06-14
sources_processed: 4
---

# OFDM — Orthogonal Frequency Division Multiplexing

OFDM is the modulation scheme used in LTE and 5G NR downlink.

## Definition

OFDM divides the available spectrum into many orthogonal subcarriers. Each subcarrier carries a small portion of the data.

## Properties

- Robust to multipath fading
- Easy equalization in frequency domain
- Supports flexible numerology (in NR)

## LTE vs NR

LTE: fixed 15 kHz subcarrier spacing.
NR: flexible subcarrier spacing (15, 30, 60, 120, 240 kHz).
