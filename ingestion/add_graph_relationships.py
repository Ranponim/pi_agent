"""
Add SUPERSEDES and EQUIVALENT_TO edges between specs for richer demo data.

Synthesizes known 3GPP relationships:
- 36.xxx (LTE) → SUPERSEDED → 38.xxx (NR)
- Layer-equal pairs → EQUIVALENT_TO (e.g., 36.321 ↔ 38.321)

Usage:
    python -m ingestion.add_graph_relationships
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv(Path(__file__).parent.parent / ".env")

SUPERSEDES = [
    ("36.300", "38.300", "E-UTRA overall → NR overall"),
    ("36.211", "38.211", "E-UTRA PHY channels → NR PHY channels"),
    ("36.212", "38.212", "E-UTRA multiplexing → NR multiplexing"),
    ("36.213", "38.213", "E-UTRA PHY procedures → NR PHY procedures"),
    ("36.214", "38.214", "E-UTRA measurements → NR measurements"),
    ("36.321", "38.321", "E-UTRA MAC → NR MAC"),
    ("36.322", "38.322", "E-UTRA RLC → NR RLC"),
    ("36.323", "38.323", "E-UTRA PDCP → NR PDCP"),
    ("36.331", "38.331", "E-UTRA RRC → NR RRC"),
]

EQUIVALENT = [
    ("36.211", "38.211", "PHY channels (LTE ↔ NR)"),
    ("36.212", "38.212", "Multiplexing (LTE ↔ NR)"),
    ("36.213", "38.213", "PHY procedures (LTE ↔ NR)"),
    ("36.214", "38.214", "Measurements (LTE ↔ NR)"),
    ("36.321", "38.321", "MAC (LTE ↔ NR)"),
    ("36.322", "38.322", "RLC (LTE ↔ NR)"),
    ("36.323", "38.323", "PDCP (LTE ↔ NR)"),
    ("36.331", "38.331", "RRC (LTE ↔ NR)"),
]

INTRODUCES = [
    ("37.324", "38.300", "SDAP introduced in 5G NR overall (no LTE equivalent)"),
    ("37.324", "38.323", "SDAP introduced above NR PDCP"),
]

DEPENDS_ON = [
    ("38.331", "38.300", "RRC depends on overall architecture"),
    ("36.331", "36.300", "LTE RRC depends on LTE overall"),
    ("37.324", "38.300", "SDAP depends on NR overall"),
    ("37.324", "38.323", "SDAP depends on NR PDCP"),
    ("38.323", "33.501", "PDCP security depends on 5G security architecture (33.501)"),
    ("36.323", "33.401", "LTE PDCP security depends on LTE security (33.401)"),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Add graph relationship edges")
    args = parser.parse_args()

    driver = GraphDatabase.driver(
        os.environ.get("NEO4J_URI", "bolt://127.0.0.1:7687"),
        auth=(os.environ.get("NEO4J_USER", "neo4j"), os.environ.get("NEO4J_PASSWORD", "")),
    )
    try:
        with driver.session() as session:
            added = 0
            for old, new, note in SUPERSEDES:
                session.run(
                    """
                    MATCH (a:Specification {id: $old})
                    MATCH (b:Specification {id: $new})
                    MERGE (a)-[r:SUPERSEDES]->(b)
                    SET r.note = $note
                    """,
                    old=old, new=new, note=note,
                )
                added += 1
            for a, b, note in EQUIVALENT:
                session.run(
                    """
                    MATCH (a:Specification {id: $a})
                    MATCH (b:Specification {id: $b})
                    MERGE (a)-[r:EQUIVALENT_TO]-(b)
                    SET r.note = $note
                    """,
                    a=a, b=b, note=note,
                )
                added += 1
            for new, base, note in INTRODUCES:
                session.run(
                    """
                    MATCH (a:Specification {id: $new})
                    MATCH (b:Specification {id: $base})
                    MERGE (a)-[r:INTRODUCES_CONCEPT]->(b)
                    SET r.note = $note
                    """,
                    new=new, base=base, note=note,
                )
                added += 1
            for depender, dependee, note in DEPENDS_ON:
                session.run(
                    """
                    MATCH (a:Specification {id: $dep})
                    MATCH (b:Specification {id: $on})
                    MERGE (a)-[r:DEPENDS_ON]->(b)
                    SET r.note = $note
                    """,
                    dep=depender, on=dependee, note=note,
                )
                added += 1
            print(f"  added {added} edges to graph")
    finally:
        driver.close()
    return 0


if __name__ == "__main__":
    import os
    sys.exit(main())
