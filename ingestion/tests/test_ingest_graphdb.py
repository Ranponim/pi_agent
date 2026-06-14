"""Per-spec node count validation tests for the GraphDB ingestor.

Run after each spec ingestion. Asserts the node counts fall within
the calibrated ranges from the implementation plan (see Plan Graph Model table).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv(Path(__file__).parent.parent.parent / ".env")

EXPECTED_RANGES = {
    "38.331": {"sections": (400, 800), "requirements": (0, 200), "procedures": (0, 10), "concepts": (0, 60)},
    "36.331": {"sections": (400, 800), "requirements": (0, 200), "procedures": (0, 10), "concepts": (0, 60)},
    "38.300": {"sections": (400, 800), "requirements": (0, 100), "procedures": (0, 10), "concepts": (0, 200)},
    "36.300": {"sections": (500, 900), "requirements": (0, 100), "procedures": (0, 10), "concepts": (0, 100)},
    "37.324": {"sections": (20, 100),  "requirements": (0, 50),  "procedures": (0, 5),  "concepts": (0, 30)},
    "38.211": {"sections": (200, 400), "requirements": (0, 100), "procedures": (0, 5),  "concepts": (0, 30)},
    "36.211": {"sections": (0, 300),   "requirements": (0, 50),  "procedures": (0, 5),  "concepts": (0, 30)},
    "38.212": {"sections": (100, 300), "requirements": (0, 50),  "procedures": (0, 5),  "concepts": (0, 30)},
    "36.212": {"sections": (50, 200),  "requirements": (0, 50),  "procedures": (0, 5),  "concepts": (0, 30)},
    "38.213": {"sections": (50, 200),  "requirements": (0, 50),  "procedures": (0, 5),  "concepts": (0, 30)},
    "36.213": {"sections": (0, 100),   "requirements": (0, 50),  "procedures": (0, 5),  "concepts": (0, 30)},
    "38.214": {"sections": (100, 300), "requirements": (0, 200), "procedures": (0, 5),  "concepts": (0, 30)},
    "36.214": {"sections": (0, 100),   "requirements": (0, 50),  "procedures": (0, 5),  "concepts": (0, 30)},
    "38.321": {"sections": (200, 400), "requirements": (0, 100), "procedures": (0, 5),  "concepts": (0, 80)},
    "36.321": {"sections": (100, 300), "requirements": (0, 50),  "procedures": (0, 5),  "concepts": (0, 50)},
    "38.322": {"sections": (50, 200),  "requirements": (0, 50),  "procedures": (0, 5),  "concepts": (0, 30)},
    "36.322": {"sections": (50, 200),  "requirements": (0, 50),  "procedures": (0, 5),  "concepts": (0, 30)},
    "38.323": {"sections": (50, 200),  "requirements": (0, 50),  "procedures": (0, 5),  "concepts": (0, 50)},
    "36.323": {"sections": (100, 300), "requirements": (0, 50),  "procedures": (0, 30), "concepts": (0, 30)},
}

FIXTURE_RANGES = {
    "38.331": {"sections": (5, 100), "requirements": (1, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "36.331": {"sections": (5, 100), "requirements": (1, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "38.300": {"sections": (5, 100), "requirements": (1, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "36.300": {"sections": (5, 100), "requirements": (0, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "37.324": {"sections": (5, 100), "requirements": (1, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "38.211": {"sections": (5, 100), "requirements": (1, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "36.211": {"sections": (5, 100), "requirements": (1, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "38.212": {"sections": (5, 100), "requirements": (1, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "36.212": {"sections": (5, 100), "requirements": (1, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "38.213": {"sections": (5, 100), "requirements": (1, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "36.213": {"sections": (5, 100), "requirements": (1, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "38.214": {"sections": (5, 100), "requirements": (1, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "36.214": {"sections": (5, 100), "requirements": (1, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "38.321": {"sections": (5, 100), "requirements": (1, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "36.321": {"sections": (5, 100), "requirements": (1, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "38.322": {"sections": (5, 100), "requirements": (1, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "36.322": {"sections": (5, 100), "requirements": (0, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "38.323": {"sections": (5, 100), "requirements": (1, 100), "procedures": (0, 10), "concepts": (0, 20)},
    "36.323": {"sections": (5, 100), "requirements": (1, 100), "procedures": (0, 10), "concepts": (0, 20)},
}


def get_driver():
    uri = os.environ.get("NEO4J_URI", "bolt://127.0.0.1:7687")
    user = os.environ.get("NEO4J_USER", "neo4j")
    password = os.environ.get("NEO4J_PASSWORD")
    if not password:
        print("ERROR: NEO4J_PASSWORD not set in .env", file=sys.stderr)
        sys.exit(1)
    return GraphDatabase.driver(uri, auth=(user, password))


def count_for_spec(session, spec_id: str) -> dict[str, int]:
    result = session.run(
        """
        OPTIONAL MATCH (s:Specification {id: $specId})-[:HAS_SECTION*]->(sec:Section)
        WITH s, count(DISTINCT sec) AS sections
        OPTIONAL MATCH (:Specification {id: $specId})-[:HAS_SECTION*]->()-[:CONTAINS]->(r:Requirement)
        WITH s, sections, count(DISTINCT r) AS requirements
        OPTIONAL MATCH (p:Procedure {specId: $specId})
        WITH s, sections, requirements, count(DISTINCT p) AS procedures
        OPTIONAL MATCH (:Specification {id: $specId})-[:DEFINES]->(c:Concept)
        RETURN sections, requirements, procedures, count(DISTINCT c) AS concepts
        """,
        specId=spec_id,
    ).single()
    return dict(result) if result else {}


def test_spec_in_range(spec_id: str, expected: dict, actual: dict) -> list[str]:
    failures = []
    for label, (lo, hi) in expected.items():
        actual_count = actual.get(label, 0)
        if not (lo <= actual_count <= hi):
            failures.append(
                f"  ❌ {spec_id}.{label}: expected {lo}-{hi}, got {actual_count}"
            )
        else:
            print(f"  ✅ {spec_id}.{label}: {actual_count} (in range {lo}-{hi})")
    return failures


def main() -> int:
    import os
    use_fixture = os.environ.get("USE_FIXTURE_RANGES", "0") == "1"
    ranges = FIXTURE_RANGES if use_fixture else EXPECTED_RANGES
    print(f"Using {'FIXTURE' if use_fixture else 'PRODUCTION'} ranges")
    driver = get_driver()
    try:
        with driver.session() as session:
            ingested = session.run(
                "MATCH (s:Specification) WHERE s.id IN $ids RETURN s.id AS id",
                ids=list(ranges.keys()),
            ).values()
            ingested_ids = [row[0] for row in ingested]
            if not ingested_ids:
                print("No specs found in graph. Ingest first.")
                return 1
            print(f"Validating {len(ingested_ids)} spec(s)...\n")
            all_failures: list[str] = []
            for spec_id in ingested_ids:
                if spec_id not in ranges:
                    print(f"  ⚠️  {spec_id}: no expected range defined, skipping")
                    continue
                actual = count_for_spec(session, spec_id)
                failures = test_spec_in_range(spec_id, ranges[spec_id], actual)
                all_failures.extend(failures)
                print()
            if all_failures:
                print("FAILURES:")
                print("\n".join(all_failures))
                return 1
            print("✅ All specs within expected node count ranges")
            return 0
    finally:
        driver.close()


if __name__ == "__main__":
    sys.exit(main())
