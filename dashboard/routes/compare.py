"""
Compare view (centerpiece) — same question, both backends.
"""
from __future__ import annotations

from fasthtml.common import Div, H1, H2, P, Form, Input, Button, Span, Article

from dashboard.services import neo4j_client, wiki_client
from dashboard.routes.pages import _layout


def render_compare(question: str = "") -> str:
    """Return the compare page HTML. The streaming LLM happens via /api/wiki/stream."""
    return str(_layout(
        "Compare",
        H1("Compare: GraphDB ↔ LLM Wiki", cls="text-3xl font-bold mb-4"),
        P("Ask a question; the left side queries Neo4j, the right side streams from the LLM Wiki.", cls="mb-6 text-on-surface"),
        Form(
            Input(
                type="text",
                name="q",
                value=question,
                placeholder="e.g., What is HARQ and how does it differ between LTE and 5G NR?",
                cls="w-full p-3 border rounded-lg mb-3",
                autofocus=True,
            ),
            Button("Compare", type="submit", cls="stitch-button"),
            method="get",
            action="/compare",
        ),
        _compare_grid(question) if question else _compare_grid(""),
    ))


def _compare_grid(question: str) -> Div:
    """Two columns: left = GraphDB, right = LLM Wiki (HTMX SSE)."""
    return Div(
        Div(
            H2("GraphDB", cls="text-2xl font-semibold mb-3"),
            Div(
                _graphdb_view(question),
                id="graphdb-result",
                cls="stitch-card min-h-96",
            ),
            cls="",
        ),
        Div(
            H2("LLM Wiki", cls="text-2xl font-semibold mb-3"),
            Div(
                _llm_wiki_view(question),
                id="llm-result",
                cls="stitch-card min-h-96",
            ),
            cls="",
        ),
        cls="compare-grid mt-8",
    )


def _graphdb_view(question: str) -> str:
    if not question:
        return P("Type a question and click Compare.", cls="text-on-surface-variant italic")
    q_l = question.lower()
    if "harq" in q_l:
        return _render_harq_graphdb()
    if "specifies" in q_l or "specify" in q_l or "what does" in q_l:
        return _render_section_specifies_graphdb(question)
    if "depend" in q_l or "impact" in q_l:
        return _render_impact_graphdb(question)
    return _render_search_graphdb(question)


def _render_harq_graphdb() -> str:
    rows = neo4j_client.run_query(
        """
        MATCH (c:Concept)
        WHERE toLower(c.name) CONTAINS 'harq'
        OPTIONAL MATCH (s:Specification)-[:DEFINES]->(c)
        RETURN c.name AS name, c.definition AS definition,
               collect(DISTINCT s.id) AS defined_in
        ORDER BY c.name
        """
    )
    if not rows:
        return P("No HARQ-related concepts found in the graph yet.", cls="text-on-surface-variant")
    items = []
    for r in rows:
        items.append(P(
            Span(r["name"], cls="font-mono font-bold"),
            Span(" — defined in: " + ", ".join(r["defined_in"]) if r["defined_in"] else " (no specs)", cls="text-on-surface-variant"),
        ))
        if r["definition"]:
            items.append(P(r["definition"], cls="text-sm italic ml-4"))
    return Div(*items)


def _render_section_specifies_graphdb(question: str) -> str:
    import re
    m = re.search(r"(\d{2}\.\d{3})[^\d]*([\d\.]+)", question)
    if not m:
        return _render_search_graphdb(question)
    spec_id, section_num = m.group(1), m.group(2)
    rows = neo4j_client.run_query(
        """
        MATCH (s:Specification {id: $spec})-[:HAS_SECTION*]->(sec:Section {num: $num})
        OPTIONAL MATCH (sec)-[:CONTAINS]->(r:Requirement)
        OPTIONAL MATCH (s)-[:DEFINES]->(c:Concept)
        WHERE (sec)-[:CONTAINS]->(:Requirement) OR (sec)-[:HAS_CHILD*]->(:Section)
        RETURN sec.title AS title,
               collect(DISTINCT r.text) AS requirements,
               count(DISTINCT c) AS concept_count
        """,
        {"spec": spec_id, "num": section_num},
    )
    if not rows:
        return P(f"Section {spec_id} §{section_num} not found in graph.", cls="text-on-surface-variant")
    row = rows[0]
    items = [H3(f"{spec_id} §{section_num}: {row['title']}", cls="text-lg font-semibold mb-2")]
    items.append(P(f"{len([t for t in row['requirements'] if t])} requirements in this section:", cls="text-sm text-on-surface-variant"))
    for txt in [t for t in row["requirements"] if t][:10]:
        items.append(P(t, cls="text-sm ml-4"))
    if row["concept_count"]:
        items.append(P(f"{row['concept_count']} concepts touch this section.", cls="text-sm text-on-surface-variant mt-2"))
    return Div(*items)


def _render_impact_graphdb(question: str) -> str:
    import re
    m = re.search(r"REQ-(\d{2}\.\d{3}-\d+(?:\.\d+)*-\d+)", question)
    if not m:
        return _render_search_graphdb(question)
    req_id = f"REQ-{m.group(1)}"
    result = neo4j_client.impact_analysis(req_id)
    if not result.get("found"):
        return P(f"Requirement {req_id} not found in graph.", cls="text-on-surface-variant")
    items = [
        H3(f"Impact analysis: {req_id}", cls="text-lg font-semibold"),
        P(result["text"], cls="text-sm italic mb-3"),
        P(f"Blast radius: {result['blast_radius']}", cls="font-bold mb-2"),
    ]
    if result["downstream"]:
        items.append(P(f"Downstream ({len(result['downstream'])}):", cls="text-sm font-semibold mt-2"))
        for d in result["downstream"][:10]:
            items.append(P(f"  → {d}", cls="text-xs ml-4 font-mono"))
    if result["upstream"]:
        items.append(P(f"Upstream ({len(result['upstream'])}):", cls="text-sm font-semibold mt-2"))
        for u in result["upstream"][:10]:
            items.append(P(f"  ← {u}", cls="text-xs ml-4 font-mono"))
    return Div(*items)


def _render_search_graphdb(question: str) -> str:
    rows = neo4j_client.search_requirement_text(question, limit=10)
    if not rows:
        return P("No matching requirements found.", cls="text-on-surface-variant")
    items = [P(f"{len(rows)} matching requirements:", cls="text-sm text-on-surface-variant mb-2")]
    for r in rows:
        items.append(Div(
            Span(f"{r['spec_id']} §{r['section']}", cls="font-mono text-xs text-primary"),
            P(r["text"][:200] + ("..." if len(r["text"]) > 200 else ""), cls="text-sm"),
            cls="border-l-4 border-blue-200 pl-3 mb-2",
        ))
    return Div(*items)


def _llm_wiki_view(question: str) -> str:
    if not question:
        return P("Type a question and click Compare.", cls="text-on-surface-variant italic")
    return Div(
        Div(
            hx_get=f"/api/wiki/stream?q={question}",
            hx_trigger="load",
            hx_ext="sse",
            sse_close="done",
            hx_swap="innerHTML",
            cls="llm-stream",
        ),
        cls="",
    )
