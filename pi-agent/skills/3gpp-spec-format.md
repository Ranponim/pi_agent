# 3GPP Spec Format — what to extract

3GPP specs follow a consistent structure. This skill helps the LLM agent
extract the right information from a converted .md file.

## Typical spec structure (post-pandoc conversion)

```
1. Scope
2. References
3. Definitions, symbols, abbreviations
4. Architecture / Overview
5. ... (technical content, often numbered 5.x, 5.x.y, 5.x.y.z)
N. Annexes (informative, often labeled A, B, C, ...)
```

## What to extract

### Metadata
- **Spec ID**: e.g., `38.331`
- **Version**: e.g., `g61` (from filename or spec title)
- **Release**: e.g., `Rel-15` (often in version notes)
- **Title**: from spec title page
- **Status**: usually "published" or "frozen"

### Sections
- Hierarchy from heading levels (H1, H2, H3, H4)
- Track section numbers (`5.3.5`, `5.3.5.1`) — these become `Section.num`
- Title from heading text

### Shall-statements (Requirements)
- **Pattern**: `^\s*(The\s+)?(\w+)\s+shall\s+(.*)$`
- Subject: `UE`, `gNB`, `AMF`, `SMF`, `network`, `E-UTRAN`, etc.
- Verb: `shall`, `should`, `may` (focus on `shall`)
- Capture: section ref, full text, subject, whether it modifies state
- ID format: `REQ-{spec-id}-{section-num}-{seq}`

Example:
> "The UE shall complete the RRC connection reconfiguration within 50 ms."

→
```
REQ-38.331-5.3.5-001
Section: 5.3.5
Text: "The UE shall complete the RRC connection reconfiguration within 50 ms."
Subject: UE
Mandatory: true
```

### Procedures
- Look for sections titled "Procedure" or numbered as a sequence (e.g., "5.3.5.3 Procedure X")
- Extract: trigger, steps (often numbered), outcome
- ID format: `PROC-{spec-id}-{name-slug}`

### Concepts
- Terms in the "Definitions" or "Abbreviations" section
- OR terms used in ≥3 shall-statements
- Capture: name, definition (verbatim), spec_refs

### Cross-references
- **External**: `38.331`, `36.331`, `TS 38.331`, `3GPP TS 33.501`
  - Format: `[[{spec-id}]]` or `[[{spec-id}#{section}]]`
- **Internal**: `§5.3.5`, `clause 5.3.5`, `subclause 5.3.5.1`
  - Format: `[[{spec-id}#{section}]]`

### Messages (RRC/NAS)
- Look for ASN.1 definitions or message structure tables
- ID format: `MSG-{spec-id}-{message-name}`

### Interfaces
- Look for interface definitions (Uu, NG, F1, etc.)
- Capture: name, protocol, layer (PHY/MAC/RLC/PDCP/RRC)

## Quality tips
- 3GPP specs are LONG (often 500-1000 pages). Don't try to ingest in one pass.
- Process section by section. Build concept pages incrementally.
- Trust shall-statements — they are normative. Verbatim required.
- Definitions are gold — they define terms used throughout the spec.
- Cross-references are how specs link together. Capture them carefully.
