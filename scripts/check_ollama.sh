#!/usr/bin/env bash
# ============================================================
# check_ollama.sh — Verify VM Ollama is reachable + has model
# ============================================================
#
# Run this BEFORE editing .env with a new OLLAMA_ENDPOINT.
# It checks:
#   1. Endpoint is reachable (TCP + HTTP /api/tags)
#   2. Required model is pulled (or suggests `ollama pull`)
#   3. Latency is reasonable
#
# Usage:
#   ./scripts/check_ollama.sh                                 # uses .env OLLAMA_ENDPOINT
#   ./scripts/check_ollama.sh --endpoint http://10.0.0.5:11434  # explicit
#   ./scripts/check_ollama.sh --model qwen3:30b-a3b           # check specific model
#   ./scripts/check_ollama.sh --benchmark                      # also run a 5-token generation test
# ============================================================
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT"

ENDPOINT=""
MODEL=""
BENCHMARK=0

# Parse args
while [[ $# -gt 0 ]]; do
  case "$1" in
    --endpoint) ENDPOINT="$2"; shift 2;;
    --model) MODEL="$2"; shift 2;;
    --benchmark) BENCHMARK=1; shift;;
    -h|--help) sed -n '2,28p' "$0"; exit 0;;
    *) printf "Unknown arg: %s\n" "$1"; exit 1;;
  esac
done

# Load from .env if not specified
if [[ -z "$ENDPOINT" && -f .env ]]; then
  ENDPOINT=$(awk -F= '/^OLLAMA_ENDPOINT=/{sub(/^OLLAMA_ENDPOINT=/,""); print}' .env | head -1)
fi
if [[ -z "$MODEL" && -f .env ]]; then
  MODEL=$(awk -F= '/^OLLAMA_MODEL=/{sub(/^OLLAMA_MODEL=/,""); print}' .env | head -1)
fi

# Defaults
ENDPOINT="${ENDPOINT:-http://127.0.0.1:11434}"
MODEL="${MODEL:-qwen2.5:7b}"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log() { printf "${BLUE}[check]${NC} %s\n" "$*"; }
ok() { printf "${GREEN}✅${NC} %s\n" "$*"; }
warn() { printf "${YELLOW}⚠️${NC}  %s\n" "$*"; }
err() { printf "${RED}❌${NC} %s\n" "$*"; }

FAILED=0

# ---------------------------------------------------------------
# 1. TCP reachability
# ---------------------------------------------------------------
log "Endpoint: $ENDPOINT"
log "Model:    $MODEL"
echo

HOST=$(printf '%s' "$ENDPOINT" | sed -E 's|^https?://||' | cut -d: -f1)
PORT=$(printf '%s' "$ENDPOINT" | sed -E 's|^https?://||' | cut -d: -f2-)
PORT="${PORT:-11434}"

log "1. TCP reachability ($HOST:$PORT)..."
if /usr/bin/curl -s --connect-timeout 5 -o /dev/null "http://${HOST}:${PORT}/" 2>/dev/null; then
  ok "TCP reachable"
else
  err "Cannot connect to ${HOST}:${PORT}"
  err "  - If VM, check SSH: ssh user@${HOST} 'curl -s http://localhost:11434/api/tags'"
  err "  - If local, run: ollama serve &"
  err "  - If firewall, open port 11434"
  FAILED=1
fi

# ---------------------------------------------------------------
# 2. HTTP /api/tags (lists available models)
# ---------------------------------------------------------------
if [[ $FAILED -eq 0 ]]; then
  log "2. /api/tags (Ollama API)..."
  TAGS=$(/usr/bin/curl -s --max-time 10 "${ENDPOINT}/api/tags" 2>/dev/null)
  if [[ -z "$TAGS" ]]; then
    err "/api/tags returned empty. Is Ollama actually running on ${HOST}:${PORT}?"
    FAILED=1
  elif ! printf '%s' "$TAGS" | python3 -c "import json,sys; json.loads(sys.stdin.read())" 2>/dev/null; then
    err "/api/tags returned non-JSON. Ollama may be unresponsive."
    FAILED=1
  else
    ok "Ollama API responding"
  fi
fi

