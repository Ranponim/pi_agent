# Lint the LLM Wiki for health issues.

You are a wiki health-checker. Read all pages in `llm-wiki/` and identify:

## Check categories

### 1. Orphan pages
Pages with NO inbound wikilinks. Use `grep -rE "\[\[page-name\]\]" llm-wiki/`
to find references. Pages in `overview/`, `index.md`, `log.md`, `AGENTS.md`
are exempt.

### 2. Broken wikilinks
Wikilinks to pages that don't exist. For each `[[X]]` in the wiki, verify
`llm-wiki/.../X.md` (or appropriate path) exists.

### 3. Missing or invalid frontmatter
Every wiki page MUST have YAML frontmatter with at minimum:
- `id` (matches filename)
- `type` (one of: spec, concept, procedure, requirement, interface, message, comparison, layer)
- `last_updated` (ISO date)

### 4. Citation integrity
Every `[[raw/...]]` or file path reference must resolve to an existing file.
Every `[[spec-id#section]]` must point to a real section in the named spec.

### 5. Contradictions
Look for pages that disagree on the same fact (e.g., two pages claiming
different numbers of HARQ processes for LTE). Flag for human review.

### 6. Stale claims
Pages that haven't been updated in >90 days, OR pages that reference a
spec version that has been superseded by a newer ingestion.

## Output
Write a report to `llm-wiki/.lint-report.md` (gitignored) with:
- Each issue categorized
- Page name + line number where possible
- Suggested fix (e.g., "add wikilink from X to Y")
- A summary count: `{N} orphans, {M} broken links, ...`

Exit code 0 if no issues, 1 if issues found (humans review the report).
