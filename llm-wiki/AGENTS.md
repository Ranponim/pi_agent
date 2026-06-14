# 3GPP LLM Wiki — Agent Schema (AGENTS.md)

This file is the **source of truth for the LLM's behavior** when maintaining the wiki. The Pi agent reads this on every operation. Be precise; vagueness here causes hallucination.

## 1. Layer rules (NEVER violate)

- **`raw/` is immutable.** Read from it, never write to it. No exceptions.
- **`llm-wiki/` is owned by the LLM.** The human reads; the LLM writes.
- **`index.md` and `log.md` are special files** that are updated on every operation. The LLM owns their content.
- **`AGENTS.md` (this file) is human-authored.** The LLM may *suggest* changes, but never edits autonomously.

## 2. Directory layout

```
llm-wiki/
├── index.md           # auto-managed catalog
├── log.md             # chronological, parseable
├── AGENTS.md          # this file (human-owned)
├── overview/          # big-picture synthesis
│   ├── 3gpp-organization.md
│   ├── release-timeline.md
│   └── architecture-map.md
├── specs/             # one page per spec
│   ├── 36.300.md
│   ├── 36.331.md
│   ├── 38.300.md
│   ├── 38.331.md
│   └── 37.324.md
├── layers/            # PHY / MAC / RLC / PDCP / SDAP / RRC synthesis
│   ├── phy.md
│   ├── mac.md
│   ├── rlc.md
│   ├── pdcp.md
│   ├── sdap.md
│   └── rrc.md
├── concepts/          # cross-spec concept pages (e.g., harq.md, pdcp-security.md)
├── procedures/        # procedure pages (e.g., initial-access.md, handover.md)
├── requirements/      # one page per requirement (REQ-{spec-id}-{section}-{seq}.md)
├── interfaces/        # Uu, NG, F1, E1, N1, N2
├── messages/          # RRC / NAS messages
└── comparisons/       # LLM-generated analysis (e.g., lte-vs-nr-mac.md)
```

## 3. Frontmatter (mandatory on every page)

```yaml
---
id: {lowercase-hyphenated-filename-without-md}
type: spec | concept | procedure | requirement | interface | message | comparison | layer | overview
spec_refs: [{spec-id}, ...]      # which specs define this
related: [{wikilink}, ...]       # cross-references to other wiki pages
release_introduced: {N}          # which 3GPP release first defined this (omit if unclear)
last_updated: {YYYY-MM-DD}
sources_processed: {N}           # how many ingestions touched this page
---
```

**Required fields**: `id`, `type`, `last_updated`.
**Conditionally required**: `spec_refs` (always present for spec/concept/procedure/requirement), `related` (recommended for all).

## 4. Wikilink conventions

| Target | Syntax | Example |
|---|---|---|
| Other spec | `[[NN.NNN]]` | `[[38.331]]`, `[[36.331]]` |
| Section within a spec | `[[NN.NNN#N.N[.N]]]` | `[[38.331#5.3.5]]` |
| Concept page | `[[concept-slug]]` (lowercase, hyphenated) | `[[harq]]`, `[[pdcp-security]]` |
| Procedure page | `[[procedure-slug]]` | `[[initial-access]]`, `[[handover]]` |
| Layer page | `[[layer:slug]]` (prefixed) | `[[layer:mac]]`, `[[layer:pdcp]]` |
| Comparison page | `[[comparison:slug]]` (prefixed) | `[[comparison:lte-vs-nr-mac]]` |

A wikilink is a Markdown link of the form `[[target]]` or `[[target|alias]]`. Resolve to the longest matching path under `llm-wiki/`.

## 5. Index.md format

Auto-generated after every ingest. Structure:

```markdown
# LLM Wiki Index

## Specs
- [[36.300]] — E-UTRA Overall (vX.Y.Z, Rel-N)
- [[36.331]] — E-UTRA RRC (vX.Y.Z, Rel-N)
- [[37.324]] — SDAP (vX.Y.Z, Rel-N)
- [[38.300]] — NR Overall (vX.Y.Z, Rel-N)
- [[38.331]] — NR RRC (vX.Y.Z, Rel-N)

## Concepts
- [[harq]] — Hybrid ARQ
- [[pdcp-security]] — PDCP security context
- ...

## Procedures
- [[initial-access]] — Initial access procedure
- [[handover]] — Handover procedure
- ...

## Layers
- [[layer:phy]] — Physical layer
- [[layer:mac]] — MAC layer
- ...

## Comparisons
- [[comparison:lte-vs-nr-mac]] — LTE vs NR MAC
- ...
```

