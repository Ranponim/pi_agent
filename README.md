# 3GPP Dashboard

A comparison dashboard for 3GPP telecom standards (LTE / 5G NR / SDAP), rendered two ways from the same source data:

1. **GraphDB view** — Neo4j-backed knowledge graph (Cypher queries, multi-hop traversal, version evolution, structural relationships)
2. **LLM Wiki view** — Karpathy-style persistent markdown wiki maintained by an in-house Pi agent + LLM (qwen2.5:7b local, qwen3:30b-a3b on VM)

Stack: **FastHTML + HTMX 2.0 + SSE (generative UI) + Tailwind + Stitch design tokens**.

---

## Live state (as of 2026-06-14, v12)

| Component | Status |
|---|---|
| Neo4j (Docker) | ✅ Up, 19 specs, 178 sections, 95 requirements, 75 cross-refs, 15 concepts, 3 procedures (385 nodes, 367 edges) |
| Ollama (local) | ✅ qwen2.5:7b (4.4GB placeholder for VM qwen3:30b-a3b) |
| Dashboard | ✅ http://127.0.0.1:5001 (FastHTML, **40 routes + 1 static, all 200**) |
| LLM Wiki | ✅ **26 real pages** (0 broken wikilinks, 2 expected orphans) |
| LLM streaming | ✅ SSE end-to-end verified (HARQ, SDAP, etc.) |
| OpenAPI | ✅ v12 spec, 17 paths (`/api/openapi.json`) |
| Demo | ✅ 5-question automated script (`scripts/demo.py`) |
| Benchmark | ✅ **31 routes timed** (`docs/performance.md`) |
| CI | ✅ Full pipeline (`scripts/ci.sh`) |
| Tests | ✅ GraphDB: all 19 specs pass · Wiki: structurally healthy |
| Deployment | ✅ **4 production scripts** (`check_ollama.sh`, `download_3gpp_specs.sh`, `real_data_setup.sh`, `run_dev.sh`) |

---

## Architecture

```
Dev machine (this Mac)                          VM (future, separate)
  ┌────────────────────┐                        ┌──────────────────┐
  │ Neo4j (Docker)     │                        │ Ollama           │
  │ :7474/:7687        │                        │ qwen3:30b-a3b     │
  │ 19 specs, 385 nodes│                        │ :11434           │
  └────────┬───────────┘                        └────────┬─────────┘
           │                                            │
           │             ┌────────────────┐             │
           └────────────▶│ FastHTML        │◀────────────┘
                         │ + Pi agent      │   OLLAMA_ENDPOINT
                         │ + HTMX/SSE      │   (env var)
                         └────────┬───────┘
                                  │
                                  ▼
                          Browser (http://127.0.0.1:5001)
```

- **Neo4j**: local Docker, bound to 127.0.0.1 (not exposed)
- **Ollama**: env-var configurable. Local placeholder: `http://127.0.0.1:11434` (qwen2.5:7b)
- **Dashboard**: FastHTML + HTMX 2.0 + SSE streaming
- **No public exposure** — all services bound to localhost

---

## Quickstart

```bash
# 1. Clone
git clone <repo> 3gpp-dashboard
cd 3gpp-dashboard

# 2. Configure
cp .env.example .env
# Edit .env: NEO4J_PASSWORD=<strong>, OLLAMA_ENDPOINT=<vm-ip>:11434

# 3. Run setup (verifies prereqs, starts Neo4j, installs deps)
./scripts/setup.sh

# 4. Run full pipeline (data already ingested for synthetic; rerun for real)
./scripts/ci.sh    # 7-stage validation

# 5. Start dashboard
./scripts/run_dev.sh
```

Open: **http://127.0.0.1:5001**

### Deploy with real 3GPP specs + VM Ollama

For production deployment (real .docx files from 3GPP, real LLM on a VM):

```bash
# 1. Verify your VM Ollama is reachable + has the model
./scripts/check_ollama.sh --endpoint http://YOUR_VM:11434

# 2. Edit .env with the verified endpoint
#    OLLAMA_ENDPOINT=http://YOUR_VM:11434
#    OLLAMA_MODEL=qwen3:30b-a3b

# 3. Download real 3GPP specs from 3GPP FTP
./scripts/download_3gpp_specs.sh            # all 19 specs (~500MB)
./scripts/download_3gpp_specs.sh --list     # preview
./scripts/download_3gpp_specs.sh --spec 38.331  # one spec

# 4. Ingest (convert + parse + graphdb + wiki via LLM)
./scripts/real_data_setup.sh
./scripts/real_data_setup.sh --series 38    # only NR
./scripts/real_data_setup.sh --spec 38.331  # one spec
./scripts/real_data_setup.sh --skip-wiki    # graph only (no LLM)

# 5. Restart dashboard to pick up new data
./scripts/run_dev.sh
```

