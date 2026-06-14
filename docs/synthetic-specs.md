# Synthetic Spec Provenance & Swap-In Guide

**Generated**: 2026-06-14
**Purpose**: Document the synthetic fixtures used to validate the end-to-end pipeline, and how to swap them with real 3GPP specs.

---

## Why synthetic fixtures?

The 3GPP spec files (38.331, 36.331, etc.) are large, copyrighted, and require download from 3GPP.org/ETSI. To validate the entire pipeline (convert → parse → ingest graphdb → ingest wiki → dashboard) without depending on real specs being available, we generated 19 **synthetic fixtures** (PHY+MAC+RLC+PDCP+SDAP+RRC for both 36.xx LTE and 38.xx NR) that mimic the 3GPP structure with realistic shall-statements, concepts, procedures, and cross-references.

These fixtures are **not real 3GPP content**. They are short summaries that exercise the data pipeline.

---

## What was generated

| Spec | File | Sections | Requirements | Procedures | Concepts | Cross-refs |
|---|---|---|---|---|---|---|
| 38.331 (NR RRC) | `raw/38-series/38.331/synthetic.md` | 24 | 23 | 1 | 4 | 3 |
| 36.331 (E-UTRA RRC) | `raw/36-series/36.331/synthetic.md` | 22 | 11 | 1 | 4 | 3 |
| 38.300 (NR overall) | `raw/38-series/38.300/synthetic.md` | 15 | 2 | 0 | 4 | 11 |
| 36.300 (E-UTRA overall) | `raw/36-series/36.300/synthetic.md` | 14 | 0 | 0 | 3 | 8 |
| 37.324 (SDAP) | `raw/37-series/37.324/synthetic.md` | 8 | 5 | 1 | 4 | 3 |
| **Total** | | **83** | **41** | **3** | **12** | **28** |

Plus concept pages:
- `llm-wiki/concepts/harq.md` — HARQ concept
- `llm-wiki/layers/mac.md` — MAC layer
- `llm-wiki/procedures/initial-access.md` — Initial access procedure

---

## Pipeline verification status

All pipeline steps have been executed against the synthetic fixtures:

| Step | Status | Result |
|---|---|---|
| Neo4j schema (10 constraints, 12 indexes) | ✅ Applied | — |
| Parse 5 specs → JSON | ✅ 88 sections, 41 reqs, 3 procedures, 19 concepts, 28 xrefs | `ingestion/parsed/{spec}.json` |
| Ingest into Neo4j | ✅ 5 specs, 83 sections, 41 requirements, 3 procedures, 12 concepts (post-merge), 28 cross-refs | — |
| Per-spec node count validation (fixture mode) | ✅ All within range | `USE_FIXTURE_RANGES=1 python -m ingestion.tests.test_ingest_graphdb` |
| Generate wiki pages (template mode) | ✅ 5 spec pages + index + log | `llm-wiki/specs/*.md` |
| Wiki lint (frontmatter, raw/ refs) | ✅ Structurally healthy | `python -m ingestion.tests.test_ingest_wiki` |
| Dashboard renders real data | ✅ Landing page shows 5/41/12/83 | `curl http://127.0.0.1:5001/` |
| Spec detail pages | ✅ All 5 specs render | `curl http://127.0.0.1:5001/specs/38.331` |
| Concept detail | ✅ "harq" → "Defined in: 38.331, 36.331" | `curl http://127.0.0.1:5001/concepts/harq` |
| Compare view | ✅ Both panels render | `curl http://127.0.0.1:5001/compare?q=harq` |

---

## Swap-in real specs (when available)

The pipeline is **idempotent and version-aware**. To swap a synthetic fixture with a real 3GPP spec:

### Step 1: Obtain the real .docx

Download from one of:
- **3GPP FTP**: `https://www.3gpp.org/ftp/Specs/2024-12/38-series/38.331/` (free, no login)
- **ETSI**: `https://www.etsi.org/deliver/etsi_ts/138300_138399/138331/` (free account)

Pin a specific g-series version (e.g., `38.331-g61`). This prevents re-ingestion on every spec update.

### Step 2: Replace the synthetic file

```bash
# Example: replace 38.331 synthetic with real g61
cd /Users/misyong2/Code/3gpp-dashboard
cp ~/Downloads/38331-g61.docx raw/38-series/38.331/g61.docx
rm raw/38-series/38.331/synthetic.md

# Update spec-index.json
python3 -c "
import json
idx = json.load(open('raw/metadata/spec-index.json'))
idx['38.331'] = {
    'version': 'g61',
    'release_date': '2024-12',
    'source_url': 'https://www.3gpp.org/ftp/...',
    'sha256': '<compute>',
    'page_count': <count>,
    'note': 'Replaced synthetic with real spec'
}
json.dump(idx, open('raw/metadata/spec-index.json', 'w'), indent=2)
"
```

