# 3GPP Dashboard — Demo Results

**Generated**: 2026-06-14T10:42:53.564401
**Dashboard**: http://127.0.0.1:5001
**Synthetic data**: 19 specs ingested, qwen2.5:7b local LLM
**Runs**: 2 (variance computed below)

---

## Run-by-run results (showing first run)

### Q1: Concept comparison

**Question**: What is HARQ and how does it differ between LTE and 5G NR?

**Expected**: GraphDB shows multiple HARQ concepts across specs; LLM streams a prose answer with citations.

**GraphDB**: 832 ms

> harq — defined in: 38.331, 36.331 Hybrid Automatic Repeat reQuest — supports up to 8 processes in FDD, 4-15 in TDD.

**LLM Wiki**: 37.9s, 257 chunks

> First chunk: <span>H</span>

---

### Q2: Spec lookup

**Question**: What does 38.331 §5.3.5 specify?

**Expected**: GraphDB returns section title + requirements; LLM explains the RRC reconfiguration procedure.

**GraphDB**: 372 ms

> Section 38.331 §5.3.5 not found in graph.

**LLM Wiki**: 10.89s, 79 chunks

> First chunk: <span>[[</span>

---

### Q3: Impact analysis

**Question**: What is the impact of REQ-38.331-5.3.5-001?

**Expected**: GraphDB shows blast radius (currently 0 since no DEPENDS_ON in synthetic); LLM describes what 'impact analysis' means.

**GraphDB**: 141 ms

> Requirement REQ-38.331-5.3.5-001 not found in graph.

**LLM Wiki**: 18.95s, 137 chunks

> First chunk: <span>REQ</span>

---

### Q4: Cross-spec comparison

**Question**: Why was SDAP added in 5G NR but not LTE?

**Expected**: GraphDB: 37.324 defined_in info; LLM: explains QoS flow vs EPS bearer architecture.

**GraphDB**: 172 ms

> No matching requirements found.

**LLM Wiki**: 22.76s, 161 chunks

> First chunk: <span>SD</span>

---

### Q5: Concept definition

**Question**: What is PDCP security?

**Expected**: GraphDB: pdcp-security concept; LLM: streams from wiki/concepts/pdcp-security.md.

**GraphDB**: 117 ms

> No matching requirements found.

**LLM Wiki**: 12.49s, 87 chunks

> First chunk: <span>P</span>

---

## Variance across runs

| Q | Topic | GraphDB mean (ms) | LLM mean (s) | LLM stdev (s) |
|---|-------|-------------------|--------------|---------------|
| Q1 | Concept comparison | 512 | 38.18 | 0.40 |
| Q2 | Spec lookup | 256 | 10.50 | 0.56 |
| Q3 | Impact analysis | 142 | 22.08 | 4.43 |
| Q4 | Cross-spec comparison | 139 | 24.70 | 2.75 |
| Q5 | Concept definition | 147 | 11.71 | 1.10 |

