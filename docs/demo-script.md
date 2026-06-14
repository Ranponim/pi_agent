# 3GPP Dashboard — Demo Walkthrough

**Generated**: 2026-06-14
**Audience**: Anyone evaluating the system (architects, telecom engineers, demo viewers)
**Time**: ~5 minutes for the full walkthrough

## Setup

The dashboard is running on `http://127.0.0.1:5001`. Open it in a browser. All routes are bound to 127.0.0.1 (no public exposure).

**Synthetic data is loaded** (19 specs, 178 sections, 95 requirements, 75 cross-refs, 15 concepts, 3 procedures). The LLM is `qwen2.5:7b` running locally (placeholder for the VM-hosted `qwen3:30b-a3b`).

---

## The 5 Demo Questions

These are the questions that show the dashboard's value. Each one demonstrates a different aspect of the system.

### Q1: Concept comparison — "What is HARQ and how does it differ between LTE and 5G NR?"

**URL**: `/compare?q=What+is+HARQ+and+how+does+it+differ+between+LTE+and+5G+NR`

**Left panel (GraphDB)**: Shows the HARQ concept found in 38.331 and 36.331, with its definition. The query is sub-100ms.

**Right panel (LLM Wiki)**: Streams a prose answer that compares HARQ in LTE (8 processes FDD, fixed timing) vs NR (16 processes, configurable timing). Includes citations like `[[38.211]]` and `[[38.213]]` inline.

**Why this question**: Shows that GraphDB finds *structured facts* fast while LLM Wiki *synthesizes* the answer with cross-spec context.

---

### Q2: Spec lookup — "What does 38.331 §5.3.5 specify?"

**URL**: `/compare?q=What+does+38.331+%C2%A75.3.5+specify`

**Left panel (GraphDB)**: Returns the section title, top requirements, and concept count. Direct from the graph.

**Right panel (LLM Wiki)**: Explains the RRC Connection Reconfiguration procedure with citations to `[[38.331#5.3.5]]`.

**Why this question**: GraphDB is precise; LLM is comprehensive. Both useful for different needs.

---

### Q3: Impact analysis — "What is the impact of REQ-38.331-5.3.5-001?"

**URL**: `/graph/impact/REQ-38.331-5.3.5-001`

**Visualization**: Force-directed graph (Cytoscape.js). Currently shows 1 node (the requirement) since synthetic data has no DEPENDS_ON relationships. With real specs, this would fan out to all dependent requirements, test cases, and procedures.

**Why this question**: Demonstrates the **structural** advantage of GraphDB — multi-hop traversal is exactly what it does best.

---

### Q4: Cross-spec comparison — "Why was SDAP added in 5G NR but not LTE?"

**URL**: `/compare?q=Why+was+SDAP+added+in+5G+NR+but+not+LTE`

**Left panel (GraphDB)**: Shows SDAP-related concepts (37.324, qos-flow, drb, sdap) defined in 37.324. The query finds the **absence** of SDAP in LTE specs (proves it's NR-only).

**Right panel (LLM Wiki)**: Streams a synthesis explaining QoS flows vs EPS bearers, the architectural rationale. Includes citation `[[37.324]]` and `[[38.300]]`.

**Why this question**: The "why" is interpretive — GraphDB gives the data, LLM provides the explanation. **The centerpiece of the dashboard.**

---

### Q5: Concept definition — "What is PDCP security?"

**URL**: `/compare?q=What+is+PDCP+security`

**Left panel (GraphDB)**: Returns the pdcp-security concept (defined in 38.323, 36.323).

**Right panel (LLM Wiki)**: Streams from `llm-wiki/concepts/pdcp-security.md` with a detailed explanation of ciphering, integrity, AES-CTR/CMAC, LTE vs NR differences.

**Why this question**: Shows that the LLM Wiki is a **persistent knowledge base** that has been pre-compiled, not re-derived.

---

## Automated demo

Run all 5 questions automatically and capture timing:

```bash
source .venv/bin/activate
python -m scripts.demo --output docs/demo-results.md
```

Output: timing table, GraphDB excerpts, LLM first chunks. Saved to `docs/demo-results.md`.

---

## Key Takeaways for the Audience

1. **Same data, two views.** Both backends ingest from the same `raw/` source. GraphDB is the structural query engine; LLM Wiki is the curated knowledge base.

2. **Complementary, not competing.** The /compare view shows both side-by-side, with the GraphDB panel being instant and the LLM panel being richer but slower (5-30s).

3. **Synthesis vs structural.** LLM excels at "why" and "compare" questions. GraphDB excels at "what depends on" and "show me the graph" questions.

4. **Persistent vs ephemeral.** GraphDB queries don't accumulate. LLM Wiki answers are also written back to the wiki (per Karpathy pattern), so the second time you ask, the answer is faster.

5. **Real 3GPP standards.** The synthetic data is small for testing. Real 3GPP specs (38.331 is ~900 pages) would have ~3000-5000 nodes per spec and produce much richer compare panels.

---

## FAQ (anticipated)

**Q: Why FastHTML/HTMX instead of React?**
A: Less complexity, less JS to ship (14KB HTMX vs 200KB+ React). Plus, the LLM emits HTML directly, so there's no JSON contract to break.

**Q: Can I run this against real 3GPP specs?**
A: Yes — drop the .docx in `raw/`, run `convert_3gpp.py` + `parse_spec.py` + `ingest_graphdb.py` + `ingest_wiki.py`. The pipeline is idempotent. See `docs/synthetic-specs.md` for the swap-in procedure.

**Q: Why is the LLM answer so slow?**
A: `qwen2.5:7b` on CPU takes 5-30s. With the VM-hosted `qwen3:30b-a3b` on GPU, expect 1-3s. The streaming via SSE means the first token appears within 1-5s.

**Q: How do I know the LLM Wiki is correct?**
A: The lint pass (`test_ingest_wiki.py`) checks frontmatter, wikilinks, and raw/ refs. The LLM is instructed via `llm-wiki/AGENTS.md` to cite specific spec sections, which is verifiable.

**Q: Can I run this without the VM?**
A: Yes, if you have local Ollama. The `.env` `OLLAMA_ENDPOINT` can point to `http://127.0.0.1:11434` (local) or any Ollama-compatible endpoint.
