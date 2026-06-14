# 3GPP Dashboard — Architecture

**Status**: v12 production-shape
**Date**: 2026-06-14

---

## High-level

```
┌────────────────────────────────────────────────────────────────────┐
│  3GPP sources (.docx)                                              │
│    36-series (LTE) · 37-series (SDAP) · 38-series (NR)             │
└────────────────────────┬───────────────────────────────────────────┘
                         │ convert_3gpp.py (pandoc)
                         ▼
                ┌──────────────────┐
                │  parsed/*.json   │  structured: sections, requirements, concepts
                └────────┬─────────┘
                         │
        ┌────────────────┴────────────────┐
        ▼                                 ▼
  ingest_graphdb.py               ingest_wiki.py
        │                                 │
        ▼                                 ▼
  ┌──────────────┐                  ┌──────────────┐
  │   Neo4j 5.26 │  ← queries ───   │  llm-wiki/   │
  │  (Docker)    │                  │   *.md       │
  │  385 nodes   │                  │  26 real     │
  │  367 edges   │                  │  pages       │
  └──────┬───────┘                  └──────┬───────┘
         │                                 │
         └────────────┬────────────────────┘
                      ▼
              ┌──────────────────┐
              │  FastHTML app    │  40 routes + 1 static (41 total)
              │  (main.py)       │  port 5001
              │                  │
              │  + HTMX 2.0      │  partial updates
              │  + SSE           │  streaming LLM
              │  + Cytoscape.js  │  graph viz
              │  + Tailwind      │  styling
              │  + Stitch tokens │  design system
              └────────┬─────────┘
                       │
                       ▼
                ┌──────────────┐
                │   Browser    │
                │  (Stitch UI) │
                └──────────────┘
```

## Two views, same data

**GraphDB view** (Neo4j):
- Structural, queryable
- Multi-hop traversal (impact analysis, cross-spec)
- Version evolution (SUPERSEDES, EQUIVALENT_TO)
- Cypher + JavaScript visualization (Cytoscape)

**LLM Wiki view** (Karpathy pattern):
- Interpretive, prose-based
- LLM-maintained markdown
- Frontmatter + wikilinks
- Operates on persistent state in `llm-wiki/`

**Compare view** is the centerpiece: same question, both backends side-by-side.

## Module layout

```
dashboard/
├── main.py              # FastHTML app, 40 routes + 1 static (1579 lines)
├── services/            # Typed query helpers (lazy-imported)
│   ├── neo4j_client.py  # Cypher (184 lines)
│   ├── llm_client.py    # Ollama streaming (104 lines)
│   └── wiki_client.py   # MD reader (110 lines)
└── routes/              # Service-layer routes (imported directly)
    ├── pages.py         # Page layout helpers (103 lines)
    ├── compare.py       # Compare centerpiece (179 lines)
    └── api.py           # SSE/JSON helpers (50 lines)

ingestion/
├── convert_3gpp.py      # .docx → .md (pandoc)
├── parse_spec.py        # .md → JSON
├── ingest_graphdb.py    # JSON → Neo4j (idempotent)
├── ingest_wiki.py       # JSON + LLM → wiki
├── generate_wiki_template.py  # template fallback (no LLM)
├── add_graph_relationships.py # cross-spec edges
├── auto_stub_wiki.py    # auto-stub missing pages
├── cypher/
│   ├── 01_constraints.cypher  # 10 uniqueness constraints
│   ├── 02_indexes.cypher      # 12 indexes
│   └── 99_queries.cypher      # 20 demo queries
└── tests/                      # graphdb + wiki lint (baselines inline)

llm-wiki/                # LLM-maintained wiki (26 real pages)
├── AGENTS.md             # 199-line schema for LLM
├── index.md, log.md
├── specs/, concepts/, procedures/, layers/

pi-agent/                # Minimal in-house agent
├── runner.py             # CLI: run, health, smoke
├── config.toml
├── prompts/              # ingest, update, lint, compare
└── skills/               # 3gpp-format, wiki-maintenance

scripts/                 # Tooling
├── setup.sh
├── run_dev.sh
├── ci.sh
├── bench.py              # 31 routes × N iterations
├── demo.py               # 5 questions end-to-end
├── download_3gpp_specs.sh   # 1-command FTP download (NEW v12)
└── real_data_setup.sh       # 1-command real .docx ingest (NEW v12)
```

## Key design decisions

### 1. Knowledge Graph, not formal ontology
Neo4j LPG (labeled property graph) is the right model for 3GPP relationships. RDF/OWL is overkill. We use:
- Nodes: Specification, Section, Requirement, Concept, Procedure
- Edges: HAS_SECTION, CONTAINS, DEFINES, SUPERSEDES, EQUIVALENT_TO, DEPENDS_ON, INTRODUCES_CONCEPT

### 2. Karpathy-style persistent wiki
Inspired by [Karpathy's gist](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f):
- `AGENTS.md` schema: frontmatter, wikilinks, ops log, hard rules
- `log.md`: every change is recorded (append-only)
- LLM drives maintenance via `pi-agent` (in-house, ~255 lines)
- Frontmatter enforces structure (id, type, status, version)

### 3. FastHTML + HTMX 2.0 + SSE
- **FastHTML**: Pythonic reactive UI, no JSX
- **HTMX 2.0**: partial page updates, declarative
- **SSE** (`/api/wiki/stream`): server-push for LLM streaming
- **Cytoscape.js**: only for `/graph/*` (impact, relationships, per-spec)

### 4. Generative UI via SSE
The LLM streams token-by-token. Server pushes chunks to browser via SSE. Browser's HTMX swaps the streamed HTML in. This is the "generative UI" pattern.

### 5. Layered ingestion (v12)
- 19 specs total: PHY 8 + MAC 2 + RLC 2 + PDCP 2 + RRC 2 + Overall 2 + SDAP 1
- Covers 36.xx LTE and 38.xx NR (PHY through RRC + SDAP)
- Same code path for synthetic fixtures and real .docx files (pipeline is spec-agnostic)
- 26 real wiki pages (auto-stub filter excludes LLM-skipped pages)

### 6. Synthetic → Real swap-in
- Synthetic fixtures: 19 specs in `raw/{series}/{spec-id}/synthetic.md`
- Real .docx swap: `raw/{series}/{spec-id}/gXX.docx`
- Pipeline is spec-agnostic — same convert/parse/ingest code

## Performance (v12 benchmark)

- All 31 benchmarked routes under 200ms p95
- Spec pages: 3-5ms p95
- Compare view: 1-3ms p95 (after first Neo4j query)
- JSON APIs: 1-18ms p95
- Static assets: <3ms p95
- LLM streaming: 9-60s (model-bound)

## Security

- Neo4j bound to 127.0.0.1 (not exposed)
- Dashboard bound to 127.0.0.1:5001
- `.env` gitignored (line 10 of `.gitignore`)
- No auth layer (local dev only — see `docs/handoff.md` for production hardening)

## Versioning

Versions unified to `v12` across:
- `/api/summary` → `version: "v12"`
- `/api/openapi.json` → `info.version: "v12"`
- `/metrics` → `3gpp_dashboard_info{version="v12"} 1`

Plan saved at `.sisyphus/plans/3gpp-dashboard-v12.md`.

## See also

- [`docs/handoff.md`](handoff.md) — Production deployment guide
- [`docs/synthetic-specs.md`](synthetic-specs.md) — Synthetic fixture provenance
- [`docs/performance.md`](performance.md) — Latest benchmark
- [`README.md`](../README.md) — Setup and usage
