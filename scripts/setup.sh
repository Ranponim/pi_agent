#!/bin/bash
# Setup script for 3GPP dashboard dev environment.
# Run from project root: ./scripts/setup.sh

set -e

cd "$(dirname "$0")/.."
PROJECT_ROOT="$(pwd)"

echo "==> Project root: $PROJECT_ROOT"
echo

# ─── 1. Verify prerequisites ─────────────────────────────────
echo "==> Checking prerequisites..."

check_cmd() {
  if ! command -v "$1" &> /dev/null; then
    echo "  ❌ $1 missing"
    return 1
  else
    echo "  ✅ $1 found: $(command -v $1)"
  fi
}

PREREQ_OK=true
check_cmd docker         || PREREQ_OK=false
check_cmd "docker compose" || check_cmd docker-compose || PREREQ_OK=false
check_cmd python3        || PREREQ_OK=false
check_cmd pandoc         || PREREQ_OK=false
check_cmd soffice        || check_cmd libreoffice || PREREQ_OK=false
check_cmd git            || PREREQ_OK=false

if [ "$PREREQ_OK" = false ]; then
  echo
  echo "❌ Missing prerequisites. Install on macOS with:"
  echo "   brew install pandoc libreoffice docker"
  exit 1
fi

# ─── 2. .env file ───────────────────────────────────────────
echo
echo "==> Checking .env file..."
if [ ! -f .env ]; then
  if [ -f .env.example ]; then
    cp .env.example .env
    echo "  ⚠️  .env created from .env.example. EDIT IT NOW to set OLLAMA_ENDPOINT and NEO4J_PASSWORD."
  else
    echo "  ❌ .env.example not found"
    exit 1
  fi
else
  echo "  ✅ .env exists"
fi

# ─── 3. Verify VM Ollama endpoint ────────────────────────────
echo
echo "==> Checking VM Ollama endpoint..."
# shellcheck disable=SC1091
set -a; source .env; set +a
if [ -z "$OLLAMA_ENDPOINT" ] || [[ "$OLLAMA_ENDPOINT" == *"CHANGE-ME"* ]]; then
  echo "  ⚠️  OLLAMA_ENDPOINT not set in .env. Set it to your VM's Ollama URL."
  echo "     Example: OLLAMA_ENDPOINT=http://192.168.1.100:11434"
else
  if curl -sSf --max-time 5 "${OLLAMA_ENDPOINT}/api/tags" > /dev/null 2>&1; then
    echo "  ✅ OLLAMA_ENDPOINT reachable: $OLLAMA_ENDPOINT"
    MODEL_COUNT=$(curl -sSf "${OLLAMA_ENDPOINT}/api/tags" | python3 -c "import json,sys; print(len(json.load(sys.stdin).get('models', [])))" 2>/dev/null || echo "?")
    echo "     Available models: $MODEL_COUNT"
  else
    echo "  ❌ OLLAMA_ENDPOINT not reachable: $OLLAMA_ENDPOINT"
    echo "     Check VM is up, firewall allows connection, and Ollama is running."
  fi
fi

# ─── 4. Python venv ─────────────────────────────────────────
echo
echo "==> Setting up Python venv..."
if [ ! -d .venv ]; then
  python3 -m venv .venv
  echo "  ✅ venv created"
else
  echo "  ✅ venv exists"
fi
# shellcheck disable=SC1091
source .venv/bin/activate
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt
echo "  ✅ dependencies installed"

# ─── 5. Neo4j Docker ────────────────────────────────────────
echo
echo "==> Starting Neo4j (Docker)..."
docker compose up -d neo4j
echo "  Waiting for Neo4j to be ready..."
for i in {1..30}; do
  if curl -sSf --max-time 2 http://127.0.0.1:7474 > /dev/null 2>&1; then
    echo "  ✅ Neo4j is up (http://127.0.0.1:7474)"
    break
  fi
  if [ "$i" = 30 ]; then
    echo "  ❌ Neo4j failed to start in 60s. Check: docker compose logs neo4j"
    exit 1
  fi
  sleep 2
done

# ─── 6. Summary ─────────────────────────────────────────────
echo
echo "==> Setup complete!"
echo
echo "Next steps:"
echo "  1. Edit .env if you haven't (set OLLAMA_ENDPOINT, NEO4J_PASSWORD)"
echo "  2. Run: ./scripts/run_dev.sh"
echo "  3. Open: http://127.0.0.1:5001"
echo
echo "Quick checks:"
echo "  - Neo4j browser:    http://127.0.0.1:7474"
echo "  - VM Ollama:        ${OLLAMA_ENDPOINT:-not set}"
echo "  - Dashboard:        http://127.0.0.1:5001"