# ---------------------------------------------------------------
# 3. Model availability
# ---------------------------------------------------------------
if [[ $FAILED -eq 0 ]]; then
  log "3. Model '${MODEL}' availability..."
  AVAILABLE=$(printf '%s' "$TAGS" | python3 -c "
import json, sys
tags = json.loads(sys.stdin.read())
for m in tags.get('models', []):
    print(m.get('name', ''))
" 2>/dev/null)
  if printf '%s\n' "$AVAILABLE" | /usr/bin/grep -qx "$MODEL"; then
    SIZE=$(printf '%s' "$TAGS" | python3 -c "
import json, sys
tags = json.loads(sys.stdin.read())
for m in tags.get('models', []):
    if m.get('name') == '$MODEL':
        sz = m.get('size', 0)
        if sz > 1e9: print(f'{sz/1e9:.1f}GB')
        elif sz > 1e6: print(f'{sz/1e6:.0f}MB')
        else: print(f'{sz}B')
        break
" 2>/dev/null)
    ok "Model '${MODEL}' is available (${SIZE:-unknown size})"
  else
    err "Model '${MODEL}' NOT in Ollama's model list"
    err "  Available models:"
    printf '%s\n' "$AVAILABLE" | head -10 | sed 's/^/      /'
    err "  To pull: ollama pull ${MODEL}"
    err "  Or update .env: OLLAMA_MODEL=<one-of-the-above>"
    FAILED=1
  fi
fi

# ---------------------------------------------------------------
# 4. Latency
# ---------------------------------------------------------------
if [[ $FAILED -eq 0 ]]; then
  log "4. Latency check..."
  LATENCY=$(/usr/bin/curl -s -o /dev/null -w "%{time_total}" "${ENDPOINT}/api/tags" 2>/dev/null)
  if [[ -n "$LATENCY" ]]; then
    LATENCY_MS=$(python3 -c "print(int(float('$LATENCY') * 1000))")
    if [[ $LATENCY_MS -lt 100 ]]; then
      ok "Latency: ${LATENCY_MS}ms (excellent — local or same DC)"
    elif [[ $LATENCY_MS -lt 500 ]]; then
      ok "Latency: ${LATENCY_MS}ms (good — same region)"
    elif [[ $LATENCY_MS -lt 2000 ]]; then
      warn "Latency: ${LATENCY_MS}ms (acceptable — cross-region)"
    else
      err "Latency: ${LATENCY_MS}ms (high — check network path)"
      FAILED=1
    fi
  fi
fi

# ---------------------------------------------------------------
# 5. Optional: 5-token generation benchmark
# ---------------------------------------------------------------
if [[ $FAILED -eq 0 && $BENCHMARK -eq 1 ]]; then
  log "5. 5-token generation test (this warms up the model, takes 5-30s)..."
  RESPONSE=$(/usr/bin/curl -s --max-time 60 "${ENDPOINT}/api/generate" \
    -H "Content-Type: application/json" \
    -d "{\"model\":\"${MODEL}\",\"prompt\":\"Say hi in 5 words.\",\"stream\":false}" 2>/dev/null)
  if printf '%s' "$RESPONSE" | python3 -c "import json,sys; d=json.loads(sys.stdin.read()); assert 'response' in d" 2>/dev/null; then
    TEXT=$(printf '%s' "$RESPONSE" | python3 -c "import json,sys; print(json.loads(sys.stdin.read())['response'])" 2>/dev/null)
    ok "Generation test passed: \"$TEXT\""
  else
    err "Generation test failed. Model may be corrupted or still loading."
    FAILED=1
  fi
fi

# ---------------------------------------------------------------
# Summary
# ---------------------------------------------------------------
echo
if [[ $FAILED -eq 0 ]]; then
  ok "All checks passed. VM Ollama is ready."
  echo
  echo "Next step: edit .env if not already done:"
  echo "    OLLAMA_ENDPOINT=$ENDPOINT"
  echo "    OLLAMA_MODEL=$MODEL"
  exit 0
else
  err "Some checks failed. See messages above."
  echo
  echo "Common fixes:"
  echo "  - Local Ollama:    ollama serve &"
  echo "  - Pull a model:    ollama pull ${MODEL}"
  echo "  - SSH tunnel:      ssh -L 11434:localhost:11434 user@vm"
  echo "  - Update .env:     OLLAMA_ENDPOINT=http://correct-host:11434"
  exit 1
fi
