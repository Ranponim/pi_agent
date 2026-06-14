---
id: pdcp-security
type: concept
spec_refs: [38.323, 36.323]
related: [[layer:pdcp]]
last_updated: 2026-06-14
sources_processed: 2
---

# PDCP Security

PDCP performs ciphering (encryption) and integrity protection.

## Functions

- **Ciphering**: encrypts/decrypts user plane and control plane data
- **Integrity protection**: ensures control plane data hasn't been tampered with (SRBs only)

## Algorithm

LTE/NR use **AES** (Advanced Encryption Standard) for both ciphering and integrity:
- Ciphering: AES-CTR (counter mode)
- Integrity: AES-CMAC

## Keys

Keys are derived from the KASME (LTE) or K_AMF (NR) at higher layers.
PDCP uses the current key for each bearer.

## Integrity scope

- **LTE**: integrity protection for SRBs only (DRBs not integrity-protected in LTE)
- **NR**: integrity protection for SRBs and DRBs (UE can be configured to integrity-protect DRBs in NR)
