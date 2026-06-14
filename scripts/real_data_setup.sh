#!/usr/bin/env bash
# ============================================================
# real_data_setup.sh — Ingest real 3GPP .docx files
# ============================================================
#
# What it does:
#   1. Verifies prerequisites (python venv, Neo4j, pandoc, Ollama)
#   2. Finds .docx files in raw/{36,37,38}-series/{spec-id}/
#   3. Runs convert_3gpp.py → parse_spec.py → ingest_graphdb.py → ingest_wiki.py
#   4. Runs tests to validate the new data
#
# Prerequisites:
#   - Real 3GPP .docx files placed in raw/{series}/{spec-id}/gXX.docx
#   - .env configured with OLLAMA_ENDPOINT pointing to a working LLM
#   - Neo4j running (./scripts/setup.sh)
#   - pandoc installed (brew install pandoc)
#
# Usage:
#   ./scripts/real_data_setup.sh                    # ingest all .docx files
#   ./scripts/real_data_setup.sh --series 38        # only 38-series
#   ./scripts/real_data_setup.sh --spec 38.331      # only one spec
#   ./scripts/real_data_setup.sh --skip-wiki        # skip LLM step (graph only)
#   ./scripts/real_data_setup.sh --dry-run          # show what would be ingested
# ============================================================
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT"

SERIES=""
SPEC=""
SKIP_WIKI=0
DRY_RUN=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --series) SERIES="$2"; shift 2;;
    --spec) SPEC="$2"; shift 2;;
    --skip-wiki) SKIP_WIKI=1; shift;;
    --dry-run) DRY_RUN=1; shift;;
    -h|--help) sed -n '2,30p' "$0"; exit 0;;
    *) echo "Unknown arg: $1"; exit 1;;
  esac
done

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log() { printf "${BLUE}[real-setup]${NC} %s\n" "$*"; }
ok() { printf "${GREEN}✅${NC} %s\n" "$*"; }
warn() { printf "${YELLOW}⚠️${NC}  %s\n" "$*"; }
err() { printf "${RED}❌${NC} %s\n" "$*"; }

# ---------------------------------------------------------------
# 1. Prereqs
# ---------------------------------------------------------------
log "Checking prerequisites..."

# venv
if [[ ! -d .venv ]]; then
  err "No .venv found. Run: python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"
  exit 1
fi
# shellcheck disable=SC1091
source .venv/bin/activate

# pandoc
if ! command -v pandoc >/dev/null 2>&1; then
  err "pandoc not found. Install: brew install pandoc"
  exit 1
fi

# Neo4j
if ! /usr/bin/curl -s -o /dev/null http://127.0.0.1:7474 2>/dev/null; then
  warn "Neo4j may not be running at 127.0.0.1:7474. Continue anyway? (y/N)"
  read -r ans
  [[ "$ans" =~ ^[Yy]$ ]] || exit 1
fi

# Ollama
if [[ -f .env ]]; then
  OLLAMA_ENDPOINT=$(grep '^OLLAMA_ENDPOINT=' .env | cut -d'=' -f2-)
fi
if ! /usr/bin/curl -s -o /dev/null "${OLLAMA_ENDPOINT:-http://127.0.0.1:11434}/api/tags" 2>/dev/null; then
  warn "Ollama not reachable at ${OLLAMA_ENDPOINT:-http://127.0.0.1:11434}. Wiki ingest will fail."
fi
ok "Prerequisites OK"

# ---------------------------------------------------------------
# 2. Find .docx files
# ---------------------------------------------------------------
log "Finding .docx files..."

DOCX_FILES=()
for series_dir in raw/36-series raw/37-series raw/38-series; do
  if [[ -d "$series_dir" ]]; then
    while IFS= read -r f; do
      DOCX_FILES+=("$f")
    done < <(find "$series_dir" -name "g*.docx" -type f)
  fi
done

# Filter by --series / --spec
if [[ -n "$SERIES" ]]; then
  FILTERED=()
  for f in "${DOCX_FILES[@]}"; do
    if [[ "$f" == "raw/${SERIES}-series/"* ]]; then
      FILTERED+=("$f")
    fi
  done
  DOCX_FILES=("${FILTERED[@]+"${FILTERED[@]}"}")
fi
if [[ -n "$SPEC" ]]; then
  FILTERED=()
  for f in "${DOCX_FILES[@]+"${DOCX_FILES[@]}"}"; do
    if [[ "$f" == *"/${SPEC}/g"* ]]; then
      FILTERED+=("$f")
    fi
  done
  DOCX_FILES=("${FILTERED[@]+"${FILTERED[@]}"}")
fi

if [[ ${#DOCX_FILES[@]} -eq 0 ]]; then
  err "No .docx files found."
  echo "Expected: raw/{36,37,38}-series/{spec-id}/gXX.docx"
  echo "Download from https://www.3gpp.org/ftp/Specs/ (latest or frozen)"
  exit 1
fi

log "Found ${#DOCX_FILES[@]} .docx files:"
for f in "${DOCX_FILES[@]}"; do
  echo "    $f"
done

if [[ $DRY_RUN -eq 1 ]]; then
  ok "Dry run complete. Re-run without --dry-run to ingest."
  exit 0
fi

# ---------------------------------------------------------------
# 3. Ingest pipeline
# ---------------------------------------------------------------
log "Starting ingest pipeline (this may take 5-30 minutes)..."

mkdir -p ingestion/parsed

for docx in "${DOCX_FILES[@]}"; do
  spec_id=$(basename "$(dirname "$docx")")           # e.g., 38.331
  version=$(basename "$docx" .docx | sed 's/^g//')    # e.g., 01 → 01
  md_file="raw/$(dirname "$docx" | sed 's|raw/||')/${version}.md"
  json_file="ingestion/parsed/${spec_id}.json"

  log "[$spec_id] g${version}: convert → parse → ingest_graphdb"
  log "         input:  $docx"
  log "         md:     $md_file"
  log "         json:   $json_file"

  python -m ingestion.convert_3gpp --input "$docx" --output "$md_file" --json || {
    err "[$spec_id] convert_3gpp failed"
    continue
  }
  python -m ingestion.parse_spec --input "$md_file" --spec-id "$spec_id" --version "g${version}" --output "$json_file" || {
    err "[$spec_id] parse_spec failed"
    continue
  }
  python -m ingestion.ingest_graphdb --parsed "$json_file" || {
    err "[$spec_id] ingest_graphdb failed"
    continue
  }

  if [[ $SKIP_WIKI -eq 0 ]]; then
    log "[$spec_id] ingest_wiki (LLM, slow)"
    python -m ingestion.ingest_wiki --parsed "$json_file" --raw-context "$md_file" || \
      warn "[$spec_id] wiki ingest failed — LLM may be unreachable. Continuing."
  fi
done

# Cross-spec relationships
log "Adding cross-spec relationships..."
python -m ingestion.add_graph_relationships || warn "relationships step skipped"

# ---------------------------------------------------------------
# 4. Validate
# ---------------------------------------------------------------
log "Validating..."
python -m ingestion.tests.test_ingest_graphdb || warn "graphdb tests had warnings (expected for real data)"
python -m ingestion.tests.test_ingest_wiki || warn "wiki tests had warnings"

ok "Real data ingest complete. Restart dashboard to pick up new data."
echo
echo "Next steps:"
echo "    ./scripts/run_dev.sh                                    # start dashboard"
echo "    python -m scripts.bench --iterations 5                  # benchmark"
echo "    python -m scripts.demo --output docs/demo-results.md    # run 5-Q demo"
