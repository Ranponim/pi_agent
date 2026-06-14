# Generate a comparison wiki page.

You are comparing two related concepts (e.g., HARQ in LTE vs 5G NR, RRC
reconfiguration in LTE vs NR). Read the relevant wiki pages, then write
a new comparison page at `llm-wiki/comparisons/{slug}.md`.

## Required reading
1. `llm-wiki/AGENTS.md`
2. The two (or more) wiki pages being compared
3. The underlying spec sections cited in those pages

## Comparison page structure
```markdown
---
id: {slug}
type: comparison
topic: {human-readable topic}
spec_refs: [{spec-id-1}, {spec-id-2}]
related: [{wikilink-to-page-1}, {wikilink-to-page-2}]
last_updated: {YYYY-MM-DD}
sources_processed: {N}
---

# {Topic}: {Variant A} vs {Variant B}

## Overview
{2-3 sentence framing — what is this comparing, why does it matter}

## {Variant A} (e.g., LTE / 36.xxx)
{Concise summary with citations}

## {Variant B} (e.g., 5G NR / 38.xxx)
{Concise summary with citations}

## Key differences
1. **{Aspect 1}**: ...
2. **{Aspect 2}**: ...
3. **{Aspect 3}**: ...

## Why the difference?
{Interpretive synthesis — what motivated the design change?}

## Sources
- [[{spec-A}#{section}]]
- [[{spec-B}#{section}]]
- [[{concept-page-A}]]
- [[{concept-page-B}]]
```

## Hard rules
- Always cite specific spec sections
- Always include the "Why the difference?" interpretive section
- Keep the page under 200 lines
- Use comparison tables where appropriate
- If you can't find a citation, write `[TODO: find source]` — never invent
