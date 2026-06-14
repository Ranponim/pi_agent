# 3GPP Dashboard — Original Plan (v3, Momus-reviewed)

**Status**: Approved (with 4 fixes applied)
**Date**: 2026-06-14 (initial architecture)
**Reviewer**: Momus

---

## Goal

A comparison dashboard for 3GPP telecom standards (LTE / 5G NR / SDAP) that renders the same data two ways:
1. **GraphDB view** — Neo4j-backed knowledge graph
2. **LLM Wiki view** — Karpathy-style persistent markdown wiki

Stack: **FastHTML + HTMX 2.0 + SSE + Tailwind + Stitch design tokens**.

## Architecture decisions (with Momus feedback)

### 1. Knowledge Graph, not formal ontology
Neo4j LPG is the right model for 3GPP relationships. RDF/OWL is overkill.
- Nodes: Specification, Section, Requirement, Concept, Procedure
- Edges: HAS_SECTION, CONTAINS, DEFINES, SUPERSEDES, EQUIVALENT_TO, DEPENDS_ON, INTRODUCES_CONCEPT

### 2. Generative UI via SSE
LLM streams token-by-token, server pushes via SSE, browser's HTMX swaps streamed HTML in.

### 3. Tier-based ingestion
- Tier 1: 5 specs (38.331, 36.331, 38.300, 36.300, 37.324) — architectural validation
- Tier 2: 14 more (PHY 8, MAC 2, RLC 2, PDCP 2)
- Total: 19 specs

### 4. Karpathy-style persistent wiki
- AGENTS.md schema: frontmatter, wikilinks, ops log, hard rules
- log.md: append-only
- LLM drives maintenance via pi-agent (in-house ~255 lines)

### 5. Synthetic → Real swap-in
- Synthetic fixtures for dev
- Real .docx swap (no code change)

## File structure

```
3gpp-dashboard/
├── README.md, .env.example, docker-compose.yml
├── raw/                            # 3GPP sources
│   └── {36,37,38}-series/{spec-id}/
├── llm-wiki/                       # LLM-maintained
│   ├── AGENTS.md
│   ├── specs/, concepts/, procedures/, layers/
├── dashboard/
│   ├── main.py
│   ├── services/{neo4j,llm,wiki}_client.py
│   ├── routes/{pages,compare,api}.py
│   └── static/css/tokens.css
├── ingestion/
│   ├── convert_3gpp.py            # .docx → .md (pandoc)
│   ├── parse_spec.py              # .md → JSON
│   ├── ingest_graphdb.py          # JSON → Neo4j
│   ├── ingest_wiki.py             # JSON + LLM → wiki
│   ├── cypher/                    # constraints, indexes, demo queries
│   └── tests/                     # graphdb, wiki (baselines inline)
├── pi-agent/                      # minimal in-house agent
│   ├── runner.py
│   ├── prompts/, skills/
├── scripts/
│   ├── setup.sh, run_dev.sh, ci.sh
│   ├── bench.py, demo.py
└── docs/
    ├── api.json, handoff.md, synthetic-specs.md
    ├── performance.md, demo-script.md
```

## Neo4j schema (10 constraints + 12 indexes)

```cypher
CREATE CONSTRAINT spec_id_unique IF NOT EXISTS FOR (s:Specification) REQUIRE s.id IS UNIQUE;
CREATE CONSTRAINT section_unique IF NOT EXISTS FOR (s:Section) REQUIRE (s.spec_id, s.num) IS UNIQUE;
CREATE CONSTRAINT requirement_id IF NOT EXISTS FOR (r:Requirement) REQUIRE r.id IS UNIQUE;
CREATE CONSTRAINT concept_name IF NOT EXISTS FOR (c:Concept) REQUIRE c.name IS UNIQUE;
CREATE CONSTRAINT procedure_id IF NOT EXISTS FOR (p:Procedure) REQUIRE p.id IS UNIQUE;
-- 5 more constraints
```

## Demo questions (5)

1. What is HARQ and how does it differ between LTE and 5G NR?
2. What does 38.331 §5.3.5 specify?
3. What is the impact of REQ-38.331-5.3.5-001?
4. Why was SDAP added in 5G NR but not LTE?
5. What is PDCP security?

---

## Momus Review (4 fixes applied)

### Fix 1: Composite KEY → UNIQUE
- **Issue**: Used `CREATE CONSTRAINT … KEY` syntax (deprecated in Neo4j 5.x)
- **Fix**: Use `REQUIRE (a, b) IS UNIQUE` syntax for composite

### Fix 2: Graph model table
- **Issue**: Initial plan didn't explicitly enumerate node/edge types
- **Fix**: Added explicit table at top of plan

### Fix 3: LLM version pinning
- **Issue**: Plan said "qwen3:30b-a3b" but no fallback documented
- **Fix**: Pinned in `.env`, documented fallback in handoff

### Fix 4: Validation tests required
- **Issue**: Plan didn't list concrete test files
- **Fix**: `ingestion/tests/test_ingest_graphdb.py` + `test_ingest_wiki.py` added

## Tier 1 success criteria

- GraphDB query p95 < 100ms
- Dashboard page load < 2s
- LLM streaming end-to-end
- All 5 demo questions work

---

**This v3 plan was the original architecture. v4-v11 incremental. v12 plan in `.sisyphus/plans/3gpp-dashboard-v12.md` is the final milestone.**