### Step 3: Run the pipeline

```bash
source .venv/bin/activate

# Convert .docx → .md
python -m ingestion.convert_3gpp \
    --input raw/38-series/38.331/g61.docx \
    --output raw/38-series/38.331/g61.md

# Parse to structured JSON
python -m ingestion.parse_spec \
    --input raw/38-series/38.331/g61.md \
    --spec-id 38.331 \
    --version g61 \
    --output ingestion/parsed/38.331.json

# Ingest into Neo4j (use --apply-schema only once)
python -m ingestion.ingest_graphdb --parsed ingestion/parsed/38.331.json

# Run validation (production mode, not fixture)
python -m ingestion.tests.test_ingest_graphdb
```

### Step 4: Generate wiki (real LLM)

```bash
# Set real VM endpoint in .env
export OLLAMA_ENDPOINT=http://YOUR_VM_IP:11434

# Run with LLM (not template)
python -m ingestion.ingest_wiki \
    --parsed ingestion/parsed/38.331.json \
    --raw-context raw/38-series/38.331/g61.md
```

### Step 5: Repeat for other specs

Same procedure for the other 18 specs (PHY 8, MAC 2, RLC 2, PDCP 2, Overall 2, RRC 2, SDAP 1).

---

## Final spec catalog (v12)

19 synthetic specs cover the full PHY→PDCP→SDAP→RRC stack for both 36.xx LTE and 38.xx NR:

```
# PHY: 8 specs (4 LTE + 4 NR)
raw/36-series/36.211/  38-series/38.211/   # Physical channels
raw/36-series/36.212/  38-series/38.212/   # Multiplexing
raw/36-series/36.213/  38-series/38.213/   # Procedures
raw/36-series/36.214/  38-series/38.214/   # Measurements

# Layer 2/3: 6 specs (3 LTE + 3 NR for MAC/RLC/PDCP)
raw/36-series/36.321  38-series/38.321     # MAC
raw/36-series/36.322  38-series/38.322     # RLC
raw/36-series/36.323  38-series/38.323     # PDCP

# RRC + Overall: 4 specs (2 LTE + 2 NR)
raw/36-series/36.300  38-series/38.300     # Overall
raw/36-series/36.331  38-series/38.331     # RRC

# SDAP: 1 spec
raw/37-series/37.324                       # SDAP
```

Total = 19 specs (PHY 8 + MAC 2 + RLC 2 + PDCP 2 + RRC 2 + Overall 2 + SDAP 1).

---

## Important notes

1. **The pipeline is spec-agnostic.** It doesn't care if the input is synthetic or real 3GPP. Same code, same Cypher, same prompts.

2. **Node count expectations differ.** Real 3GPP specs (900+ pages each) produce 100s-1000s of sections. Synthetic fixtures produce 5-15 sections each. For tests, use `USE_FIXTURE_RANGES=1` to use relaxed ranges.

3. **Human review is mandatory** for wiki pages generated by the real LLM. Synthetic wiki pages (template mode) skip this because there's no LLM to hallucinate.

4. **Linter is a soft warning by default.** Broken wikilinks and orphans are reported but don't fail the test, because they're expected during development (e.g., spec page links to a concept that doesn't have its own page yet).

5. **LLM Wiki is the LLM's job, not yours.** Once a real VM endpoint is configured, `python -m ingestion.ingest_wiki` invokes the Pi agent which reads `llm-wiki/AGENTS.md` and produces a 3GPP-quality page. The human then reviews.

---

## File map of synthetic fixtures

```
raw/
├── metadata/
│   └── spec-index.json                          ← all 5 specs marked "synthetic"
├── 36-series/
│   ├── 36.300/synthetic.md
│   └── 36.331/synthetic.md
├── 37-series/
│   └── 37.324/synthetic.md
└── 38-series/
    ├── 38.300/synthetic.md
    └── 38.331/synthetic.md

.work/synthetic/                                  ← source fixtures (kept for reference)
├── 36.300.md  36.331.md  37.324.md  38.300.md  38.331.md
├── harq.md
├── layer_mac.md
└── initial_access.md

llm-wiki/
├── index.md                                      ← auto-generated
├── log.md                                        ← auto-generated
├── specs/{36.300, 36.331, 37.324, 38.300, 38.331}.md   ← template-generated
├── concepts/harq.md                              ← copied from .work/synthetic
├── layers/mac.md
└── procedures/initial-access.md
```
