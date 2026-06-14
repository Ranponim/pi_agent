#!/bin/bash
# Start the dashboard and verify all services.
# Run from project root: ./scripts/run_dev.sh

set -e
cd "$(dirname "$0")/.."

# shellcheck disable=SC1091
if [ -f .env ]; then
  set -a; source .env; set +a
else
  echo "❌ .env not found. Run ./scripts/setup.sh first."
  exit 1
fi

echo "==> Pre-flight checks..."

# Neo4j
if ! curl -sSf --max-time 3 http://127.0.0.1:7474 > /dev/null 2>&1; then
  echo "  ⚠️  Neo4j not responding. Starting via docker compose..."
  docker compose up -d neo4j
  sleep 5
fi
echo "  ✅ Neo4j: http://127.0.0.1:7474"

# VM Ollama
if [ -n "$OLLAMA_ENDPOINT" ] && [[ "$OLLAMA_ENDPOINT" != *"CHANGE-ME"* ]]; then
  if curl -sSf --max-time 5 "${OLLAMA_ENDPOINT}/api/tags" > /dev/null 2>&1; then
    echo "  ✅ VM Ollama: $OLLAMA_ENDPOINT"
  else
    echo "  ❌ VM Ollama not reachable: $OLLAMA_ENDPOINT"
    echo "     Dashboard will start but LLM features will fail."
  fi
else
  echo "  ⚠️  OLLAMA_ENDPOINT not set in .env"
fi

# Pi agent smoke
echo
echo "==> Pi agent smoke test..."
# shellcheck disable=SC1091
source .venv/bin/activate
if python -m pi-agent.runner health --model "$OLLAMA_MODEL" 2>&1 | head -3; then
  echo "  ✅ Pi agent healthy"
else
  echo "  ❌ Pi agent health check failed (see above)"
fi

# Start dashboard
echo
echo "==> Starting dashboard..."
echo "    http://${DASHBOARD_HOST}:${DASHBOARD_PORT}"
echo "    Press Ctrl+C to stop"
echo
exec python -m uvicorn dashboard.main:app --host "$DASHBOARD_HOST" --port "$DASHBOARD_PORT" --reload
