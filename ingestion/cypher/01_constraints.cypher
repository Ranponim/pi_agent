// Neo4j 5.x constraints for 3GPP knowledge graph.
// Idempotent: safe to re-run. Will fail with "already exists" only on duplicate ID.
//
// Apply with:
//   cypher-shell -u neo4j -p <pw> -f ingestion/cypher/01_constraints.cypher
// or from py2neo / neo4j driver.

CREATE CONSTRAINT spec_id_unique IF NOT EXISTS
    FOR (s:Specification) REQUIRE s.id IS UNIQUE;

CREATE CONSTRAINT section_node_key IF NOT EXISTS
    FOR (s:Section) REQUIRE (s.specId, s.num) IS UNIQUE;

CREATE CONSTRAINT req_id_unique IF NOT EXISTS
    FOR (r:Requirement) REQUIRE r.id IS UNIQUE;

CREATE CONSTRAINT proc_id_unique IF NOT EXISTS
    FOR (p:Procedure) REQUIRE p.id IS UNIQUE;

CREATE CONSTRAINT concept_name_unique IF NOT EXISTS
    FOR (c:Concept) REQUIRE c.name IS UNIQUE;

CREATE CONSTRAINT crossref_id_unique IF NOT EXISTS
    FOR (x:CrossReference) REQUIRE x.id IS UNIQUE;

CREATE CONSTRAINT message_id_unique IF NOT EXISTS
    FOR (m:Message) REQUIRE m.id IS UNIQUE;

CREATE CONSTRAINT interface_name_unique IF NOT EXISTS
    FOR (i:Interface) REQUIRE i.name IS UNIQUE;

CREATE CONSTRAINT ie_id_unique IF NOT EXISTS
    FOR (ie:IE) REQUIRE ie.id IS UNIQUE;

CREATE CONSTRAINT release_id_unique IF NOT EXISTS
    FOR (r:Release) REQUIRE r.id IS UNIQUE;
