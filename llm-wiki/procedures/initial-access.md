---
id: initial-access
type: procedure
spec_refs: [38.331, 36.331]
related: [[harq]], [[layer:mac]], [[layer:rrc]]
last_updated: 2026-06-14
sources_processed: 2
---

# Initial Access Procedure

The procedure by which a UE in RRC_IDLE acquires uplink synchronization and establishes an RRC connection.

## Steps

1. UE acquires SS/PBCH block (MIB + SIB1)
2. UE sends **Msg1**: Random Access Preamble on PRACH
3. gNB sends **Msg2**: Random Access Response (RAR) on PDSCH
4. UE sends **Msg3**: RRCSetupRequest (LTE) or RRCSetupRequest (NR) on SRB0
5. gNB sends **Msg4**: RRC connection setup on SRB0
6. UE sends RRCSetupComplete on SRB1

## Specs

- LTE: [[36.331#5.2.1]]
- NR: [[38.331#5.2.1]]

## Related

- [[harq]] for the physical layer retransmissions
- [[layer:mac]] for the random access channel
