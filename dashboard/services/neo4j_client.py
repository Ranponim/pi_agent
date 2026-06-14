"""
Neo4j client wrapper. Provides typed query helpers for the dashboard.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from neo4j import Driver, GraphDatabase, Session

load_dotenv(Path(__file__).parent.parent.parent / ".env")

_NEO4J_URI = os.environ.get("NEO4J_URI", "bolt://127.0.0.1:7687")
_NEO4J_USER = os.environ.get("NEO4J_USER", "neo4j")
_NEO4J_PASSWORD = os.environ.get("NEO4J_PASSWORD", "")

_driver: Driver | None = None


def get_driver() -> Driver:
    global _driver
    if _driver is None:
        if not _NEO4J_PASSWORD:
            print("ERROR: NEO4J_PASSWORD not set in .env", file=sys.stderr)
            sys.exit(1)
        _driver = GraphDatabase.driver(_NEO4J_URI, auth=(_NEO4J_USER, _NEO4J_PASSWORD))
    return _driver


def close_driver() -> None:
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None


def run_query(cypher: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    driver = get_driver()
    with driver.session() as session:
        result = session.run(cypher, params or {})
        return [dict(record) for record in result]


def list_specs() -> list[dict[str, Any]]:
    return run_query(
        """
        MATCH (s:Specification)
        OPTIONAL MATCH (s)-[:HAS_SECTION*]->(sec:Section)
        OPTIONAL MATCH (s)-[:DEFINES]->(c:Concept)
        RETURN s.id AS id,
               s.title AS title,
               s.version AS version,
               s.release AS release,
               count(DISTINCT sec) AS section_count,
               count(DISTINCT c) AS concept_count
        ORDER BY s.id
        """
    )


def get_spec(spec_id: str) -> dict[str, Any] | None:
    rows = run_query(
        """
        MATCH (s:Specification {id: $id})
        OPTIONAL MATCH (s)-[:HAS_SECTION*]->(sec:Section)
        OPTIONAL MATCH (s)-[:DEFINES]->(c:Concept)
        RETURN s.id AS id, s.title AS title, s.version AS version,
               s.release AS release,
               count(DISTINCT sec) AS section_count,
               count(DISTINCT c) AS concept_count
        """,
        {"id": spec_id},
    )
    return rows[0] if rows else None


def get_spec_sections(spec_id: str) -> list[dict[str, Any]]:
    return run_query(
        """
        MATCH (s:Specification {id: $id})-[:HAS_SECTION]->(root:Section)
        WHERE root.parentNum = "" OR root.parentNum IS NULL
        OPTIONAL MATCH (root)-[:HAS_CHILD*1..2]->(child:Section)
        WITH root, collect(DISTINCT child) AS children
        RETURN root.num AS num, root.title AS title, root.level AS level,
               [c IN children | c.num] AS child_nums
        ORDER BY num
        """,
        {"id": spec_id},
    )


def get_spec_requirements(spec_id: str, limit: int = 50) -> list[dict[str, Any]]:
    return run_query(
        """
        MATCH (:Specification {id: $id})-[:HAS_SECTION*]->(sec:Section)-[:CONTAINS]->(r:Requirement)
        RETURN r.id AS id, r.sectionNum AS section, r.text AS text,
               r.subject AS subject, r.isMandatory AS is_mandatory
        ORDER BY r.sectionNum, r.id
        LIMIT $limit
        """,
        {"id": spec_id, "limit": limit},
    )


def get_spec_concepts(spec_id: str) -> list[dict[str, Any]]:
    return run_query(
        """
        MATCH (s:Specification {id: $id})-[:DEFINES]->(c:Concept)
        RETURN c.name AS name, c.definition AS definition
        ORDER BY c.name
        """,
        {"id": spec_id},
    )


def find_concept(name: str) -> dict[str, Any] | None:
    rows = run_query(
        """
        MATCH (c:Concept {name: $name})
        OPTIONAL MATCH (s:Specification)-[:DEFINES]->(c)
        RETURN c.name AS name, c.definition AS definition,
               collect(DISTINCT s.id) AS defined_in
        """,
        {"name": name},
    )
    return rows[0] if rows else None


def impact_analysis(req_id: str, depth: int = 3) -> dict[str, Any]:
    rows = run_query(
        """
        MATCH (r:Requirement {id: $id})
        OPTIONAL MATCH (r)-[:DEPENDS_ON*0..3]->(down:Requirement)
        OPTIONAL MATCH (up:Requirement)-[:DEPENDS_ON*0..3]->(r)
        RETURN r.id AS id,
               r.text AS text,
               collect(DISTINCT down.id) AS downstream,
               collect(DISTINCT up.id) AS upstream
        """,
        {"id": req_id, "depth": depth},
    )
    if not rows:
        return {"id": req_id, "found": False}
    row = rows[0]
    return {
        "id": row["id"],
        "text": row["text"],
        "found": True,
        "downstream": [d for d in row["downstream"] if d],
        "upstream": [u for u in row["upstream"] if u],
        "blast_radius": len([d for d in row["downstream"] if d]) + len([u for u in row["upstream"] if u]),
    }


def search_requirement_text(text: str, limit: int = 25) -> list[dict[str, Any]]:
    return run_query(
        """
        MATCH (r:Requirement)
        WHERE toLower(r.text) CONTAINS toLower($text)
        RETURN r.id AS id, r.specId AS spec_id, r.sectionNum AS section,
               r.text AS text
        ORDER BY r.specId, r.sectionNum
        LIMIT $limit
        """,
        {"text": text, "limit": limit},
    )


def stats() -> dict[str, int]:
    rows = run_query(
        """
        OPTIONAL MATCH (s:Specification) WITH count(s) AS specs
        OPTIONAL MATCH (sec:Section) WITH specs, count(sec) AS sections
        OPTIONAL MATCH (r:Requirement) WITH specs, sections, count(r) AS requirements
        OPTIONAL MATCH (p:Procedure) WITH specs, sections, requirements, count(p) AS procedures
        OPTIONAL MATCH (c:Concept) WITH specs, sections, requirements, procedures, count(c) AS concepts
        OPTIONAL MATCH (x:CrossReference) WITH specs, sections, requirements, procedures, concepts, count(x) AS crossrefs
        RETURN specs, sections, requirements, procedures, concepts, crossrefs
        """
    )
    return rows[0] if rows else {}