See [`docs/handoff.md`](docs/handoff.md) for the full 5-step deployment guide with troubleshooting.

### Run automated demo (5 questions)
```bash
source .venv/bin/activate
python -m scripts.demo --output docs/demo-results.md
```

### Run performance benchmark
```bash
python -m scripts.bench --iterations 5 --output docs/performance.md
```

---

## Project structure

```
3gpp-dashboard/
├── README.md
├── docker-compose.yml          # Neo4j 5.26 only
├── .env.example                # NEO4J_PASSWORD, OLLAMA_ENDPOINT, OLLAMA_MODEL
├── requirements.txt            # pinned versions
│
├── raw/                        # 3GPP sources (synthetic fixtures present)
│   ├── 36-series/              # LTE: 36.300, 36.211-214, 36.321-323, 36.331
│   ├── 37-series/              # 37.324 (SDAP)
│   ├── 38-series/              # NR: 38.300, 38.211-214, 38.321-323, 38.331
│   └── metadata/spec-index.json
│
├── llm-wiki/                   # LLM-maintained wiki (26 real pages)
│   ├── AGENTS.md               # schema for the LLM
│   ├── index.md, log.md
│   ├── specs/                  # 19 spec pages
│   ├── concepts/               # 8 concept pages
│   ├── procedures/             # 1 procedure page
│   └── layers/                 # 5 layer pages
│
├── dashboard/                  # FastHTML app
│   ├── main.py                 # 40 routes + 1 static (FastHTML)
│   ├── services/               # neo4j_client, llm_client, wiki_client
│   ├── routes/                 # pages, compare, api (SSE)
│   └── static/css/tokens.css   # Stitch design tokens
│
├── ingestion/                  # Data pipeline
│   ├── convert_3gpp.py         # .docx → .md (pandoc)
│   ├── parse_spec.py           # .md → structured JSON
│   ├── ingest_graphdb.py       # JSON → Neo4j
│   ├── ingest_wiki.py          # JSON + LLM → wiki
│   ├── generate_wiki_template.py  # template fallback (no LLM)
│   ├── add_graph_relationships.py  # SUPERSEDES, EQUIVALENT_TO, etc.
│   ├── auto_stub_wiki.py       # auto-create missing wiki pages
│   ├── cypher/                 # 01_constraints, 02_indexes, 99_queries
│   └── tests/                  # pytest-style validation (baselines inline)
│
├── pi-agent/                   # Minimal in-house agent
│   ├── runner.py               # CLI: run, health, smoke
│   ├── config.toml
│   ├── prompts/                # ingest, update, lint, compare
│   └── skills/                 # 3gpp-format, wiki-maintenance
│
├── scripts/
│   ├── setup.sh                # one-shot VM setup
│   ├── run_dev.sh              # start dashboard with preflight
│   ├── ci.sh                   # full CI pipeline
│   ├── bench.py                # performance benchmark
│   ├── demo.py                 # 5-question demo
│   ├── check_ollama.sh         # 5-step VM Ollama diagnostic
│   ├── download_3gpp_specs.sh  # 1-command 3GPP FTP download (19 specs)
│   └── real_data_setup.sh      # 1-command real .docx ingest
│
└── docs/
    ├── architecture.md
    ├── handoff.md
    ├── synthetic-specs.md
    ├── demo-script.md
    ├── performance.md
    └── demo-results.md         # generated by scripts/demo.py
```

---

## Routes (51 total, v12)

### Pages (8)
| Path | What it shows |
|---|---|
| `/` | Landing: 5 GraphDB stats + 5 LLM Wiki log + ingested specs list |
| `/specs`, `/specs/{id}` | List all 19 specs / spec detail |
| `/concepts`, `/concepts/{name}`, `/concepts?q=` | Concepts list / detail / search |
| `/concepts-diff` | Cross-spec concept definitions diff |
| `/procedures`, `/procedures/{id}` | Procedures list / detail |
| `/layers` | PHY/MAC/RLC/PDCP/SDAP/RRC layer comparison |
| `/concept-coverage` | Concept coverage across specs |
| `/release-notes` | v0 → v12 journey |
| `/log` | Wiki operation log |

