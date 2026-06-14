# Wiki Maintenance — operational rules

This skill describes the day-to-day operations the Pi agent performs on
the LLM Wiki.

## The three operations

### 1. Ingest
Trigger: a new spec is dropped into `raw/`.

Steps:
1. Read the spec file in `raw/`
2. Write/update `llm-wiki/specs/{spec-id}.md` per `ingest_spec.md` prompt
3. Create/update concept pages in `llm-wiki/concepts/`
4. Create/update procedure pages in `llm-wiki/procedures/`
5. Extract requirements to `llm-wiki/requirements/`
6. Update `llm-wiki/index.md` (auto-managed catalog)
7. Append to `llm-wiki/log.md` with prefix `## [YYYY-MM-DD] ingest | ...`

Expected blast radius: 1 new spec page + 5-20 modified concept/procedure pages + 1 index + 1 log.

### 2. Query
Trigger: a user asks a question via the dashboard.

Steps:
1. Read `llm-wiki/index.md` to find candidate pages
2. Read those pages in full (the wiki fits in context)
3. Synthesize answer with citations (`[[page-name]]` or `[[spec-id#section]]`)
4. If the answer is novel/valuable, offer to file it as a new comparison page

Output: HTML stream (HTMX) with the answer inline.

### 3. Lint
Trigger: weekly cron, or on-demand via `/lint` dashboard route.

Steps:
1. Run `scripts/lint_wiki.sh` (which invokes `python -m ingestion.tests.test_ingest_wiki`)
2. For each issue, decide: fix automatically OR flag for human
3. Append lint result to `llm-wiki/log.md`
4. Output report to `llm-wiki/.lint-report.md` (gitignored)

## Frontmatter schema (mandatory on every page)

```yaml
---
id: {lowercase-hyphenated-filename-without-md}
type: spec | concept | procedure | requirement | interface | message | comparison | layer
spec_refs: [{spec-id}, ...]      # which specs define this
related: [{wikilink}, ...]       # cross-references to other wiki pages
release_introduced: {N}          # which 3GPP release first defined this
last_updated: {YYYY-MM-DD}
sources_processed: {N}           # how many ingestions touched this page
---
```

## Wikilink conventions

- Specs: `[[38.331]]`, `[[36.331]]` (uppercase, with dots)
- Sections: `[[38.331#5.3.5]]` (spec + hash + section number)
- Concepts: `[[harq]]`, `[[pdcp-security]]` (lowercase, hyphenated)
- Procedures: `[[initial-access]]`, `[[handover]]` (lowercase, hyphenated)
- Layers: `[[layer:mac]]`, `[[layer:pdcp]]` (prefixed for clarity)
- Comparisons: `[[comparison:lte-vs-nr-mac]]` (prefixed for clarity)

## Lint rules (the linter checks these)

1. **Orphan page**: page with no inbound wikilinks (except `overview/`, `index.md`, `log.md`, `AGENTS.md`)
2. **Broken wikilink**: `[[X]]` where `X` doesn't resolve to any page
3. **Missing frontmatter**: page without valid YAML frontmatter
4. **Bad frontmatter**: frontmatter missing required fields
5. **Citation drift**: `[[raw/...]]` or file path that no longer exists
6. **Contradiction**: two pages claiming different facts about the same thing
7. **Stale**: page with `last_updated` > 90 days ago

## Log format (parseable)

```markdown
## [YYYY-MM-DD] ingest | {spec-id} v{version}
## [YYYY-MM-DD] query | {1-line topic}
## [YYYY-MM-DD] lint | {summary, e.g., "2 orphans, 1 broken link"}
```

The log is append-only. `grep "^## \[" llm-wiki/log.md | tail -5` should
return the 5 most recent operations.

## Index format

```markdown
# Index

## Specs
- [[38.331]] — NR RRC (v17.1.0, Rel-17)
- [[36.331]] — E-UTRA RRC (v17.1.0, Rel-17)
...

## Concepts
- [[harq]] — Hybrid ARQ
- [[pdcp-security]] — PDCP security
...

## Procedures
- [[initial-access]] — Initial access procedure
...

## Layers
- [[layer:phy]] — Physical layer
- [[layer:mac]] — MAC layer
...

## Comparisons
- [[comparison:lte-vs-nr-mac]] — LTE vs NR MAC
...
```

The index is regenerated after every ingest by the agent. It is the
**first file read** during a query.
