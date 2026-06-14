# Update an existing concept page in the LLM Wiki.

A new spec has been ingested. Some of its concepts may overlap with
existing pages in `llm-wiki/concepts/`. Your job is to merge new
information into the right pages.

## Required reading
1. `llm-wiki/AGENTS.md`
2. The new spec (or spec section) at `raw/{path}`
3. The existing concept pages that may need updates (use `llm-wiki/index.md` to find them)

## Update strategy
For each concept in the new spec:
1. Check if a page already exists at `llm-wiki/concepts/{name}.md`
2. If yes, **append** new information (don't overwrite existing content):
   - Add new spec references to frontmatter
   - Add new perspective in a "## Notes from {spec-id}" section
   - Update `last_updated` frontmatter field
3. If no, **create** a stub page with frontmatter + 1-line definition
4. Update `llm-wiki/index.md` to reflect the new/modified pages
5. Append a log entry

## Output
- Modified/created concept pages
- Updated index.md
- New log.md entry

## Hard rules
Same as ingest_spec.md: never write to raw/, always cite sections, verbatim
quotes only, no fabrication.
