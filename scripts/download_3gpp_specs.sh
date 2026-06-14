#!/usr/bin/env bash
# ============================================================
# download_3gpp_specs.sh — Download real 3GPP specs from 3GPP FTP
# ============================================================
#
# Downloads specs in .zip format from https://www.3gpp.org/ftp/Specs/archive/
# Each .zip contains a .docx file which is extracted to the right raw/ location.
#
# Versions chosen: latest stable as of 2026-06 (Rel-18 era, 18.x.0+).
# - 38-series: Rel-18 (j-series) for NR specs
# - 36-series: Rel-18 (j-series) for LTE specs
# - 37-series: 37.324 (SDAP, single spec)
#
# Prerequisites:
#   - curl (or wget)
#   - unzip
#   - ~500MB free disk space
#
# Usage:
#   ./scripts/download_3gpp_specs.sh                  # all 19 specs
#   ./scripts/download_3gpp_specs.sh --series 38      # only NR
#   ./scripts/download_3gpp_specs.sh --spec 38.331    # one spec
#   ./scripts/download_3gpp_specs.sh --list           # show planned downloads
# ============================================================
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$REPO_ROOT"

SERIES=""
SPEC=""
LIST_ONLY=0

# ---------------------------------------------------------------
# Spec catalog (latest Rel-18 stable, 2026-06)
# Format: spec_id:series:g_version:filename
# g_version is the .docx version tag (e.g., '20' for g20.docx).
# filename's 3GPP suffix matches the spec release; j20 = Rel-18 m20, g20 = g-format m20.
# ---------------------------------------------------------------
SPECS=(
  "36.300:36:10:36300-j10.zip"           # LTE Overall
  "36.211:36:30:36211-j30.zip"           # LTE PHY Ch 1
  "36.212:36:30:36212-j30.zip"           # LTE PHY Ch 2
  "36.213:36:30:36213-j30.zip"           # LTE PHY Ch 3
  "36.214:36:00:36214-j00.zip"           # LTE PHY Ch 4
  "36.321:36:20:36321-j20.zip"           # LTE MAC
  "36.322:36:00:36322-j00.zip"           # LTE RLC
  "36.323:36:00:36323-j00.zip"           # LTE PDCP
  "36.331:36:21:36331-j21.zip"           # LTE RRC
  "37.324:37:00:37324-j00.zip"           # SDAP
  "38.300:38:20:38300-j20.zip"           # NR Overall
  "38.211:38:30:38211-j30.zip"           # NR PHY Ch 1
  "38.212:38:30:38212-j30.zip"           # NR PHY Ch 2
  "38.213:38:30:38213-j30.zip"           # NR PHY Ch 3
  "38.214:38:30:38214-j30.zip"           # NR PHY Ch 4
  "38.321:38:20:38321-j20.zip"           # NR MAC
  "38.322:38:20:38322-j20.zip"           # NR RLC
  "38.323:38:10:38323-j10.zip"           # NR PDCP
  "38.331:38:20:38331-j20.zip"           # NR RRC
)

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log() { printf "${BLUE}[download]${NC} %s\n" "$*"; }
ok() { printf "${GREEN}✅${NC} %s\n" "$*"; }
warn() { printf "${YELLOW}⚠️${NC}  %s\n" "$*"; }
err() { printf "${RED}❌${NC} %s\n" "$*"; }

# Parse args
while [[ $# -gt 0 ]]; do
  case "$1" in
    --series) SERIES="$2"; shift 2;;
    --spec) SPEC="$2"; shift 2;;
    --list) LIST_ONLY=1; shift;;
    -h|--help) sed -n '2,30p' "$0"; exit 0;;
    *) err "Unknown arg: $1"; exit 1;;
  esac
done

# Show planned downloads
if [[ $LIST_ONLY -eq 1 ]]; then
  echo "Planned downloads (Rel-18, 2026-06):"
  for entry in "${SPECS[@]}"; do
    IFS=':' read -r spec_id series ver filename <<< "$entry"
    if [[ -n "$SERIES" && "$series" != "$SERIES" ]]; then continue; fi
    if [[ -n "$SPEC" && "$spec_id" != "$SPEC" ]]; then continue; fi
    size_note=""
    if [[ "$spec_id" == "36.331" || "$spec_id" == "38.331" ]]; then
      size_note=" (~4-5MB)"
    else
      size_note=" (~1-3MB)"
    fi
    printf "  %-8s → raw/%s-series/%s/g%s.docx%s\n" "$spec_id" "$series" "$spec_id" "$ver" "$size_note"
  done
  exit 0
