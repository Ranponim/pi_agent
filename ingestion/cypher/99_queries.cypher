// Demo query library (20-30 queries) — run after spec ingestion.
// Use these in dashboard /compare and /graph/impact views.

// ─── 1. Spec summary ───────────────────────────────────────
MATCH (s:Specification)
WHERE s.id IN ['38.331', '36.331', '38.300', '36.300', '37.324']
RETURN s.id, s.title, s.version, s.release
ORDER BY s.id;

// ─── 2. Section tree of 38.331 (top-level) ─────────────────
MATCH (s:Specification {id: '38.331'})-[:HAS_SECTION]->(root:Section)
WHERE root.level = 1
RETURN root.num AS num, root.title AS title
ORDER BY root.num;

// ─── 3. Section count per spec ─────────────────────────────
MATCH (s:Specification)-[:HAS_SECTION*]->(sec:Section)
WHERE s.id IN ['38.331', '36.331', '38.300', '36.300', '37.324']
RETURN s.id, count(DISTINCT sec) AS section_count
ORDER BY s.id;

// ─── 4. Requirement count per spec ──────────────────────────
MATCH (s:Specification)-[:HAS_SECTION*]->(sec:Section)-[:CONTAINS]->(r:Requirement)
WHERE s.id IN ['38.331', '36.331', '38.300', '36.300', '37.324']
RETURN s.id, count(r) AS req_count
ORDER BY s.id;

// ─── 5. Mandatory vs conditional requirements ─────────────
MATCH (r:Requirement {specId: '38.331'})
RETURN r.isMandatory AS mandatory, count(*) AS n
ORDER BY mandatory DESC;

// ─── 6. Subjects per spec ──────────────────────────────────
MATCH (r:Requirement {specId: '38.331'})
RETURN r.subject AS subject, count(*) AS n
ORDER BY n DESC
LIMIT 10;

// ─── 7. Impact analysis: what breaks if I change REQ-38.331-5.3.5-001? ──
MATCH (r:Requirement {id: 'REQ-38.331-5.3.5-001'})
OPTIONAL MATCH (r)-[:DEPENDS_ON*0..3]->(downstream:Requirement)
OPTIONAL MATCH (upstream:Requirement)-[:DEPENDS_ON*0..3]->(r)
RETURN r.id,
       collect(DISTINCT downstream.id) AS brokenBy,
       collect(DISTINCT upstream.id) AS depends,
       size(collect(DISTINCT downstream.id)) + size(collect(DISTINCT upstream.id)) AS blast_radius
       // Sorted by blast radius for prioritization
ORDER BY blast_radius DESC;

// ─── 8. Cross-spec references to 38.331 §5.3.5 ─────────────
MATCH (ref:Section {specId: '38.331', num: '5.3.5'})<-[:REFERENCES]-(src:Section)
WHERE src.specId <> '38.331'
RETURN src.specId AS spec, src.num AS clause, src.title AS title
ORDER BY spec, num;

// ─── 9. All cross-references from one spec ─────────────────
MATCH (x:CrossReference {fromSpecId: '38.331'})-[r]->()
RETURN type(r) AS ref_type, x.toSpecId AS to_spec, count(*) AS n
ORDER BY n DESC;

// ─── 10. Concept co-occurrence (which concepts appear together) ──
MATCH (c1:Concept)<-[:DEFINES]-(s1:Specification),
      (c2:Concept)<-[:DEFINES]-(s2:Specification)
WHERE s1.id = s2.id AND c1.name < c2.name
RETURN c1.name AS concept_a, c2.name AS concept_b, s1.id AS spec, count(*) AS weight
ORDER BY weight DESC
LIMIT 20;

// ─── 11. Procedure inventory per spec ──────────────────────
MATCH (p:Procedure)
WHERE p.specId IN ['38.331', '36.331']
RETURN p.specId AS spec, p.id, p.name
ORDER BY spec, p.id;

// ─── 12. SPEC superseded chain ─────────────────────────────
MATCH path = (s1:Specification)-[:SUPERSEDES*]->(s2:Specification)
RETURN [n IN nodes(path) | n.id] AS chain
LIMIT 10;

// ─── 13. Sections with most references (hub sections) ──────
MATCH (s:Section)-[r:REFERENCES]-(:Section)
WHERE s.specId IN ['38.331', '36.331']
RETURN s.specId AS spec, s.num AS num, s.title AS title, count(r) AS refs
ORDER BY refs DESC
LIMIT 10;

// ─── 14. Concept defined in spec but not referenced ────────
MATCH (c:Concept {specId: '38.331'})
WHERE NOT (c)<-[:REFERENCES]-()
RETURN c.name, c.definition
LIMIT 20;

// ─── 15. Requirements with no parent procedure ─────────────
MATCH (r:Requirement {specId: '38.331'})
WHERE NOT (r)-[:PART_OF]->(:Procedure)
RETURN count(r) AS orphan_requirements;

// ─── 16. Search for "HARQ" mentions across all specs ────────
MATCH (c:Concept)
WHERE c.name CONTAINS 'harq' OR toLower(coalesce(c.definition, '')) CONTAINS 'harq'
RETURN c.name, c.specId, c.definition
LIMIT 20;

// ─── 17. Find spec A's concepts not present in spec B (LTE vs NR) ──
MATCH (c1:Concept {specId: '36.331'})
WHERE NOT EXISTS {
  MATCH (c2:Concept {specId: '38.331'})
  WHERE c2.name = c1.name OR c2.definition = c1.definition
}
RETURN c1.name AS lte_only
ORDER BY lte_only
LIMIT 20;

MATCH (c2:Concept {specId: '38.331'})
WHERE NOT EXISTS {
  MATCH (c1:Concept {specId: '36.331'})
  WHERE c2.name = c1.name OR c2.definition = c1.definition
}
RETURN c2.name AS nr_only
ORDER BY nr_only
LIMIT 20;

// ─── 18. Section hierarchy depth per spec ──────────────────
MATCH (s:Specification)-[:HAS_SECTION*]->(sec:Section)
WHERE s.id IN ['38.331', '36.331']
RETURN s.id, max(sec.level) AS max_depth, count(sec) AS section_count
ORDER BY s.id;

// ─── 19. Requirement chain from test case back to spec ─────
// (Useful when TestCase nodes are loaded in Tier 2)
MATCH path = (r:Requirement)<-[:VERIFIES]-(tc:TestCase)
WHERE r.specId = '38.331'
RETURN tc.id AS test_case, r.id AS requirement
LIMIT 25;

// ─── 20. Concept neighborhoods (graph expansion) ───────────
MATCH (c:Concept {name: 'harq'})<-[:DEFINES]-(spec:Specification)
RETURN spec.id, spec.title;
