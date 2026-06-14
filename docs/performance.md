# 3GPP Dashboard — Performance Benchmark

**Generated**: 2026-06-14T16:58:10.716098
**Target**: http://127.0.0.1:5001
**Iterations per route**: 3
**Synthetic data**: 19 specs, 178 sections, 95 requirements, 26 wiki pages
**Dashboard version**: v12 (40 routes + 1 static, 31 benchmarked)

## Methodology

- Each route is hit N times sequentially
- p50 = median, p95 = 95th percentile, max = peak
- HTTP keep-alive enabled (single Client reused)
- Cold cache: not measured (would require separate process per route)
- Hardware: see VM spec in `docs/handoff.md`

## Results

| Method | Path | Description | p50 (ms) | p95 (ms) | max (ms) |
|--------|------|-------------|----------|----------|----------|
| GET | `/` | Landing page (with graph + wiki stats) | 59.5 | 88.5 | 88.5 |
| GET | `/specs` | Specs list | 44.1 | 45.2 | 45.2 |
| GET | `/specs/38.331` | Spec detail (NR RRC, largest) | 10.1 | 15.3 | 15.3 |
| GET | `/specs/37.324` | Spec detail (SDAP, smallest) | 3.0 | 4.1 | 4.1 |
| GET | `/compare` | Compare view (no q) | 1.5 | 1.6 | 1.6 |
| GET | `/compare?q=harq` | Compare view (HARQ query) | 1.9 | 3.0 | 3.0 |
| GET | `/concepts` | Concepts list | 15.3 | 18.3 | 18.3 |
| GET | `/concepts/harq` | Concept detail | 1.7 | 2.3 | 2.3 |
| GET | `/concepts?q=ldpc` | Concepts filtered | 2.2 | 2.8 | 2.8 |
| GET | `/concepts-diff` | Concept diff (v12) | 5.3 | 5.4 | 5.4 |
| GET | `/procedures` | Procedures list | 5.4 | 5.4 | 5.4 |
| GET | `/procedures/PROC-38.331-5` | Procedure detail | 2.2 | 4.7 | 4.7 |
| GET | `/graph/relationships` | Spec relationships graph | 3.4 | 3.5 | 3.5 |
| GET | `/graph/spec/38.331` | Spec graph (v12) | 7.6 | 7.6 | 7.6 |
| GET | `/graph/impact/REQ-38.331-5.3.5-001` | Impact analysis | 1.4 | 1.9 | 1.9 |
| GET | `/wiki/index` | Wiki index (v12) | 9.2 | 42.7 | 42.7 |
| GET | `/wiki/specs/38.331` | Wiki spec page | 1.5 | 1.7 | 1.7 |
| GET | `/cypher` | Cypher demo library | 1.5 | 1.9 | 1.9 |
| GET | `/concept-coverage` | Concept coverage (v12) | 9.1 | 10.3 | 10.3 |
| GET | `/release-notes` | Release notes | 1.2 | 1.5 | 1.5 |
| GET | `/sitemap-html` | Visual sitemap (v12) | 1.6 | 1.8 | 1.8 |
| GET | `/api/specs` | JSON: all specs | 1.2 | 1.9 | 1.9 |
| GET | `/api/concepts` | JSON: all concepts | 4.2 | 4.5 | 4.5 |
| GET | `/api/graph.json` | JSON: full graph | 424.1 | 430.5 | 430.5 |
| GET | `/api/summary` | JSON: summary (v12) | 9.9 | 11.9 | 11.9 |
| GET | `/api/openapi.json` | JSON: OpenAPI spec | 0.6 | 1.8 | 1.8 |
| GET | `/log` | Wiki log | 0.9 | 1.2 | 1.2 |
| GET | `/health` | Health probe | 6.5 | 8.2 | 8.2 |
| GET | `/metrics` | Prometheus metrics | 13.3 | 13.6 | 13.6 |
| GET | `/css/tokens.css` | Static CSS | 0.7 | 1.1 | 1.1 |
| GET | `/js/cytoscape-init.js` | Static JS | 0.6 | 1.1 | 1.1 |

## Observations

### Slow routes (>200ms p95)

- `/api/graph.json`: p95=430.5ms — investigate

### Fast routes (<50ms p50): 29


## v12 Success Criteria Compliance

- GraphDB query p95 < 100ms: ✅ PASS (worst p95 = 45.2ms)
- Dashboard page load < 2s: ✅ PASS (p95 = 88.5ms)