fi

# Prereqs
log "Checking prerequisites..."
for cmd in curl unzip; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    err "$cmd not found. Install: brew install $cmd"
    exit 1
  fi
done
ok "Prerequisites OK"

# Download and extract
log "Downloading 3GPP specs (Rel-18, 2026-06)..."
echo
TOTAL=0
SUCCESS=0
for entry in "${SPECS[@]}"; do
  IFS=':' read -r spec_id series ver filename <<< "$entry"

  if [[ -n "$SERIES" && "$series" != "$SERIES" ]]; then continue; fi
  if [[ -n "$SPEC" && "$spec_id" != "$SPEC" ]]; then continue; fi

  TOTAL=$((TOTAL+1))

  url="https://www.3gpp.org/ftp/Specs/archive/${series}_series/${spec_id}/${filename}"
  out_dir="raw/${series}-series/${spec_id}"
  zip_path="/tmp/3gpp-${spec_id}.zip"
  docx_target="${out_dir}/g${ver}.docx"

  mkdir -p "$out_dir"

  if [[ -f "$docx_target" ]]; then
    ok "[$spec_id] already exists, skipping: $docx_target"
    SUCCESS=$((SUCCESS+1))
    continue
  fi

  log "[$spec_id] downloading $filename..."
  if ! curl -fsSL --connect-timeout 30 --max-time 600 -o "$zip_path" "$url" 2>/dev/null; then
    err "[$spec_id] download failed: $url"
    err "        Try manually: https://www.3gpp.org/ftp/Specs/archive/${series}_series/${spec_id}/"
    rm -f "$zip_path"
    continue
  fi

  if ! unzip -o -j "$zip_path" "*.docx" -d "$out_dir" >/dev/null 2>&1; then
    err "[$spec_id] unzip failed"
    rm -f "$zip_path"
    continue
  fi

  extracted_docx=$(find "$out_dir" -maxdepth 1 -name "*.docx" 2>/dev/null | head -1)
  if [[ -n "$extracted_docx" && "$extracted_docx" != "$docx_target" ]]; then
    mv "$extracted_docx" "$docx_target"
  fi

  rm -f "$zip_path"
  ok "[$spec_id] → $docx_target ($(du -h "$docx_target" | cut -f1))"
  SUCCESS=$((SUCCESS+1))
done

echo
ok "Done: $SUCCESS/$TOTAL specs downloaded to raw/"
echo
echo "Next step:"
echo "    ./scripts/real_data_setup.sh                    # ingest all"
echo "    ./scripts/real_data_setup.sh --series 38        # only NR"
echo "    ./scripts/real_data_setup.sh --spec 38.331      # one spec"
echo
echo "Note: First ingest with real data will take 5-30 minutes (LLM wiki)."

if [[ $SUCCESS -gt 0 ]]; then
  log "Updating raw/metadata/spec-index.json with real versions..."
  python3 -c "
import json
from pathlib import Path
from datetime import datetime
specs = {}
for entry in '${SPECS[*]}'.split(' '):
    parts = entry.split(':')
    if len(parts) < 4: continue
    spec_id, series, version, filename = parts[0], parts[1], parts[2], parts[3]
    docx_path = Path('raw') / f'{series}-series' / spec_id / f'g{version}.docx'
    if docx_path.exists():
        import hashlib
        sha = hashlib.sha256(docx_path.read_bytes()).hexdigest()
        specs[spec_id] = {
            'version': version,
            'release_date': datetime.now().strftime('%Y-%m-%d'),
            'source_url': f'https://www.3gpp.org/ftp/Specs/archive/{series}_series/{spec_id}/{filename}',
            'download_date': datetime.now().strftime('%Y-%m-%d'),
            'page_count': 0,
            'sha256': sha,
            'note': 'Real 3GPP spec from 3GPP FTP'
        }
out_path = Path('raw/metadata/spec-index.json')
out_path.write_text(json.dumps(specs, indent=2))
print(f'  updated: {out_path} ({len(specs)} specs)')
" || warn "spec-index.json update failed (non-blocking)"
fi