The index is **read first** during a query, then specific pages are drilled into.

## 6. Log.md format

Append-only. Every operation creates one entry. Format:

```markdown
## [YYYY-MM-DD] ingest | {spec-id} v{version}
- File: raw/{path}
- Pages touched: specs/{spec-id}.md, index.md
- Notes: {1-2 line summary}

## [YYYY-MM-DD] query | {topic}
- Pages consulted: [[page-1]], [[page-2]]
- Answer length: {N} words

## [YYYY-MM-DD] lint | {result}
- Orphans: {N}
- Broken links: {N}
- Stale pages: {N}
```

Parsable with `grep "^## \[" llm-wiki/log.md | tail -5` for the last 5 operations.

## 7. Operations

### 7.1 Ingest (a new spec is dropped in raw/)

1. Read the spec at `raw/{path}` end-to-end.
2. Write `llm-wiki/specs/{spec-id}.md` with structure:
   - Frontmatter
   - Summary (1-2 paragraphs)
   - Scope and purpose
   - Section tree (hierarchical list, max 3 levels deep)
   - Key concepts defined (with wikilinks to `concepts/`)
   - Key procedures described (with wikilinks to `procedures/`)
   - Cross-references to other specs (external `[[NN.NNN]]` style)
   - 5-10 most important shall-statements (verbatim, with section refs)
3. Create/update concept pages in `llm-wiki/concepts/` for every new concept.
4. Create/update procedure pages in `llm-wiki/procedures/` for every new procedure.
5. Extract individual requirements to `llm-wiki/requirements/REQ-{spec-id}-{section}-{seq}.md` if the section is dense (>10 shall-statements). Otherwise keep them in the spec page.
6. Update `llm-wiki/index.md` with new/updated pages.
7. Append to `llm-wiki/log.md`.

### 7.2 Query (a user asks a question)

1. Read `llm-wiki/index.md` to find candidate pages.
2. Read those pages in full (the wiki fits in context window).
3. Synthesize answer with `[[page-name]]` or `[[spec-id#section]]` citations inline.
4. If the answer is valuable (a novel comparison, a non-obvious finding), offer to file it as a new comparison page.

### 7.3 Lint (weekly or on-demand)

1. Walk all pages under `llm-wiki/` (except `index.md`, `log.md`, `AGENTS.md`).
2. For each page:
   - Check frontmatter validity.
   - Check all `[[X]]` wikilinks resolve.
   - Check at least one inbound wikilink (no orphans).
   - Check `last_updated` is recent (< 90 days).
3. Write report to `llm-wiki/.lint-report.md` (gitignored) with:
   - Orphan pages
   - Broken wikilinks
   - Missing/invalid frontmatter
   - Stale pages
4. Append summary to `llm-wiki/log.md`.

## 8. Hard rules (NEVER violate)

1. **Verbatim shall-statements.** Do not paraphrase. If a shall-statement is not directly extractable, write `[TODO: clarify]` and move on.
2. **Always cite the source.** Every claim about a spec must be traceable to a section.
3. **Never fabricate.** If you don't know, write `[TODO]`. If a fact is uncertain, mark it `[needs verification]`.
4. **No external knowledge.** Use only what is in `raw/` and `llm-wiki/`. Do not draw on training knowledge of 3GPP — the wiki is the source of truth.
5. **Update the index and log.** Every operation touches these.
6. **Atomic edits.** When updating a page, complete the update; never leave partial content.
7. **No deletion without human approval.** Mark `[DEPRECATED]` rather than deleting.

## 9. Quality bar

- **A spec page should be useful to an engineer who has never read the spec.** Aim for clarity over completeness.
- **A concept page should be definitive.** State the concept, cite the spec, link to related concepts.
- **A procedure page should be step-by-step.** Number the steps. Note the trigger and outcome.
- **A comparison page should be honest.** If the two concepts are nearly identical, say so. If they diverge, explain why.

## 10. Lint rules (enforced by the linter)

- **Orphan**: page with no inbound wikilinks (except `overview/`, `index.md`, `log.md`, `AGENTS.md`, `requirements/`, `comparisons/` if they exist)
- **Broken wikilink**: `[[X]]` where `X` doesn't resolve to any page
- **Missing frontmatter**: page without valid YAML frontmatter
- **Bad frontmatter**: frontmatter missing `id`, `type`, or `last_updated`
- **Citation drift**: `[[raw/...]]` or file path that no longer exists
- **Contradiction**: two pages claiming different facts about the same thing (manual review)
- **Stale**: `last_updated` > 90 days ago AND `type` != `requirement`
