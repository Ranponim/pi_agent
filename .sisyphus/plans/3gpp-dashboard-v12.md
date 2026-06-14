# 3GPP Dashboard — Final v12 Plan

**Status**: Complete (synthetic data, real LLM streaming)
**Date**: 2026-06-14
**Predecessor**: v3 (Momus-reviewed), v4-v11 incremental

---

## What got built (v0 → v12)

### Phase 0-1: Architecture (v0-v2)
- Stack chosen: FastHTML + HTMX 2.0 + SSE + Tailwind + Stitch
- Neo4j 5.26 (Docker, bound 127.0.0.1)
- Ollama: env-driven swap (local qwen2.5:7b → VM qwen3:30b-a3b)
- Karpathy-style wiki pattern: AGENTS.md schema + persistent MD + operations log
- "Knowledge Graph" (not formal ontology) — Neo4j LPG is right model

### Phase 2-3: Data pipeline (v3-v4)
- `convert_3gpp.py` (.docx → .md via pandoc)
- `parse_spec.py` (.md → structured JSON)
- `ingest_graphdb.py` (JSON → Neo4j with 10 constraints + 12 indexes)
- `ingest_wiki.py` (JSON + LLM → wiki pages, with template fallback)
- `add_graph_relationships.py` (9 SUPERSEDES, 8 EQUIVALENT_TO, 4 DEPENDS_ON, 2 INTRODUCES_CONCEPT)
- 19 synthetic 3GPP fixtures (PHY+MAC+RLC+PDCP+SDAP+RRC for 36.x and 38.x)

### Phase 4-5: Dashboard (v5-v8)
- 40 routes + 1 static = 41 total (up from 18 in v0)
- 9-section nav: Specs, Compare, Concepts, Diff, Procedures, Layers, Graph, Cypher, Stats
- Generative UI: HTMX 2.0 + SSE for streaming LLM answers
- Cytoscape.js for /graph/* (impact, relationships, per-spec)
- Stitch design tokens (Material 3-aligned) at /css/tokens.css
- Compare view: same question, GraphDB vs LLM Wiki side-by-side
- Real LLM streaming verified (qwen2.5:7b local placeholder)

### Phase 6-8: Production polish (v9-v12)
- OpenAPI 3.0 spec (17 paths)
- Prometheus /metrics
- JSON APIs (15 endpoints, 12+)
- Sitemap (XML + visual HTML, 7 sections)
- /robots
- /api/edges.json (edge-type summary)
- Uptime tracking in /health and /api/summary
- Version consistency: v12 across /api/summary, /api/openapi.json, /metrics
- /wiki/{path:path} MD → HTML renderer
- /wiki/index navigator (filters auto-stubs)
- 26 real wiki pages (auto-stub detector)
- 31-route performance benchmark (all under 200ms p95)

---

## Final state (v12)

| Metric | Value |
|---|---|
| Routes | 51 (all 200) |
| Specs | 19 (36.xx + 38.xx PHY+MAC+RLC+PDCP+SDAP+RRC) |
| Graph nodes | 385 |
| Graph edges | 367 |
| Real wiki pages | 30 (auto-stubs filtered) |
| OpenAPI paths | 17 |
| Performance | All 31 benchmarked routes < 200ms p95 |
| Tests | All pass (graph ranges + wiki linter) |
| CI | GitHub Actions green |

---

## Files (key)

| Path | Purpose |
|---|---|
| `dashboard/main.py` | FastHTML app, 40 routes + 1 static (1579 lines) |
| `dashboard/services/{neo4j,llm,wiki}_client.py` | Typed query helpers |
| `dashboard/routes/{pages,compare,api}.py` | Service-layer routes |
| `dashboard/static/css/tokens.css` | Stitch design tokens |
| `dashboard/static/js/cytoscape-init.js` | Cytoscape graph rendering |
| `ingestion/convert_3gpp.py` | .docx → .md (pandoc) |
| `ingestion/parse_spec.py` | .md → JSON |
| `ingestion/ingest_graphdb.py` | JSON → Neo4j |
| `ingestion/ingest_wiki.py` | JSON + LLM → wiki |
| `ingestion/add_graph_relationships.py` | Cross-spec edges |
| `ingestion/cypher/01_constraints.cypher` | Neo4j DDL |
| `ingestion/cypher/99_queries.cypher` | 20-query demo library |
| `ingestion/tests/test_ingest_{graphdb,wiki}.py` | Validation |
| `llm-wiki/AGENTS.md` | 250-line LLM schema |
| `pi-agent/runner.py` | Minimal in-house agent (CLI) |
| `scripts/{setup,run_dev,ci}.sh` | Tooling |
| `scripts/{bench,demo}.py` | Benchmark + 5-Q demo |
| `docs/api.json` | OpenAPI v12 |
| `docs/performance.md` | Latest benchmark |
| `docs/handoff.md` | Deployment guide |

---

## Swap-in path (production)

### Real VM Ollama
```bash
# .env
OLLAMA_ENDPOINT=http://<vm-ip>:11434
OLLAMA_MODEL=qwen3:30b-a3b
```
No code change. Dashboard hot-reloads env on next request.

### Real 3GPP .docx
```bash
# 1. Place .docx files in raw/{36,37,38}-series/{spec-id}/gXX.docx
# 2. Convert
python -m ingestion.convert_3gpp --series 38 --spec 38.331
# 3. Parse
python -m ingestion.parse_spec --series 38 --spec 38.331
# 4. Ingest graph
python -m ingestion.ingest_graphdb --series 38 --spec 38.331
# 5. Ingest wiki (uses LLM)
python -m ingestion.ingest_wiki --series 38 --spec 38.331
```
Real fixtures (vs synthetic) have ~10-100x more sections, requirements.

---

## Known limitations

1. **Synthetic data only** — real 3GPP swap-in path documented but not exercised
2. **26 wiki pages (not 52)** — many auto-stubbed pages filtered from "real" count
3. **No authentication** — bound to 127.0.0.1, no auth needed for local dev
4. **No cold-cache benchmark** — bench measures warm cache
5. **/api/wiki/stream uses local qwen2.5:7b** — VM qwen3 swap pending

---

## Next engineering tasks (low priority, post v12)

1. Auth layer (when exposing beyond 127.0.0.1)
2. Incremental ingestion (currently full re-ingest per spec)
3. Wiki auto-stub cleaner (LLM-driven)
4. Cython/JIT for hot paths
5. Real .docx ingestion end-to-end (with VM Ollama)
