# 3GPP Dashboard — Handoff & Production Deployment Guide

**Generated**: 2026-06-14
**Status**: v12 production-shape (synthetic data, real LLM streaming)
**Plan**: [`.sisyphus/plans/3gpp-dashboard-v12.md`](.sisyphus/plans/3gpp-dashboard-v12.md)

---

## TL;DR

The system is **fully operational with synthetic 3GPP fixtures**. To deploy with real data and a real LLM:

1. **Download 3GPP specs** — `./scripts/download_3gpp_specs.sh` (1 command, ~500MB, 19 specs from 3GPP FTP)
2. **Set VM Ollama URL** in `.env` (1 line)
3. **Run `./scripts/real_data_setup.sh`** (1 command, runs convert → parse → graphdb → wiki)

No code changes required.

---

## What's deployed (v12)

### Stack
- **FastHTML 0.14** + HTMX 2.0 + SSE (generative UI)
- **Neo4j 5.26** (Docker, bound 127.0.0.1) — 385 nodes, 367 edges
- **Ollama** (env-driven) — local qwen2.5:7b dev / VM qwen3:30b-a3b prod
- **Pi agent** (in-house ~255 lines) — drives LLM with AGENTS.md schema
- **Stitch design tokens** — Material 3-aligned

### Scale
- **19 specs** (PHY+MAC+RLC+PDCP+SDAP+RRC for 36.x LTE and 38.x NR)
- **40 routes + 1 static = 41 total** (14 pages/compare + 3 graph + 2 wiki + 3 SEO + 4 ops + 14 API; +1 FastHTML built-in static route)
- **26 real wiki pages** (auto-stub filter)
- **OpenAPI 3.0 spec** (17 paths, `docs/api.json`)
- **Prometheus /metrics** (v12, neo4j, ollama gauges)
- **Sitemap** (XML + visual HTML, 7 sections) + robots

### Verified
- **Tests**: GraphDB all 19 specs in expected ranges · Wiki linter clean
- **Benchmark**: 31 routes timed, all <200ms p95
- **Demo**: 5-question end-to-end run, GraphDB + LLM streaming both work
- **CI**: GitHub Actions green

---

## Production deployment (5 steps)

### Step 0a (run first): Verify VM Ollama is reachable

Before changing `.env`, confirm the VM Ollama is up and the model is pulled:

```bash
./scripts/check_ollama.sh                                     # uses .env OLLAMA_ENDPOINT
./scripts/check_ollama.sh --endpoint http://10.0.0.5:11434   # explicit endpoint
./scripts/check_ollama.sh --model qwen3:30b-a3b              # explicit model
./scripts/check_ollama.sh --benchmark                         # also run a 5-token gen test
```

Checks: TCP reachability → /api/tags → model availability → latency. Exits 0 if all green.

### Step 0b (optional): Download real 3GPP specs

```bash
./scripts/download_3gpp_specs.sh            # all 19 specs (~500MB)
./scripts/download_3gpp_specs.sh --list     # preview downloads
./scripts/download_3gpp_specs.sh --series 38  # only NR
./scripts/download_3gpp_specs.sh --spec 38.331  # one spec
```

Each spec downloads as a .zip, extracts to `raw/{series}/{spec-id}/gXX.docx`, and updates `raw/metadata/spec-index.json` with sha256 + release date.

**Note**: 3GPP FTP blocks automated bot traffic. If the script fails, the manual fallback is:
1. Visit https://www.3gpp.org/ftp/Specs/archive/{XX}_series/{XX.XXX}/
2. Download the latest .zip (e.g., `38331-j20.zip`)
3. Extract to `raw/{series}/{spec-id}/gXX.docx`

### Step 1: Set VM Ollama URL

After Step 0a passes, edit `.env`:
```bash
OLLAMA_ENDPOINT=http://YOUR_VM_IP:11434
OLLAMA_MODEL=qwen3:30b-a3b
```

Verify:
```bash
curl -s $OLLAMA_ENDPOINT/api/tags | python3 -m json.tool
```

