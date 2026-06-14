"""
Ingest parsed spec data into Neo4j.

Usage:
    python -m ingestion.ingest_graphdb \\
        --parsed ingestion/parsed/38.331.json \\
        --apply-schema  # one-time: apply cypher/01_constraints.cypher + 02_indexes.cypher

Schema applied via APOC's cypher execution (or the neo4j driver's execute_write).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from neo4j import GraphDatabase


def get_driver():
    load_dotenv(Path(__file__).parent.parent / ".env")
    uri = os.environ.get("NEO4J_URI", "bolt://127.0.0.1:7687")
    user = os.environ.get("NEO4J_USER", "neo4j")
    password = os.environ.get("NEO4J_PASSWORD")
    if not password:
        print("ERROR: NEO4J_PASSWORD not set in .env", file=sys.stderr)
        sys.exit(1)
    return GraphDatabase.driver(uri, auth=(user, password))


def apply_schema(driver, cypher_dir: Path) -> None:
    """Run 01_constraints.cypher + 02_indexes.cypher in order."""
    for fname in ["01_constraints.cypher", "02_indexes.cypher"]:
        cypher_path = cypher_dir / fname
        if not cypher_path.is_file():
            print(f"WARNING: {cypher_path} not found", file=sys.stderr)
            continue
        statements = [s.strip() for s in cypher_path.read_text(encoding="utf-8").split(";") if s.strip()]
        with driver.session() as session:
            for stmt in statements:
                if not stmt:
                    continue
                session.run(stmt)
        print(f"  applied: {fname} ({len(statements)} statements)")


def ingest_spec(driver, parsed: dict) -> None:
    spec_id = parsed["spec_id"]
    version = parsed["version"]
    title = parsed.get("title", spec_id)

    with driver.session() as session:
        session.run(
            """
            MERGE (s:Specification {id: $id})
            SET s.series = $series,
                s.version = $version,
                s.title = $title,
                s.release = $release
            """,
            id=spec_id,
            series=spec_id.split(".")[0] + ".xxx",
            version=version,
            title=title,
            release=parsed.get("release", ""),
        )

        if parsed["sections"]:
            section_rows = [
                {
                    "specId": s["spec_id"],
                    "num": s["num"],
                    "title": s["title"],
                    "level": s["level"],
                    "parentNum": s.get("parent_num") or "",
                    "fullPath": s.get("full_path", s["num"]),
                }
                for s in parsed["sections"]
                if s.get("num")
            ]
            if section_rows:
                session.run(
                    """
                    UNWIND $rows AS row
                    MERGE (s:Section {specId: row.specId, num: row.num})
                    SET s.title = row.title,
                        s.level = row.level,
                        s.parentNum = row.parentNum,
                        s.fullPath = row.fullPath
                    WITH s, row
                    MATCH (spec:Specification {id: row.specId})
                    MERGE (spec)-[:HAS_SECTION]->(s)
                    """,
                    rows=section_rows,
                )

        for sec in parsed["sections"]:
            if not sec.get("num") or not sec.get("parent_num"):
                continue
            session.run(
                """
                MATCH (parent:Section {specId: $specId, num: $parentNum})
                MATCH (child:Section {specId: $specId, num: $childNum})
                MERGE (parent)-[:HAS_CHILD]->(child)
                """,
                specId=sec["spec_id"],
                parentNum=sec["parent_num"],
                childNum=sec["num"],
            )

        if parsed["requirements"]:
            req_rows = [
                {
                    "id": r["id"],
                    "specId": r["spec_id"],
                    "sectionNum": r["section_num"],
                    "text": r["text"],
                    "subject": r["subject"],
                    "modality": r["modality"],
                    "isMandatory": r["is_mandatory"],
                }
                for r in parsed["requirements"]
            ]
            session.run(
                """
                UNWIND $rows AS row
                MERGE (r:Requirement {id: row.id})
                SET r.specId = row.specId,
                    r.sectionNum = row.sectionNum,
                    r.text = row.text,
                    r.subject = row.subject,
                    r.modality = row.modality,
                    r.isMandatory = row.isMandatory
                WITH r, row
                MATCH (s:Section {specId: row.specId, num: row.sectionNum})
                MERGE (s)-[:CONTAINS]->(r)
                """,
                rows=req_rows,
            )

        if parsed["procedures"]:
            proc_rows = [
                {
                    "id": p["id"],
                    "specId": p["spec_id"],
                    "sectionNum": p["section_num"],
                    "name": p["name"],
                    "trigger": p.get("trigger") or "",
                    "outcome": p.get("outcome") or "",
                }
                for p in parsed["procedures"]
            ]
            session.run(
                """
                UNWIND $rows AS row
                MERGE (p:Procedure {id: row.id})
                SET p.specId = row.specId,
                    p.sectionNum = row.sectionNum,
                    p.name = row.name,
                    p.trigger = row.trigger,
                    p.outcome = row.outcome
                """,
                rows=proc_rows,
            )

        if parsed["concepts"]:
            concept_rows = [
                {
                    "name": c["name"],
                    "specId": c["spec_id"],
                    "definition": c.get("definition") or "",
                    "source": c["source"],
                }
                for c in parsed["concepts"]
            ]
            session.run(
                """
                UNWIND $rows AS row
                MERGE (c:Concept {name: row.name})
                ON CREATE SET c.firstSeenSpec = row.specId
                MERGE (spec:Specification {id: row.specId})
                MERGE (spec)-[:DEFINES]->(c)
                WITH c, row
                SET c.specId = row.specId,
                    c.definition = CASE
                        WHEN row.definition <> '' AND (c.definition IS NULL OR c.definition = '')
                        THEN row.definition
                        ELSE c.definition
                    END
                """,
                rows=concept_rows,
            )

        if parsed["cross_references"]:
            xref_rows = []
            for i, x in enumerate(parsed["cross_references"]):
                xref_rows.append({
                    "id": f"XREF-{spec_id}-{i:05d}",
                    "fromSpecId": x["from_spec_id"],
                    "fromSection": x["from_section"],
                    "toSpecId": x["to_spec_id"],
                    "toSection": x.get("to_section") or "",
                    "refType": x["ref_type"],
                })
            session.run(
                """
                UNWIND $rows AS row
                MERGE (x:CrossReference {id: row.id})
                SET x.fromSpecId = row.fromSpecId,
                    x.fromSection = row.fromSection,
                    x.toSpecId = row.toSpecId,
                    x.toSection = row.toSection,
                    x.refType = row.refType
                WITH x, row
                MATCH (src:Section {specId: row.fromSpecId, num: row.fromSection})
                OPTIONAL MATCH (dst:Section {specId: row.toSpecId, num: row.toSection})
                FOREACH (_ IN CASE WHEN dst IS NOT NULL THEN [1] ELSE [] END |
                    MERGE (src)-[:REFERENCES]->(dst)
                )
                """,
                rows=xref_rows,
            )

    print(f"  ingested {spec_id} v{version}")
    print(f"    sections:     {len(parsed['sections'])}")
    print(f"    requirements: {len(parsed['requirements'])}")
    print(f"    procedures:   {len(parsed['procedures'])}")
    print(f"    concepts:     {len(parsed['concepts'])}")
    print(f"    cross_refs:   {len(parsed['cross_references'])}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest parsed spec into Neo4j")
    parser.add_argument("--parsed", type=Path, help="Path to parsed JSON (output of parse_spec.py)")
    parser.add_argument("--apply-schema", action="store_true", help="Apply 01_constraints.cypher + 02_indexes.cypher first")
    parser.add_argument("--cypher-dir", type=Path, default=Path(__file__).parent / "cypher")
    args = parser.parse_args()

    if not args.parsed and not args.apply_schema:
        parser.error("Provide --parsed <json> or --apply-schema")

    driver = get_driver()
    try:
        with driver:
            if args.apply_schema:
                print("Applying schema (constraints + indexes)...")
                apply_schema(driver, args.cypher_dir)
            if args.parsed:
                if not args.parsed.is_file():
                    print(f"ERROR: {args.parsed} not found", file=sys.stderr)
                    return 1
                data = json.loads(args.parsed.read_text(encoding="utf-8"))
                ingest_spec(driver, data)
    finally:
        driver.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
