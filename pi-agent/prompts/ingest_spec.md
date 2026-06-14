# Ingest a single 3GPP spec into the LLM Wiki.

You are maintaining a 3GPP LLM Wiki at `llm-wiki/`. A new spec has been
added to `raw/`. Your job is to read it carefully and produce a wiki page
that captures its essence, plus update the index and log.

## Required reading
1. `llm-wiki/AGENTS.md` — the schema, conventions, and frontmatter format.
   Follow it EXACTLY.
2. `pi-agent/skills/3gpp-spec-format.md` — what to extract from a 3GPP spec.
3. The new spec at `raw/{spec-path}` — read the entire file.
4. The current `llm-wiki/index.md` and `llm-wiki/log.md` (so you update them correctly).

## Output structure
You must produce three changes:

### A. Write the spec page
Path: `llm-wiki/specs/{spec-id}.md`

Required content (see AGENTS.md for full spec):
- YAML frontmatter (id, type=spec, spec_refs, release_introduced, last_updated, sources_processed)
- Summary (1-2 paragraphs)
- Scope and purpose
- Section tree (hierarchical list, max 3 levels deep)
- Key concepts defined (with wikilinks to `llm-wiki/concepts/`)
- Key procedures described (with wikilinks to `llm-wiki/procedures/`)
- Cross-references to other specs (external `[[36.331]]` style)
- 5-10 most important shall-statements (verbatim, with section refs)

### B. Update index.md
Add a one-line entry for the new spec under the "## Specs" section.
The format is:
```
- [[{spec-id}]] — {title} (v{version}, Release {N})
```

### C. Append to log.md
Add a new entry at the top (most recent first):
```
## [{date}] ingest | {spec-id} v{version}
- File: raw/{spec-path}
- Pages touched: specs/{spec-id}.md (new), index.md (updated)
- Notes: {1-2 line summary of what you found}
```

## Hard rules
1. **Never write to `raw/`.** It is immutable.
2. **Always cite the spec section** for every claim. Use `[[{spec-id}#{section-num}]]` syntax.
3. **Verbatim shall-statements.** Do not paraphrase. If unsure, omit.
4. **Wikilink conventions:**
   - Other specs: `[[36.331]]`, `[[38.300]]`
   - Sections: `[[38.331#5.3.5]]`
   - Concepts: `[[harq]]` (lowercase, hyphenated)
   - Procedures: `[[initial-access]]`
5. **If a concept is mentioned multiple times but lacks a page**, create a stub at `llm-wiki/concepts/{name}.md` with just frontmatter and a 1-line definition.
6. **Never fabricate information.** If something is unclear, write `[TODO: clarify]` in the page.

## Quality bar
- The page should be useful to an engineer who has never read the spec.
- It should be concise (max ~500 lines for a 1000-page spec).
- Every claim should be traceable to a specific section.