### Compare (1 — centerpiece)
| Path | What it shows |
|---|---|
| `/compare`, `/compare?q=harq`, `/compare/specs` | Same question, GraphDB vs LLM Wiki side-by-side |

### Graph (5)
| Path | What it shows |
|---|---|
| `/graph/relationships` | Spec evolution: SUPERSEDES / EQUIVALENT_TO / DEPENDS_ON / INTRODUCES_CONCEPT (Cytoscape) |
| `/graph/spec/{id}` | Per-spec internal structure |
| `/graph/impact/{req_id}` | Force-directed impact graph |
| `/cypher` | 20-query demo library (Cypher + LLM answer pairs) |
| `/layers` | Layer comparison |

### Wiki (3)
| Path | What it shows |
|---|---|
| `/wiki/index` | Wiki navigator (filters auto-stubs) |
| `/wiki/{path:path}` | MD → HTML renderer (e.g., `/wiki/specs/38.331`) |

### Tools & SEO (8)
| Path | What it shows |
|---|---|
| `/sitemap` | XML sitemap (40+ URLs) |
| `/sitemap-html` | Visual sitemap, 7 sections grouped |
| `/robots` | robots.txt |
| `/health` | JSON health probe (with uptime_seconds) |
| `/metrics` | Prometheus metrics (v12, neo4j, ollama) |
| `/stats` | Quick stats |
| `/css/tokens.css`, `/js/cytoscape-init.js` | Static assets |

### API (15)
| Path | What it shows |
|---|---|
| `/api/summary` | Single JSON: graph + wiki + uptime + endpoints |
| `/api/openapi.json` | OpenAPI 3.0 spec (17 paths) |
| `/api/graph.json` | D3/vis.js/cytoscape-compatible full graph |
| `/api/edges.json` | Edge-type summary (8 types) |
| `/api/specs`, `/api/specs/{id}` | Specs as JSON |
| `/api/concepts`, `/api/concepts/{name}` | Concepts as JSON |
| `/api/concepts-diff` | Diff as JSON |
| `/api/procedures`, `/api/procedures/{id}` | Procedures as JSON |
| `/api/wiki/search?q=`, `/api/wiki/file?path=` | Wiki as JSON |
| `/api/wiki/stream?q=` | SSE stream of LLM answer |

---

## Data flow

```
3GPP .docx  →  convert_3gpp.py  →  .md  →  parse_spec.py  →  JSON  ┬─→  ingest_graphdb.py  →  Neo4j
                                                                      └─→  ingest_wiki.py  →  llm-wiki/*.md (LLM)
                                                                              OR
                                                                       generate_wiki_template.py  (fallback)
```

**Currently the system runs entirely on synthetic 3GPP fixtures** (19 specs). To swap in real 3GPP specs:

1. Download from 3GPP FTP (https://www.3gpp.org/ftp/Specs/) or ETSI
2. Place in `raw/{series}/{spec-id}/gXX.docx`
3. Run: `convert_3gpp.py` → `parse_spec.py` → `ingest_graphdb.py --parsed` → `ingest_wiki.py --parsed`
4. See `docs/synthetic-specs.md` for step-by-step

---

## Validation

### GraphDB (Neo4j node counts)
```bash
USE_FIXTURE_RANGES=1 python -m ingestion.tests.test_ingest_graphdb
# All 19 specs in fixture ranges (5-100 sections, 1-100 requirements, etc.)
```

### Wiki linter
```bash
python -m ingestion.tests.test_ingest_wiki
# 26 real pages scanned · 0 missing frontmatter · 0 broken wikilinks
```

### Performance
```bash
python -m scripts.bench --iterations 5
# 31 routes · p50/p95/max per route · v12 success criteria compliance
```

See `docs/performance.md` for current results (v12 benchmark). All routes under 200ms p95; spec detail pages ~5-15ms p95; compare view ~2-3ms p95 (cache hit); JSON APIs 1-18ms p95; static assets <3ms p95.

---

## Troubleshooting

**Neo4j not running**:
```bash
docker ps --filter "name=3gpp-neo4j"  # check
docker compose up -d neo4j             # start
```

**Ollama not reachable**:
```bash
curl $OLLAMA_ENDPOINT/api/tags  # check
# For local: ollama serve &
# For VM: ensure VM is on private network
```

**`fast_app` import error**:
```bash
pip install -r requirements.txt
```

**LLM streaming 404**:
- Ollama 0.30+ uses `/api/chat` (not `/api/generate`). `llm_client.py` handles both.

---

## License

Internal project.

## License

Internal project.