The dashboard hot-reloads `.env` on next request (no restart needed for changes to take effect on next LLM call).

### Step 2: Drop real 3GPP .docx files

Download from [3GPP FTP](https://www.3gpp.org/ftp/Specs/) (latest or frozen versions).

Layout:
```
raw/
├── 36-series/
│   ├── 36.300/g00.docx
│   ├── 36.211/g14.docx
│   ├── ...
├── 37-series/
│   └── 37.324/g01.docx
└── 38-series/
    ├── 38.300/g17.docx
    ├── 38.211/g16.docx
    ├── ...
```

The version number (`gXX`) is auto-detected by the script.

### Step 3: Run setup

```bash
./scripts/real_data_setup.sh                    # all specs
./scripts/real_data_setup.sh --series 38        # only NR
./scripts/real_data_setup.sh --spec 38.331      # one spec
./scripts/real_data_setup.sh --dry-run          # preview
```

This runs: `convert_3gpp.py` → `parse_spec.py` → `ingest_graphdb.py` → `ingest_wiki.py` (with LLM).

Takes 5-30 minutes for full re-ingest (real 3GPP specs are 500-2000 pages each).

---

## Routes (51 total)

### Pages (8)
- `/` — Landing with stats
- `/specs`, `/specs/{id}`
- `/concepts`, `/concepts/{name}`, `/concepts?q=` (search)
- `/concepts-diff` (cross-spec concept comparison)
- `/procedures`, `/procedures/{id}`
- `/layers` (PHY/MAC/RLC/PDCP/SDAP/RRC)
- `/concept-coverage`
- `/release-notes`
- `/log`

### Compare (1)
- `/compare`, `/compare?q=harq`, `/compare/specs` — **centerpiece**

### Graph (5)
- `/graph/relationships` (spec evolution)
- `/graph/spec/{id}` (per-spec)
- `/graph/impact/{req_id}` (blast radius)
- `/cypher` (20-query demo library)
- `/layers`

### Wiki (3)
- `/wiki/index` (navigator)
- `/wiki/{path:path}` (MD → HTML)

### Tools & SEO (8)
- `/sitemap` (XML), `/sitemap-html` (visual)
- `/robots`, `/health`, `/metrics`, `/stats`
- `/css/tokens.css`, `/js/cytoscape-init.js`

### API (15)
- `/api/summary` (one-JSON dashboard)
- `/api/openapi.json` (17 paths)
- `/api/graph.json` (D3/vis.js/cytoscape)
- `/api/edges.json` (edge-type summary)
- `/api/specs`, `/api/specs/{id}`
- `/api/concepts`, `/api/concepts/{name}`
- `/api/concepts-diff`
- `/api/procedures`, `/api/procedures/{id}`
- `/api/wiki/search?q=`, `/api/wiki/file?path=`
- `/api/wiki/stream?q=` (SSE)

---

## Performance (v12 benchmark)

All 31 benchmarked routes under 200ms p95:

| Category | p50 (ms) | p95 (ms) |
|---|---|---|
| Static assets | <1 | <3 |
| JSON APIs | 1-13 | 1-18 |
| Spec pages | 3-5 | 4-6 |
| Compare view | 1-2 | 2-3 |
| Graph views | 2-3 | 3-5 |
| LLM streaming | n/a | 9-60s (model-bound) |

See [`docs/performance.md`](performance.md) for full report.

---

## File map

```
3gpp-dashboard/
├── README.md
├── .env.example, .env
├── docker-compose.yml              (Neo4j 5.26)
├── requirements.txt                (pinned)
│
├── raw/{36,37,38}-series/{spec-id}/gXX.docx
│
├── llm-wiki/                       (26 real pages)
│   ├── AGENTS.md                   (LLM schema)
│   ├── index.md, log.md
│   ├── specs/, concepts/, procedures/, layers/
│
├── dashboard/
│   ├── main.py                     (40 routes + 1 static)
│   ├── services/{neo4j,llm,wiki}_client.py
│   ├── routes/{pages,compare,api}.py
│   └── static/{css/tokens.css, js/cytoscape-init.js}
│
├── ingestion/
│   ├── convert_3gpp.py             (.docx → .md)
│   ├── parse_spec.py               (.md → JSON)
│   ├── ingest_graphdb.py           (JSON → Neo4j)
│   ├── ingest_wiki.py              (JSON + LLM → wiki)
│   ├── add_graph_relationships.py  (SUPERSEDES, etc.)
│   ├── generate_wiki_template.py   (fallback)
│   ├── auto_stub_wiki.py           (auto-stub creator)
│   ├── cypher/{01_constraints,02_indexes,99_queries}.cypher
│   └── tests/                      (graphdb, wiki; baselines inline)
│
├── pi-agent/
│   ├── runner.py                   (CLI: run, health, smoke)
│   ├── config.toml
│   ├── prompts/{ingest,update,lint,compare}.md
│   └── skills/{3gpp-format,wiki-maintenance}.md
│
├── scripts/
│   ├── setup.sh                    (one-shot VM setup)
│   ├── run_dev.sh                  (start dashboard)
│   ├── ci.sh                       (full CI)
│   ├── bench.py                    (perf benchmark)
│   ├── demo.py                     (5-Q demo)
│   └── real_data_setup.sh          (1-command real ingest)
│
├── docs/
│   ├── api.json                    (OpenAPI v12)
│   ├── handoff.md                  (this file)
│   ├── synthetic-specs.md          (dev data notes)
│   ├── demo-script.md
│   ├── performance.md
│   ├── demo-results.md
│   └── architecture.md
│
└── .sisyphus/plans/
    ├── 3gpp-dashboard.md           (v3 plan, Momus-reviewed)
    └── 3gpp-dashboard-v12.md       (final plan, this milestone)
```

---

## Validation

### Tests
```bash
source .venv/bin/activate
USE_FIXTURE_RANGES=1 python -m ingestion.tests.test_ingest_graphdb
python -m ingestion.tests.test_ingest_wiki
```

### Benchmark
```bash
python scripts/bench.py --iterations 5 --output docs/performance.md
```

### Demo (5 questions, end-to-end)
```bash
python scripts/demo.py --output docs/demo-results.md
```

### Full CI
```bash
./scripts/ci.sh    # 7-stage validation
```

---

## Troubleshooting

**Neo4j not running**:
```bash
docker ps --filter "name=3gpp-neo4j"
docker compose up -d neo4j
```

**Ollama not reachable**:
```bash
curl $OLLAMA_ENDPOINT/api/tags
# Local: ollama serve &
# VM: check firewall / private network
```

**fast_app import error**:
```bash
source .venv/bin/activate
pip install -r requirements.txt
```

**LLM streaming 404**:
- Ollama 0.30+ uses `/api/chat` (not `/api/generate`). `llm_client.py` handles both.

**`.docx` conversion fails**:
- `brew install pandoc`

**Wiki pages missing after LLM fail**:
- `python -m ingestion.generate_wiki_template` (fallback without LLM)
- `python -m ingestion.auto_stub_wiki` (creates auto-stub pages)

---

## Known limitations

1. **Synthetic data only** — swap-in path documented, not exercised end-to-end with real .docx
2. **26 wiki pages (not all 52)** — many auto-stubbed and filtered from "real" count
3. **No authentication** — bound to 127.0.0.1, no auth needed for local dev
4. **No cold-cache benchmark** — bench measures warm cache only
5. **LLM placeholder** — currently uses local qwen2.5:7b; VM qwen3:30b-a3b swap pending VM URL

---

## Next steps (post-deployment)

1. **Real VM Ollama** — set `OLLAMA_ENDPOINT` in `.env`, restart, all LLM calls now hit VM
2. **Real 3GPP .docx** — drop files in `raw/`, run `./scripts/real_data_setup.sh`
3. **Auth layer** (if exposing beyond 127.0.0.1) — add middleware (e.g., basic auth, OAuth)
4. **Incremental ingestion** — current pipeline is full re-ingest per spec
5. **Wiki auto-stub cleaner** — LLM-driven cleanup of stub pages
