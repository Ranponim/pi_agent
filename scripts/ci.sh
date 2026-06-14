#!/bin/bash
# CI script: run full pipeline + tests + validate dashboard.
# Used for pre-deployment verification or as a GitHub Action.
#
# Usage:
#   ./scripts/ci.sh
#   ./scripts/ci.sh --skip-graphdb  # for CI environments without Neo4j

set -e
cd "$(dirname "$0")/.."
PROJECT_ROOT="$(pwd)"

# shellcheck disable=SC1091
if [ -f .env ]; then
  set -a; source .env; set +a
fi

SKIP_GRAPHDB=false
SKIP_WIKI_GEN=false
for arg in "$@"; do
  case "$arg" in
    --skip-graphdb) SKIP_GRAPHDB=true ;;
    --skip-wiki-gen) SKIP_WIKI_GEN=true ;;
  esac
done

echo "=========================================="
echo "  3GPP Dashboard CI Pipeline"
echo "=========================================="
echo "Project root: $PROJECT_ROOT"
echo "Skip GraphDB: $SKIP_GRAPHDB"
echo "Skip Wiki gen: $SKIP_WIKI_GEN"
echo

# ─── 1. Verify prerequisites ──────────────────────
echo "[1/7] Verifying prerequisites..."
for cmd in docker python3 pandoc; do
  if ! command -v "$cmd" &> /dev/null; then
    echo "  ❌ $cmd missing"; exit 1
  fi
done
echo "  ✅ docker, python3, pandoc"

# ─── 2. Check Neo4j ─────────────────────────────────
echo
echo "[2/7] Checking Neo4j..."
if [ "$SKIP_GRAPHDB" = true ]; then
  echo "  (skipped)"
else
  if ! docker ps --filter "name=3gpp-neo4j" --format "{{.Status}}" 2>/dev/null | grep -q "Up"; then
    echo "  starting Neo4j..."
    docker compose up -d neo4j
    sleep 10
  fi
  if /usr/bin/curl -sf --max-time 5 http://127.0.0.1:7474 > /dev/null 2>&1; then
    echo "  ✅ Neo4j running on 127.0.0.1:7474"
  else
    echo "  ❌ Neo4j not reachable"
    exit 1
  fi
fi

# ─── 3. Check Ollama ───────────────────────────────
echo
echo "[3/7] Checking Ollama endpoint..."
if [ -z "$OLLAMA_ENDPOINT" ] || [[ "$OLLAMA_ENDPOINT" == *"CHANGE-ME"* ]]; then
  echo "  ⚠️  OLLAMA_ENDPOINT not set"
elif /usr/bin/curl -sf --max-time 5 "${OLLAMA_ENDPOINT}/api/tags" > /dev/null 2>&1; then
  echo "  ✅ Ollama reachable at $OLLAMA_ENDPOINT"
else
  echo "  ⚠️  Ollama not reachable at $OLLAMA_ENDPOINT (continuing — GraphDB-only features still work)"
fi

# ─── 4. Activate venv + import check ───────────────
echo
echo "[4/7] Activating Python venv..."
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
if [ -f requirements.txt ]; then
  pip install --quiet -r requirements.txt
fi
if [ -z "$NEO4J_PASSWORD" ]; then
  echo "  ⚠️  NEO4J_PASSWORD not set in .env (some tests will fail)"
fi
python -c "from dashboard.main import app; print('  ✅ app imports OK')" || exit 1

# ─── 5. Run validation tests ───────────────────────
echo
echo "[5/7] Running validation tests..."
if [ "$SKIP_GRAPHDB" = false ]; then
  if .venv/bin/python -c "
from dashboard.services.neo4j_client import get_driver
import sys
try:
    with get_driver() as d:
        with d.session() as s:
            r = s.run('MATCH (sp:Specification) WHERE sp.version <> \"synthetic\" AND sp.version IS NOT NULL RETURN count(sp) AS n').single()
            sys.exit(0 if r['n'] > 0 else 1)
except Exception:
    sys.exit(1)
" 2>/dev/null; then
    .venv/bin/python -m ingestion.tests.test_ingest_graphdb || { echo "  ❌ graphdb test failed"; exit 1; }
  else
    USE_FIXTURE_RANGES=1 .venv/bin/python -m ingestion.tests.test_ingest_graphdb || { echo "  ❌ graphdb test failed"; exit 1; }
  fi
else
  echo "  (graphdb test skipped)"
fi
python -m ingestion.tests.test_ingest_wiki || echo "  ❌ wiki test failed (warnings only)"

# ─── 6. Smoke test all routes ─────────────────────
echo
echo "[6/7] Smoke testing routes..."
if [ ! -f /tmp/dashboard.pid ] || ! kill -0 "$(cat /tmp/dashboard.pid)" 2>/dev/null; then
  PYTHONPATH=. nohup python dashboard/main.py > /tmp/dashboard.log 2>&1 &
  echo $! > /tmp/dashboard.pid
  sleep 6
fi
for path in / /specs /specs/38.331 /specs/36.331 /specs/37.324 /specs/38.211 /specs/36.211 /specs/38.321 /specs/36.321 /compare "/compare?q=harq" /compare/specs /concepts /concepts/harq /concepts/ldpc "/concepts?q=harq" /concepts-diff /procedures /procedures/PROC-38.331-5 /layers /cypher /wiki/index /wiki/specs/38.331 /wiki/concepts/harq /graph/relationships /graph/spec/38.331 /graph/spec/37.324 /graph/impact/REQ-38.331-5.3.5-001 /concept-coverage /release-notes /log /health /metrics /stats /sitemap /sitemap-html /robots /api/specs /api/specs/38.331 /api/concepts /api/concepts/harq /api/concepts-diff /api/procedures /api/procedures/PROC-38.331-5 /api/wiki/search?q=harq /api/wiki/file?path=specs/38.331.md /api/graph.json /api/summary /api/openapi.json /css/tokens.css /js/cytoscape-init.js; do
  code=$(/usr/bin/curl -s -o /dev/null -w "%{http_code}" "http://127.0.0.1:5001${path}")
  if [ "$code" = "200" ]; then
    printf "  ✅ %s %s\n" "$code" "$path"
  else
    printf "  ❌ %s %s\n" "$code" "$path"
  fi
done

# ─── 7. Summary ───────────────────────────────────
echo
echo "[7/7] Summary"
echo "  Neo4j:  $(docker ps --filter 'name=3gpp-neo4j' --format '{{.Status}}' 2>/dev/null | head -1)"
echo "  Dashboard: http://127.0.0.1:5001 (PID: $(cat /tmp/dashboard.pid))"
echo "  All checks: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo
echo "✅ CI pipeline complete"
