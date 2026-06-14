"""FastHTML dashboard for 3GPP GraphDB ↔ LLM Wiki comparison.

Stack: FastHTML + HTMX 2.0 + Tailwind + Stitch design tokens.
Architecture: Server-rendered HTML over SSE, with LLM streaming from a separate VM.
"""
import os
import sys
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
from fasthtml.common import (
    fast_app, Body, Button, Div, H1, H2, H3, P, A, Ul, Li, Head, Title,
    Meta, Link, Script, Header, Main, Footer, Style, Span, Pre, Safe,
)
import httpx

PROJECT_ROOT = Path(__file__).parent.parent
load_dotenv(PROJECT_ROOT / ".env")

DASHBOARD_START_TIME = datetime.now()

OLLAMA_ENDPOINT = os.environ.get("OLLAMA_ENDPOINT", "")
NEO4J_URI = os.environ.get("NEO4J_URI", "bolt://127.0.0.1:7687")
NEO4J_USER = os.environ.get("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.environ.get("NEO4J_PASSWORD", "")
DASHBOARD_PORT = int(os.environ.get("DASHBOARD_PORT", "5001"))
DASHBOARD_HOST = os.environ.get("DASHBOARD_HOST", "127.0.0.1")

if not OLLAMA_ENDPOINT or "CHANGE-ME" in OLLAMA_ENDPOINT:
    print("⚠️  WARNING: OLLAMA_ENDPOINT not configured in .env")
if not NEO4J_PASSWORD:
    print("⚠️  WARNING: NEO4J_PASSWORD not set in .env")

HDRS = (
    Meta(charset="utf-8"),
    Meta(name="viewport", content="width=device-width, initial-scale=1"),
    Title("3GPP NEURAL ENGINE"),
    Link(rel="preconnect", href="https://fonts.googleapis.com"),
    Link(rel="preconnect", href="https://fonts.gstatic.com", crossorigin=""),
    Link(rel="stylesheet", href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;700&display=swap"),
    Link(rel="stylesheet", href="https://fonts.googleapis.com/icon?family=Material+Symbols+Outlined"),
    Link(rel="stylesheet", href="/css/tokens.css"),
    Script("""
      window.tailwind = window.tailwind || {};
      window.tailwind.config = {
        theme: {
          extend: {
            colors: {
              surface: 'var(--color-surface)',
              'surface-bright': 'var(--color-surface-bright)',
              'surface-container': 'var(--color-surface-container)',
              'surface-container-high': 'var(--color-surface-container-high)',
              'on-surface': 'var(--color-on-surface)',
              'on-surface-variant': 'var(--color-on-surface-variant)',
              primary: 'var(--color-primary)',
              'on-primary': 'var(--color-on-primary)',
              secondary: 'var(--color-secondary)',
              tertiary: 'var(--color-tertiary)',
              error: 'var(--color-error)',
              outline: 'var(--color-outline)',
              'outline-variant': 'var(--color-outline-variant)',
            },
            fontFamily: {
              display: ['var(--font-display)'],
              body: ['var(--font-body)'],
              mono: ['var(--font-mono)'],
            },
          },
        },
      };
    """),
    Script(src="https://cdn.tailwindcss.com"),
    Script(src="https://unpkg.com/htmx.org@2.0.3"),
    Script(src="https://unpkg.com/htmx-ext-sse@2.2.2"),
    Script(src="/js/stitch-init.js", defer=True),
)

app, rt = fast_app(hdrs=HDRS, static_path=str(PROJECT_ROOT / "dashboard" / "static"))


@rt("/")
def landing():
    """Landing page with graph + wiki stats."""
    from dashboard.routes.pages import render_landing
    return render_landing()


@rt("/specs")
def specs_list():
    """List of all ingested specs."""
    from dashboard.services import neo4j_client
    from dashboard.routes.pages import _layout
    try:
        specs = neo4j_client.list_specs()
    except Exception as e:
        specs = []
    return _layout(
        "Specs",
        H1("Specs", cls="text-3xl font-bold mb-6"),
        (Ul(*[Li(A(f"{s['id']} — {s['title']} (v{s['version']})", href=f"/specs/{s['id']}")) for s in specs], cls="space-y-2") if specs
         else P("No specs ingested. Drop a .docx in raw/ and run ingestion.")),
    )


@rt("/specs/{spec_id}")
def spec_detail(spec_id: str):
    """Spec detail page with sections, requirements, concepts."""
    from dashboard.services import neo4j_client
    from dashboard.routes.pages import _layout
    try:
        spec = neo4j_client.get_spec(spec_id)
        sections = neo4j_client.get_spec_sections(spec_id)
        reqs = neo4j_client.get_spec_requirements(spec_id, limit=20)
        concepts = neo4j_client.get_spec_concepts(spec_id)
    except Exception as e:
        return _layout("Error", H1("Error", cls="text-3xl font-bold"), P(str(e), cls="text-error"))
    if not spec:
        return _layout("Not found", H1(f"Spec {spec_id} not found", cls="text-3xl font-bold"),
                       P("Check the URL or ingest the spec first."))
    return _layout(
        f"Spec {spec_id}",
        H1(f"{spec_id}: {spec['title']}", cls="text-3xl font-bold mb-2"),
        P(f"v{spec['version']} · {spec['section_count']} sections · {spec['concept_count']} concepts",
          cls="text-on-surface-variant mb-6"),
        Div(
            P("JSON API: ", A(f"/api/specs/{spec_id}", href=f"/api/specs/{spec_id}", cls="font-mono text-sm text-primary"),
              cls="text-xs text-on-surface-variant mb-4"),
            H2("Sections", cls="text-xl font-semibold mt-4 mb-2"),
            Ul(*[Li(f"{s['num']} — {s['title']}") for s in sections[:20]], cls="text-sm space-y-1 ml-4"),
            H2("Top requirements", cls="text-xl font-semibold mt-6 mb-2"),
            (Ul(*[Li(
                Span(r["section"] + " · ", cls="font-mono text-xs text-primary"),
                r["text"][:150] + ("..." if len(r["text"]) > 150 else "")
            ) for r in reqs], cls="space-y-1 ml-4 text-sm")) if reqs else P("No requirements.", cls="text-on-surface-variant"),
            H2("Concepts", cls="text-xl font-semibold mt-6 mb-2"),
            (Ul(*[Li(Span(c["name"], cls="font-mono") + (f" — {c['definition'][:100]}" if c.get("definition") else "")) for c in concepts[:30]], cls="text-sm space-y-1 ml-4")) if concepts else P("No concepts.", cls="text-on-surface-variant"),
            cls="space-y-4",
        ),
    )


@rt("/api/specs/{spec_id}")
def spec_detail_json(spec_id: str):
    """Machine-readable spec data as JSON."""
    from dashboard.services import neo4j_client
    try:
        spec = neo4j_client.get_spec(spec_id)
        if not spec:
            return {"error": f"spec {spec_id} not found", "status": 404}
        sections = neo4j_client.get_spec_sections(spec_id)
        reqs = neo4j_client.get_spec_requirements(spec_id, limit=200)
        concepts = neo4j_client.get_spec_concepts(spec_id)
    except Exception as e:
        return {"error": str(e), "status": 500}
    return {
        "spec": spec,
        "sections": sections,
        "requirements": reqs,
        "concepts": concepts,
        "counts": {
            "sections": len(sections),
            "requirements": len(reqs),
            "concepts": len(concepts),
        },
    }


@rt("/concepts")
def concepts_list(q: str = ""):
    """List of all defined concepts, with optional search filter."""
    from dashboard.services import neo4j_client
    from dashboard.routes.pages import _layout
    from fasthtml.common import Form, Input, Button, Ul, Li, A
    try:
        if q:
            concepts = neo4j_client.run_query(
                """
                MATCH (s:Specification)-[:DEFINES]->(c:Concept)
                WHERE toLower(c.name) CONTAINS toLower($q) OR toLower(coalesce(c.definition, '')) CONTAINS toLower($q)
                RETURN DISTINCT c.name AS name,
                       coalesce(c.definition, '') AS definition,
                       collect(DISTINCT s.id) AS defined_in
                ORDER BY c.name
                """,
                {"q": q},
            )
        else:
            concepts = neo4j_client.run_query(
                """
                MATCH (s:Specification)-[:DEFINES]->(c:Concept)
                RETURN DISTINCT c.name AS name,
                       coalesce(c.definition, '') AS definition,
                       collect(DISTINCT s.id) AS defined_in
                ORDER BY c.name
                """
            )
    except Exception as e:
        concepts = []
    items = [
        H1("Concepts", cls="text-3xl font-bold mb-2"),
        P(f"{len(concepts)} concepts" + (f" matching {q!r}" if q else ""), cls="text-on-surface-variant mb-4"),
        Form(
            Input(
                type="text",
                name="q",
                value=q,
                placeholder="Filter concepts (e.g., harq, sdap, ldpc)...",
                cls="w-full p-3 border rounded-lg mb-3",
            ),
            Button("Filter", type="submit", cls="stitch-button"),
            method="get",
            action="/concepts",
        ),
    ]
    if concepts:
        items.append(Ul(
            *[
                Li(
                    A(c["name"], href=f"/concepts/{c['name']}", cls="font-mono text-primary font-semibold"),
                    f" — defined in: {', '.join(c['defined_in'])}" if c.get("defined_in") else "",
                    (P(c["definition"][:120] + ("..." if len(c["definition"]) > 120 else ""), cls="text-sm text-on-surface-variant ml-4") if c.get("definition") else ""),
                    cls="mb-3",
                )
                for c in concepts
            ],
            cls="space-y-2",
        ))
    else:
        items.append(P("No concepts found.", cls="text-on-surface-variant italic"))
    return _layout("Concepts", *items)


@rt("/concepts/{name}")
def concept_detail(name: str):
    """Concept detail page."""
    from dashboard.services import neo4j_client
    from dashboard.routes.pages import _layout
    try:
        c = neo4j_client.find_concept(name)
    except Exception as e:
        return _layout("Error", H1("Error"), P(str(e), cls="text-error"))
    if not c:
        return _layout("Not found", H1(f"Concept '{name}' not found", cls="text-3xl font-bold"))
    return _layout(
        f"Concept: {name}",
        H1(f"Concept: {c['name']}", cls="text-3xl font-bold mb-2"),
        (P(c["definition"], cls="italic mb-4") if c.get("definition") else ""),
        Div(
            P("Defined in specs: " + ", ".join(c.get("defined_in", [])) or "(none)", cls="text-sm"),
            cls="stitch-card",
        ),
    )


@rt("/concepts-diff")
def concepts_diff():
    """LTE-only vs NR-only vs shared concept diff."""
    from dashboard.services import neo4j_client
    from dashboard.routes.pages import _layout
    from fasthtml.common import H1, P, Div, Span, Ul, Li, A
    try:
        lte_only = neo4j_client.run_query(
            """
            MATCH (s:Specification {id: $lte})-[:DEFINES]->(c:Concept)
            WHERE NOT EXISTS {
              MATCH (n:Specification {id: $nr})-[:DEFINES]->(c2:Concept)
              WHERE c2.name = c.name
            }
            RETURN c.name AS name, c.definition AS definition
            ORDER BY c.name
            """,
            {"lte": "36.331", "nr": "38.331"},
        )
        nr_only = neo4j_client.run_query(
            """
            MATCH (s:Specification {id: $nr})-[:DEFINES]->(c:Concept)
            WHERE NOT EXISTS {
              MATCH (n:Specification {id: $lte})-[:DEFINES]->(c2:Concept)
              WHERE c2.name = c.name
            }
            RETURN c.name AS name, c.definition AS definition
            ORDER BY c.name
            """,
            {"lte": "36.331", "nr": "38.331"},
        )
        shared = neo4j_client.run_query(
            """
            MATCH (lte:Specification {id: $lte})-[:DEFINES]->(c:Concept)
            MATCH (nr:Specification {id: $nr})-[:DEFINES]->(c2:Concept)
            WHERE c2.name = c.name
            RETURN c.name AS name
            ORDER BY c.name
            """,
            {"lte": "36.331", "nr": "38.331"},
        )
    except Exception as e:
        return _layout("Error", H1("Error"), P(str(e), cls="text-error"))
    items = [
        H1("Concept Diff: LTE 36.331 vs NR 38.331", cls="text-3xl font-bold mb-2"),
        P(f"Shared: {len(shared)} · LTE-only: {len(lte_only)} · NR-only: {len(nr_only)}", cls="text-on-surface-variant mb-4"),
    ]
    if shared:
        items.append(Div(
            H2("Shared concepts (in both LTE RRC and NR RRC)", cls="text-xl font-semibold mt-4 mb-2"),
            Ul(*[Li(A(c["name"], href=f"/concepts/{c['name']}", cls="font-mono text-primary")) for c in shared],
               cls="ml-4 space-y-1 grid grid-cols-3 gap-2"),
            cls="stitch-card mb-4",
        ))
    if lte_only:
        items.append(Div(
            H2("LTE-only (in 36.331, not in 38.331)", cls="text-xl font-semibold mt-4 mb-2"),
            Ul(*[Li(
                A(c["name"], href=f"/concepts/{c['name']}", cls="font-mono text-primary"),
                f" — {(c.get('definition') or '')[:100]}",
            ) for c in lte_only],
               cls="ml-4 space-y-1"),
            cls="stitch-card mb-4",
        ))
    if nr_only:
        items.append(Div(
            H2("NR-only (in 38.331, not in 36.331)", cls="text-xl font-semibold mt-4 mb-2"),
            Ul(*[Li(
                A(c["name"], href=f"/concepts/{c['name']}", cls="font-mono text-primary"),
                f" — {(c.get('definition') or '')[:100]}",
            ) for c in nr_only],
               cls="ml-4 space-y-1"),
            cls="stitch-card mb-4",
        ))
    return _layout("Concept Diff", *items)


@rt("/concept-coverage")
def concept_coverage():
    """Concept coverage analysis: well-defined vs sparse concepts."""
    from dashboard.services import neo4j_client
    from dashboard.routes.pages import _layout
    from fasthtml.common import H1, H2, P, Div, Span, Ul, Li
    try:
        concepts = neo4j_client.run_query(
            """
            MATCH (c:Concept)
            OPTIONAL MATCH (s:Specification)-[:DEFINES]->(c)
            WITH c, count(DISTINCT s) AS spec_count
            RETURN c.name AS name,
                   c.definition AS definition,
                   spec_count,
                   size(coalesce(c.definition, '')) AS def_length
            ORDER BY spec_count DESC, def_length ASC
            """
        )
    except Exception as e:
        return _layout("Error", H1("Error"), P(str(e), cls="text-error"))

    total = len(concepts)
    well_defined = [c for c in concepts if (c["def_length"] or 0) >= 50]
    sparse = [c for c in concepts if (c["def_length"] or 0) < 50 and c["spec_count"] >= 1]
    shared = [c for c in concepts if c["spec_count"] >= 2]

    items = [
        H1("Concept Coverage", cls="text-3xl font-bold mb-2"),
        P(f"Quality assessment of {total} concepts in the graph.", cls="text-on-surface-variant mb-4"),
        Div(
            H2("Summary", cls="text-xl font-semibold mt-4 mb-2"),
            Ul(
                Li(f"Total concepts: {total}"),
                Li(f"Well-defined (≥50 char definition): {len(well_defined)} ({len(well_defined)*100//max(total,1)}%)"),
                Li(f"Multi-spec concepts (shared by 2+ specs): {len(shared)} ({len(shared)*100//max(total,1)}%)"),
                Li(f"Sparse (definition <50 char but exists): {len(sparse)}"),
            ),
            cls="stitch-card mb-6",
        ),
    ]
    if sparse:
        items.append(H2("Sparse concepts (need better definitions)", cls="text-xl font-semibold mt-4 mb-2"))
        items.append(Ul(*[
            Li(
                A(c["name"], href=f"/concepts/{c['name']}", cls="font-mono text-primary"),
                f" — {c['def_length']} chars, in {c['spec_count']} spec(s)",
                cls="text-sm",
            ) for c in sparse[:20]
        ], cls="ml-4 space-y-1"))
    if shared:
        items.append(H2("Cross-spec concepts (defined in 2+ specs)", cls="text-xl font-semibold mt-4 mb-2"))
        items.append(Ul(*[
            Li(
                A(c["name"], href=f"/concepts/{c['name']}", cls="font-mono text-primary font-semibold"),
                f" — in {c['spec_count']} specs ({c['def_length']} chars)",
                cls="text-sm",
            ) for c in shared
        ], cls="ml-4 space-y-1"))
    return _layout("Coverage", *items)


@rt("/procedures")
def procedures_list():
    """List of all procedures in graph."""
    from dashboard.services import neo4j_client
    from dashboard.routes.pages import _layout
    from fasthtml.common import H1, P, Ul, Li, A
    try:
        procs = neo4j_client.run_query(
            """
            MATCH (p:Procedure)
            OPTIONAL MATCH (s:Specification {id: p.specId})-[:HAS_SECTION]->(sec:Section {num: p.sectionNum})
            RETURN p.id AS id, p.specId AS spec_id, p.sectionNum AS section_num,
                   p.name AS name, p.trigger AS trigger, p.outcome AS outcome,
                   sec.title AS section_title
            ORDER BY p.specId, p.sectionNum
            """
        )
    except Exception as e:
        procs = []
    items = [
        H1("Procedures", cls="text-3xl font-bold mb-2"),
        P(f"{len(procs)} procedures across 19 specs.", cls="text-on-surface-variant mb-4"),
    ]
    if procs:
        items.append(Ul(*[
            Li(
                A(p["id"], href=f"/procedures/{p['id']}", cls="font-mono text-primary font-semibold"),
                f" — {p['name']} (in ",
                A(p["spec_id"], href=f"/specs/{p['spec_id']}", cls="font-mono text-primary"),
                f" §{p['section_num']})",
                (P(f"  Trigger: {p['trigger']}", cls="text-sm text-on-surface-variant ml-4") if p.get("trigger") else ""),
                cls="mb-2",
            )
            for p in procs
        ], cls="space-y-1"))
    else:
        items.append(P("No procedures extracted. Re-run ingestion with procedures in source specs.", cls="text-on-surface-variant italic"))
    return _layout("Procedures", *items)


@rt("/procedures/{proc_id}")
def procedure_detail(proc_id: str):
    """Procedure detail with section + concepts."""
    from dashboard.services import neo4j_client
    from dashboard.routes.pages import _layout
    from fasthtml.common import H1, H2, P, Div, Span, A
    try:
        rows = neo4j_client.run_query(
            """
            MATCH (p:Procedure {id: $id})
            OPTIONAL MATCH (p)-[:HAS_STEP]->(r:Requirement)
            OPTIONAL MATCH (s:Specification {id: p.specId})-[:HAS_SECTION]->(sec:Section {num: p.sectionNum})
            OPTIONAL MATCH (s)-[:DEFINES]->(c:Concept)
            WHERE sec.num STARTS WITH split(p.sectionNum, '.')[0]
            RETURN p.id AS id, p.specId AS spec_id, p.sectionNum AS section_num,
                   p.name AS name, p.trigger AS trigger, p.outcome AS outcome,
                   sec.title AS section_title,
                   collect(DISTINCT r.text) AS requirements,
                   collect(DISTINCT c.name) AS concepts
            """,
            {"id": proc_id},
        )
    except Exception as e:
        return _layout("Error", H1("Error"), P(str(e), cls="text-error"))
    if not rows:
        return _layout("Not found", H1(f"Procedure {proc_id} not found", cls="text-3xl font-bold"))
    p = rows[0]
    items = [
        H1(f"Procedure: {p['name']}", cls="text-3xl font-bold mb-2"),
        P(f"id: {p['id']} · ", A(p['spec_id'], href=f"/specs/{p['spec_id']}", cls="font-mono text-primary"),
          f" §{p['section_num']}", cls="text-on-surface-variant mb-4"),
    ]
    if p.get("trigger"):
        items.append(Div(
            H2("Trigger", cls="text-lg font-semibold mt-4 mb-1"),
            P(p["trigger"], cls="text-on-surface"),
            cls="stitch-card mb-4",
        ))
    if p.get("outcome"):
        items.append(Div(
            H2("Outcome", cls="text-lg font-semibold mt-4 mb-1"),
            P(p["outcome"], cls="text-on-surface"),
            cls="stitch-card mb-4",
        ))
    if p.get("section_title"):
        items.append(Div(
            H2("Defined in section", cls="text-lg font-semibold mt-4 mb-1"),
            P(f"{p['spec_id']} §{p['section_num']}: {p['section_title']}", cls="text-sm text-on-surface"),
            cls="stitch-card mb-4",
        ))
    if p.get("requirements"):
        items.append(H2("Related requirements", cls="text-lg font-semibold mt-4 mb-2"))
        for req in [r for r in p["requirements"] if r][:5]:
            items.append(P(req[:200] + ("..." if len(req) > 200 else ""), cls="text-sm ml-4 mb-1"))
    if p.get("concepts"):
        items.append(H2("Related concepts", cls="text-lg font-semibold mt-4 mb-2"))
        concept_links = ", ".join(
            f'<a href="/concepts/{c}" class="font-mono text-primary">{c}</a>'
            for c in p["concepts"][:10]
        )
        items.append(P(Safe(concept_links), cls="text-sm ml-4"))
    return _layout(f"Procedure: {p['name']}", *items)

@rt("/compare")
def compare_get(q: str = ""):
    """Compare view (centerpiece) — same question, both backends."""
    from dashboard.routes.compare import render_compare
    return render_compare(q)


@rt("/graph/impact/{req_id}")
def impact(req_id: str):
    """Impact analysis for a specific requirement."""
    from dashboard.services import neo4j_client
    from dashboard.routes.pages import _layout
    from fasthtml.common import H1, H2, P, Div, Span, Script
    import json as _json
    try:
        result = neo4j_client.impact_analysis(req_id, depth=3)
    except Exception as e:
        return _layout("Error", H1("Error"), P(str(e), cls="text-error"))
    if not result.get("found"):
        return _layout("Not found", H1(f"Requirement {req_id} not found", cls="text-3xl font-bold"))
    nodes = [{"id": req_id, "label": req_id, "type": "requirement"}]
    edges = []
    for d in result.get("downstream", []):
        nodes.append({"id": d, "label": d, "type": "requirement"})
        edges.append({"id": f"{req_id}->{d}", "source": req_id, "target": d, "label": "DEPENDS_ON"})
    for u in result.get("upstream", []):
        nodes.append({"id": u, "label": u, "type": "requirement"})
        edges.append({"id": f"{u}->{req_id}", "source": u, "target": req_id, "label": "DEPENDS_ON"})
    graph_data = _json.dumps({"nodes": nodes, "edges": edges})
    items = [
        H1(f"Impact: {req_id}", cls="text-3xl font-bold mb-2"),
        P(result["text"], cls="italic mb-4"),
        P(f"Blast radius: {result['blast_radius']} requirements", cls="text-lg font-semibold mb-2"),
        P(f"Graph: {len(nodes)} nodes, {len(edges)} edges", id="cy-stats", cls="text-sm text-on-surface-variant mb-4"),
        Div(id="cy", cls="graph-container", style="height:500px;"),
        Div(id="node-info", cls="mt-4 stitch-card text-sm"),
        Script(f"window.IMPACT_DATA = {graph_data};"),
        Script(src="https://unpkg.com/cytoscape@3.30.4/dist/cytoscape.min.js"),
        Script(src="/js/cytoscape-init.js"),
    ]
    return _layout("Impact", *items)


@rt("/graph/relationships")
def graph_relationships():
    """Spec evolution graph: SUPERSEDES, EQUIVALENT_TO, DEPENDS_ON between specs."""
    from dashboard.services import neo4j_client
    from dashboard.routes.pages import _layout
    from fasthtml.common import H1, P, Div, Span, Script
    import json as _json
    try:
        edges = neo4j_client.run_query(
            """
            MATCH (a:Specification)-[r:SUPERSEDES|EQUIVALENT_TO|DEPENDS_ON|INTRODUCES_CONCEPT]->(b:Specification)
            RETURN a.id AS source, b.id AS target, type(r) AS rel, r.note AS note
            ORDER BY type(r), a.id
            """
        )
    except Exception as e:
        return _layout("Error", H1("Error"), P(str(e), cls="text-error"))

    nodes_set: set[str] = set()
    nodes = []
    for e in edges:
        for s in (e["source"], e["target"]):
            if s not in nodes_set:
                nodes_set.add(s)
                nodes.append({"id": s, "label": s, "type": "spec"})
    graph_edges = [
        {
            "id": f"{e['source']}-{e['rel']}-{e['target']}",
            "source": e["source"],
            "target": e["target"],
            "label": e["rel"],
        }
        for e in edges
    ]
    graph_data = _json.dumps({"nodes": nodes, "edges": graph_edges})

    items = [
        H1("Spec Relationships Graph", cls="text-3xl font-bold mb-2"),
        P("How 3GPP specs relate to each other: SUPERSEDES, EQUIVALENT_TO, DEPENDS_ON, INTRODUCES_CONCEPT.", cls="text-on-surface-variant mb-4"),
        P(f"Graph: {len(nodes)} specs, {len(graph_edges)} relationships", id="cy-stats", cls="text-sm text-on-surface-variant mb-4"),
        Div(
            H2("Edges", cls="text-xl font-semibold mt-6 mb-2"),
            *[
                Div(
                    Span(e["source"], cls="font-mono text-sm text-primary"),
                    Span(f" → {e['rel']} → ", cls="text-on-surface-variant"),
                    Span(e["target"], cls="font-mono text-sm text-primary"),
                    (P(f"  {e['note']}", cls="text-xs text-on-surface-variant ml-2") if e.get("note") else ""),
                    cls="ml-2 mb-1",
                )
                for e in edges
            ],
        ),
        H2("Visualization", cls="text-xl font-semibold mt-6 mb-2"),
        Div(id="cy", cls="graph-container", style="height:600px;"),
        Script(f"window.IMPACT_DATA = {graph_data};"),
        Script(src="https://unpkg.com/cytoscape@3.30.4/dist/cytoscape.min.js"),
        Script(src="/js/cytoscape-init.js"),
    ]
    return _layout("Relationships", *items)


@rt("/graph/spec/{spec_id}")
def graph_spec(spec_id: str):
    """Show incoming/outgoing edges for a specific spec."""
    from dashboard.services import neo4j_client
    from dashboard.routes.pages import _layout
    from fasthtml.common import H1, P, Div, Span, Script
    import json as _json
    try:
        spec = neo4j_client.get_spec(spec_id)
        if not spec:
            return _layout("Not found", H1(f"Spec {spec_id} not found", cls="text-3xl font-bold"))
        incoming = neo4j_client.run_query(
            """
            MATCH (other:Specification)-[r:SUPERSEDES|EQUIVALENT_TO|DEPENDS_ON|INTRODUCES_CONCEPT]->(s:Specification {id: $id})
            RETURN other.id AS source, type(r) AS rel, r.note AS note
            ORDER BY type(r), other.id
            """,
            {"id": spec_id},
        )
        outgoing = neo4j_client.run_query(
            """
            MATCH (s:Specification {id: $id})-[r:SUPERSEDES|EQUIVALENT_TO|DEPENDS_ON|INTRODUCES_CONCEPT]->(other:Specification)
            RETURN other.id AS target, type(r) AS rel, r.note AS note
            ORDER BY type(r), other.id
            """,
            {"id": spec_id},
        )
    except Exception as e:
        return _layout("Error", H1("Error"), P(str(e), cls="text-error"))

    nodes = [{"id": spec_id, "label": spec_id, "type": "spec"}]
    edges = []
    for e in incoming:
        if e["source"] not in [n["id"] for n in nodes]:
            nodes.append({"id": e["source"], "label": e["source"], "type": "spec"})
        edges.append({"source": e["source"], "target": spec_id, "label": e["rel"]})
    for e in outgoing:
        if e["target"] not in [n["id"] for n in nodes]:
            nodes.append({"id": e["target"], "label": e["target"], "type": "spec"})
        edges.append({"source": spec_id, "target": e["target"], "label": e["rel"]})
    graph_data = _json.dumps({"nodes": nodes, "edges": edges})

    items = [
        H1(f"Spec: {spec_id}", cls="text-3xl font-bold mb-2"),
        P(f"{spec['title']} · v{spec['version']}", cls="text-on-surface-variant mb-4"),
        P(f"Graph: {len(nodes)} specs, {len(edges)} relationships", cls="text-sm text-on-surface-variant mb-4"),
        Div(
            H2("Incoming edges", cls="text-xl font-semibold mt-4 mb-2"),
            *[
                Div(
                    Span(e["source"], cls="font-mono text-sm text-primary"),
                    Span(f" → {e['rel']} → ", cls="text-on-surface-variant"),
                    Span(spec_id, cls="font-mono text-sm font-semibold"),
                    (P(f"  {e['note']}", cls="text-xs text-on-surface-variant ml-2") if e.get("note") else ""),
                    cls="ml-2 mb-1",
                ) for e in incoming
            ] if incoming else [P("No incoming edges.", cls="text-on-surface-variant italic")],
            cls="stitch-card mb-4",
        ),
        Div(
            H2("Outgoing edges", cls="text-xl font-semibold mt-4 mb-2"),
            *[
                Div(
                    Span(spec_id, cls="font-mono text-sm font-semibold"),
                    Span(f" → {e['rel']} → ", cls="text-on-surface-variant"),
                    Span(e["target"], cls="font-mono text-sm text-primary"),
                    (P(f"  {e['note']}", cls="text-xs text-on-surface-variant ml-2") if e.get("note") else ""),
                    cls="ml-2 mb-1",
                ) for e in outgoing
            ] if outgoing else [P("No outgoing edges.", cls="text-on-surface-variant italic")],
            cls="stitch-card mb-4",
        ),
        H2("Visualization", cls="text-xl font-semibold mt-4 mb-2"),
        Div(id="cy", cls="graph-container", style="height:400px;"),
        Script(f"window.IMPACT_DATA = {graph_data};"),
        Script(src="https://unpkg.com/cytoscape@3.30.4/dist/cytoscape.min.js"),
        Script(src="/js/cytoscape-init.js"),
    ]
    return _layout(f"Spec {spec_id}", *items)
    """Spec evolution graph: SUPERSEDES, EQUIVALENT_TO, DEPENDS_ON between specs."""
    from dashboard.services import neo4j_client
    from dashboard.routes.pages import _layout
    from fasthtml.common import H1, P, Div, Span, Script
    import json as _json
    try:
        edges = neo4j_client.run_query(
            """
            MATCH (a:Specification)-[r:SUPERSEDES|EQUIVALENT_TO|DEPENDS_ON|INTRODUCES_CONCEPT]->(b:Specification)
            RETURN a.id AS source, b.id AS target, type(r) AS rel, r.note AS note
            ORDER BY type(r), a.id
            """
        )
    except Exception as e:
        return _layout("Error", H1("Error"), P(str(e), cls="text-error"))

    nodes_set: set[str] = set()
    nodes = []
    for e in edges:
        for s in (e["source"], e["target"]):
            if s not in nodes_set:
                nodes_set.add(s)
                nodes.append({"id": s, "label": s, "type": "spec"})
    graph_edges = [
        {
            "id": f"{e['source']}-{e['rel']}-{e['target']}",
            "source": e["source"],
            "target": e["target"],
            "label": e["rel"],
        }
        for e in edges
    ]
    graph_data = _json.dumps({"nodes": nodes, "edges": graph_edges})

    items = [
        H1("Spec Relationships Graph", cls="text-3xl font-bold mb-2"),
        P("How 3GPP specs relate to each other: SUPERSEDES, EQUIVALENT_TO, DEPENDS_ON, INTRODUCES_CONCEPT.", cls="text-on-surface-variant mb-4"),
        P(f"Graph: {len(nodes)} specs, {len(graph_edges)} relationships", id="cy-stats", cls="text-sm text-on-surface-variant mb-4"),
        Div(
            H2("Edges", cls="text-xl font-semibold mt-6 mb-2"),
            *[
                Div(
                    Span(e["source"], cls="font-mono text-sm text-primary"),
                    Span(f" → {e['rel']} → ", cls="text-on-surface-variant"),
                    Span(e["target"], cls="font-mono text-sm text-primary"),
                    (P(f"  {e['note']}", cls="text-xs text-on-surface-variant ml-2") if e.get("note") else ""),
                    cls="ml-2 mb-1",
                )
                for e in edges
            ],
        ),
        H2("Visualization", cls="text-xl font-semibold mt-6 mb-2"),
        Div(id="cy", cls="graph-container", style="height:600px;"),
        Script(f"window.IMPACT_DATA = {graph_data};"),
        Script(src="https://unpkg.com/cytoscape@3.30.4/dist/cytoscape.min.js"),
        Script(src="/js/cytoscape-init.js"),
    ]
    return _layout("Relationships", *items)


@rt("/compare/specs")
def compare_specs_table():
    """Side-by-side spec table: LTE (36.x) vs NR (38.x) per layer."""
    from dashboard.services import neo4j_client
    from dashboard.routes.pages import _layout
    from fasthtml.common import H1, P, Div, Table, Tr, Th, Td
    LAYER_PAIRS = [
        ("Overall", "36.300", "38.300"),
        ("PHY channels", "36.211", "38.211"),
        ("Multiplexing", "36.212", "38.212"),
        ("PHY procedures", "36.213", "38.213"),
        ("Measurements", "36.214", "38.214"),
        ("MAC", "36.321", "38.321"),
        ("RLC", "36.322", "38.322"),
        ("PDCP", "36.323", "38.323"),
        ("RRC", "36.331", "38.331"),
    ]
    try:
        stats = {}
        for lte, nr in [(p[1], p[2]) for p in LAYER_PAIRS]:
            for spec_id in (lte, nr):
                if spec_id not in stats:
                    row = neo4j_client.run_query(
                        """
                        OPTIONAL MATCH (s:Specification {id: $id})-[:HAS_SECTION*]->(sec:Section)
                        WITH s, count(DISTINCT sec) AS sections
                        OPTIONAL MATCH (s)-[:HAS_SECTION*]->()-[:CONTAINS]->(r:Requirement)
                        WITH s, sections, count(DISTINCT r) AS reqs
                        OPTIONAL MATCH (p:Procedure {specId: $id})
                        WITH s, sections, reqs, count(DISTINCT p) AS procs
                        OPTIONAL MATCH (s)-[:DEFINES]->(c:Concept)
                        RETURN sections, reqs, procs, count(DISTINCT c) AS concepts
                        """,
                        {"id": spec_id},
                    )
                    stats[spec_id] = (row[0] if row else {"sections": 0, "reqs": 0, "procs": 0, "concepts": 0})
    except Exception as e:
        return _layout("Error", H1("Error"), P(str(e), cls="text-error"))
    rows = []
    for layer, lte, nr in LAYER_PAIRS:
        l = stats.get(lte, {"sections": 0, "reqs": 0, "procs": 0, "concepts": 0})
        n = stats.get(nr, {"sections": 0, "reqs": 0, "procs": 0, "concepts": 0})
        rows.append((layer, lte, nr, l, n))
    table_rows = [
        Tr(
            Th("Layer"), Th("LTE spec"), Th("LTE stats"),
            Th("NR spec"), Th("NR stats"),
            cls="bg-surface-container",
        )
    ]
    for layer, lte, nr, l, n in rows:
        l_stats = f"{l['sections']}s · {l['reqs']}r · {l['procs']}p · {l['concepts']}c"
        n_stats = f"{n['sections']}s · {n['reqs']}r · {n['procs']}p · {n['concepts']}c"
        table_rows.append(Tr(
            Td(layer, cls="font-semibold"),
            Td(A(lte, href=f"/specs/{lte}", cls="font-mono text-primary")),
            Td(l_stats, cls="text-sm text-on-surface"),
            Td(A(nr, href=f"/specs/{nr}", cls="font-mono text-primary")),
            Td(n_stats, cls="text-sm text-on-surface"),
        ))
    return _layout(
        "LTE vs NR",
        H1("LTE vs NR Spec Comparison", cls="text-3xl font-bold mb-2"),
        P("Side-by-side counts per layer. Each cell shows sections (s), requirements (r), procedures (p), concepts (c).", cls="text-on-surface-variant mb-4"),
        P("Click a spec ID to see its detail page.", cls="text-sm text-on-surface-variant mb-4"),
        Div(
            Table(*table_rows, cls="w-full border-collapse"),
            cls="stitch-card overflow-x-auto",
        ),
    )


@rt("/layers")
def layers():
    """Layer summary: PHY/MAC/RLC/PDCP/SDAP/RRC across LTE and NR."""
    from dashboard.services import neo4j_client
    from dashboard.routes.pages import _layout
    from fasthtml.common import H1, P, Div, Span, A
    LAYERS = [
        ("PHY channels", "36.211", "38.211"),
        ("Multiplexing", "36.212", "38.212"),
        ("PHY procedures", "36.213", "38.213"),
        ("Measurements", "36.214", "38.214"),
        ("MAC", "36.321", "38.321"),
        ("RLC", "36.322", "38.322"),
        ("PDCP", "36.323", "38.323"),
        ("RRC", "36.331", "38.331"),
    ]
    rows = []
    for layer, lte, nr in LAYERS:
        try:
            stats = neo4j_client.run_query(
                """
                OPTIONAL MATCH (s:Specification {id: $id})-[:HAS_SECTION*]->(sec:Section)
                WITH s, count(DISTINCT sec) AS sections
                OPTIONAL MATCH (s)-[:HAS_SECTION*]->()-[:CONTAINS]->(r:Requirement)
                WITH s, sections, count(DISTINCT r) AS reqs
                OPTIONAL MATCH (s)-[:DEFINES]->(c:Concept)
                RETURN sections, reqs, count(DISTINCT c) AS concepts
                """,
                {"id": lte},
            )
            lte_stats = stats[0] if stats else {"sections": 0, "reqs": 0, "concepts": 0}
            stats = neo4j_client.run_query(
                """
                OPTIONAL MATCH (s:Specification {id: $id})-[:HAS_SECTION*]->(sec:Section)
                WITH s, count(DISTINCT sec) AS sections
                OPTIONAL MATCH (s)-[:HAS_SECTION*]->()-[:CONTAINS]->(r:Requirement)
                WITH s, sections, count(DISTINCT r) AS reqs
                OPTIONAL MATCH (s)-[:DEFINES]->(c:Concept)
                RETURN sections, reqs, count(DISTINCT c) AS concepts
                """,
                {"id": nr},
            )
            nr_stats = stats[0] if stats else {"sections": 0, "reqs": 0, "concepts": 0}
            rows.append((layer, lte, nr, lte_stats, nr_stats))
        except Exception:
            rows.append((layer, lte, nr, {"sections": 0, "reqs": 0, "concepts": 0}, {"sections": 0, "reqs": 0, "concepts": 0}))
    items = [
        H1("Layer Summary", cls="text-3xl font-bold mb-2"),
        P("Each 3GPP layer has a pair of specs (LTE / NR). Click to drill in.", cls="text-on-surface-variant mb-4"),
    ]
    cards = []
    for layer, lte, nr, l, n in rows:
        cards.append(Div(
            H2(layer, cls="text-xl font-semibold mb-2"),
            Div(
                Span("LTE: ", cls="text-sm text-on-surface-variant"),
                A(lte, href=f"/specs/{lte}", cls="font-mono text-primary font-semibold"),
                Span(f"  ({l['sections']}s · {l['reqs']}r · {l['concepts']}c)", cls="text-sm text-on-surface-variant"),
                cls="mb-1",
            ),
            Div(
                Span("NR: ", cls="text-sm text-on-surface-variant"),
                A(nr, href=f"/specs/{nr}", cls="font-mono text-primary font-semibold"),
                Span(f"  ({n['sections']}s · {n['reqs']}r · {n['concepts']}c)", cls="text-sm text-on-surface-variant"),
                cls="mb-1",
            ),
            cls="stitch-card mb-4 p-4",
        ))
    items.extend(cards)
    return _layout("Layers", *items)


@rt("/cypher")
def cypher_library():
    """Cypher query library viewer — display all 20 demo queries."""
    from dashboard.routes.pages import _layout
    from fasthtml.common import H1, H2, P, Pre, Div, Span
    cypher_path = PROJECT_ROOT / "ingestion" / "cypher" / "99_queries.cypher"
    if not cypher_path.is_file():
        return _layout("Not found", H1("99_queries.cypher not found", cls="text-3xl font-bold"))
    text = cypher_path.read_text(encoding="utf-8")
    queries = []
    current = []
    for line in text.split("\n"):
        if line.startswith("// ───"):
            if current:
                queries.append("\n".join(current).strip())
                current = []
            current.append(line)
        elif current:
            current.append(line)
    if current:
        queries.append("\n".join(current).strip())
    items = [
        H1("Cypher Query Library", cls="text-3xl font-bold mb-2"),
        P(f"{len(queries)} demo queries in ingestion/cypher/99_queries.cypher — copy-pasteable into Neo4j Browser.", cls="text-on-surface-variant mb-4"),
    ]
    for i, q in enumerate(queries, 1):
        title_line = next((l for l in q.split("\n") if l.startswith("// ─")), q.split("\n")[0])
        title = title_line.lstrip("// ─").strip().rstrip("─").strip()
        body = "\n".join(l for l in q.split("\n") if not l.startswith("//"))
        items.append(Div(
            H2(f"{i}. {title}", cls="text-lg font-semibold mt-6 mb-2"),
            Pre(body.strip(), cls="stitch-card text-xs overflow-x-auto font-mono p-4"),
            cls="mb-4",
        ))
    return _layout("Cypher Library", *items)


@rt("/release-notes")
def release_notes():
    """Document the v0 → v12 journey."""
    from dashboard.routes.pages import _layout
    from fasthtml.common import H1, H2, P, Div, Ul, Li, Pre
    versions = [
        ("v0 (2026-06-14 09:30)", "Initial scaffolding", "Created project structure, docker-compose, dashboard skeleton, pi-agent, scripts"),
        ("v1", "Plan v3 + Momus review", "Added 4 fixes: NODE KEY→UNIQUE, graph model, LLM pinning, validation tests"),
        ("v2", "Phase 0-5 code complete", "12 routes 200, all modules importable, Neo4j + Ollama verified"),
        ("v3 (v0.1 of dev)", "5 synthetic Tier 1 specs", "Generated fixtures, parsed, ingested, wiki pages, all tests pass"),
        ("v4", "Real LLM streaming", "qwen2.5:7b pulled, /api/chat fix, end-to-end SSE verified"),
        ("v5", "19 specs + Tier 2", "PHY 8, MAC 2, RLC 2, PDCP 2 — 178 sections, 95 reqs, 367 edges"),
        ("v6", "5 new endpoints", "/concept-coverage, /api/specs/{id}, /api/wiki/search, /health detail, /metrics"),
        ("v7", "Cross-spec + graph + metrics", "/compare/specs, /graph/spec/{id}, /graph/relationships, /metrics, /api/openapi.json, GitHub Actions"),
        ("v8", "Procedures + diff", "/procedures, /procedures/{id}, /concepts-diff, /api/concepts, /stats"),
        ("v9", "Layers + Cypher viewer", "/layers, /cypher (20-query library), /api/procedures, /api/concepts-diff"),
        ("v10", "Wiki viewer", "/wiki/{path:path} renders MD as HTML, /api/specs, /api/concepts"),
        ("v11", "Wiki index + polish", "/wiki/index (navigator, auto-stub filter), /api/wiki/file, /api/wiki/stream tuned"),
        ("v12 (current)", "Production-shape", "OpenAPI v12 (17 paths), /sitemap (XML) + /sitemap-html (visual), /robots, /api/edges.json, /api/summary, /health uptime, /metrics v12, version consistency v12 across all endpoints, 40 routes + 1 static (41 total), 4 deployment scripts (check_ollama, download_3gpp_specs, real_data_setup, run_dev), handoff.md v12, architecture.md (183 lines), scripts/ci.sh 49 paths aligned, README v12"),
    ]
    items = [
        H1("Release Notes", cls="text-3xl font-bold mb-4"),
        P("From v0 (scaffolding) to v12 (production-shape) — 1 day of development.", cls="text-on-surface-variant mb-6"),
        Div(
            *[
                Div(
                    H2(f"{ver} — {title}", cls="text-lg font-semibold mt-4 mb-1"),
                    P(detail, cls="text-sm text-on-surface ml-2"),
                    cls="mb-3 border-l-4 border-blue-200 pl-3",
                )
                for ver, title, detail in versions
            ],
        ),
    ]
    return _layout("Release Notes", *items)


@rt("/api/summary")
def api_summary():
    """Single JSON with everything: graph counts + wiki stats + all routes."""
    from dashboard.services import neo4j_client, wiki_client
    from dashboard.services.wiki_client import WIKI_ROOT
    from starlette.responses import JSONResponse
    try:
        graph = neo4j_client.stats()
    except Exception:
        graph = {}
    try:
        wiki_pages = sum(1 for p in WIKI_ROOT.rglob("*.md") if p.name not in {"index.md", "log.md", "AGENTS.md", ".lint-report.md"} and "auto-generated stub" not in p.read_text(errors="ignore").lower())
    except Exception:
        wiki_pages = 0
    uptime_seconds = (datetime.now() - DASHBOARD_START_TIME).total_seconds()
    return JSONResponse({
        "version": "v12",
        "generated": datetime.now().isoformat(),
        "uptime_seconds": int(uptime_seconds),
        "uptime_human": f"{int(uptime_seconds // 3600)}h {int((uptime_seconds % 3600) // 60)}m {int(uptime_seconds % 60)}s",
        "graph": graph,
        "wiki_pages": wiki_pages,
        "ollama_endpoint": OLLAMA_ENDPOINT,
        "neo4j_uri": NEO4J_URI,
        "endpoints": [
            {"path": "/", "method": "GET", "purpose": "Landing"},
            {"path": "/specs", "method": "GET", "purpose": "List specs"},
            {"path": "/compare", "method": "GET", "purpose": "Centerpiece: same question, both backends"},
            {"path": "/concepts", "method": "GET", "purpose": "List concepts"},
            {"path": "/procedures", "method": "GET", "purpose": "List procedures"},
            {"path": "/graph/relationships", "method": "GET", "purpose": "Spec evolution graph"},
            {"path": "/cypher", "method": "GET", "purpose": "20-query demo library"},
            {"path": "/release-notes", "method": "GET", "purpose": "v0 → v12 journey"},
            {"path": "/api/openapi.json", "method": "GET", "purpose": "OpenAPI 3.0 spec"},
            {"path": "/metrics", "method": "GET", "purpose": "Prometheus metrics"},
            {"path": "/health", "method": "GET", "purpose": "Health probe"},
        ],
    })


@rt("/sitemap")
def sitemap_xml():
    """XML sitemap for SEO."""
    from starlette.responses import Response
    base = "http://127.0.0.1:5001"
    paths = ["/", "/specs", "/compare", "/concepts", "/concepts-diff", "/procedures", "/procedures/PROC-38.331-5", "/layers", "/cypher", "/concept-coverage", "/release-notes", "/stats", "/health", "/api/openapi.json"]
    paths += [f"/specs/{s}" for s in ["36.300", "36.211", "36.212", "36.213", "36.214", "36.321", "36.322", "36.323", "36.331", "37.324", "38.300", "38.211", "38.212", "38.213", "38.214", "38.321", "38.322", "38.323", "38.331"]]
    paths += ["/graph/relationships", "/graph/spec/38.331", "/graph/spec/37.324", "/graph/impact/REQ-38.331-5.3.5-001"]
    paths += ["/concepts/harq", "/concepts/sdap", "/concepts/ofdm", "/concepts/ldpc"]
    body = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    for p in paths:
        body += f"  <url><loc>{base}{p}</loc></url>\n"
    body += "</urlset>\n"
    return Response(body, media_type="application/xml")


@rt("/sitemap-html")
def sitemap_html():
    """Visual sitemap (HTML for humans)."""
    from dashboard.routes.pages import _layout
    from fasthtml.common import H1, P, Div, Span, Ul, Li, A
    sections = [
        ("Main", ["/", "/specs", "/compare", "/concepts", "/procedures", "/layers"]),
        ("Compare & diff", ["/compare", "/compare/specs", "/concepts-diff"]),
        ("Graph", ["/graph/relationships", "/graph/spec/38.331", "/graph/impact/REQ-38.331-5.3.5-001"]),
        ("Wiki", ["/wiki/index", "/wiki/specs/38.331", "/wiki/concepts/harq"]),
        ("Tools", ["/cypher", "/concept-coverage", "/release-notes", "/stats", "/health", "/metrics"]),
        ("API", ["/api/openapi.json", "/api/summary", "/api/graph.json", "/api/specs", "/api/concepts", "/api/procedures", "/api/concepts-diff", "/api/wiki/search?q=harq"]),
        ("SEO", ["/sitemap", "/robots"]),
    ]
    items = [
        H1("Sitemap (HTML)", cls="text-3xl font-bold mb-2"),
        P("Visual sitemap of all 48+ routes on the dashboard. For machine-readable version, see ", A("/sitemap", href="/sitemap", cls="text-primary"), ".", cls="text-on-surface-variant mb-4"),
    ]
    for section_name, paths in sections:
        items.append(Div(
            H2(section_name, cls="text-xl font-semibold mt-4 mb-2"),
            Ul(*[Li(A(p, href=p, cls="font-mono text-sm text-primary")) for p in paths], cls="ml-4 space-y-1 grid grid-cols-3 gap-1"),
            cls="stitch-card mb-4 p-4",
        ))
    return _layout("Sitemap", *items)


@rt("/robots")
def robots_txt():
    """Robots.txt — allow all crawlers, point to sitemap."""
    from starlette.responses import PlainTextResponse
    return PlainTextResponse("User-agent: *\nAllow: /\nSitemap: /sitemap\n")


@rt("/health")
def health():
    """Detailed health probe: Neo4j + Ollama + dashboard uptime."""
    from dashboard.services import neo4j_client
    from starlette.responses import JSONResponse
    checks = {
        "dashboard": "ok",
        "ollama_endpoint": OLLAMA_ENDPOINT or "not configured",
        "uptime_seconds": int((datetime.now() - DASHBOARD_START_TIME).total_seconds()),
    }
    try:
        d = neo4j_client.get_driver()
        with d.session() as s:
            s.run("RETURN 1")
        checks["neo4j"] = "ok"
    except Exception as e:
        checks["neo4j"] = f"error: {e}"
    try:
        if OLLAMA_ENDPOINT:
            r = httpx.get(f"{OLLAMA_ENDPOINT.rstrip('/')}/api/tags", timeout=5.0)
            if r.status_code == 200:
                tags = r.json().get("models", [])
                checks["ollama"] = f"ok ({len(tags)} model(s))"
            else:
                checks["ollama"] = f"http {r.status_code}"
        else:
            checks["ollama"] = "not configured"
    except Exception as e:
        checks["ollama"] = f"unreachable: {type(e).__name__}"
    overall = "ok" if checks.get("neo4j") == "ok" else "degraded"
    return JSONResponse({"status": overall, **checks})


@rt("/metrics")
def metrics():
    """Prometheus-style metrics endpoint for monitoring."""
    from starlette.responses import PlainTextResponse
    from dashboard.services import neo4j_client
    try:
        stats = neo4j_client.stats()
        neo4j_ok = 1
    except Exception:
        stats = {}
        neo4j_ok = 0
    try:
        if OLLAMA_ENDPOINT:
            r = httpx.get(f"{OLLAMA_ENDPOINT.rstrip('/')}/api/tags", timeout=5.0)
            ollama_models = len(r.json().get("models", [])) if r.status_code == 200 else 0
        else:
            ollama_models = 0
    except Exception:
        ollama_models = 0
    body = (
        "# HELP 3gpp_dashboard_info Static info about the dashboard\n"
        "# TYPE 3gpp_dashboard_info gauge\n"
        f'3gpp_dashboard_info{{version="v12"}} 1\n'
        "# HELP 3gpp_neo4j_up 1 if Neo4j reachable, 0 otherwise\n"
        "# TYPE 3gpp_neo4j_up gauge\n"
        f"3gpp_neo4j_up {neo4j_ok}\n"
        "# HELP 3gpp_neo4j_specs Total specs in graph\n"
        "# TYPE 3gpp_neo4j_specs gauge\n"
        f"3gpp_neo4j_specs {stats.get('specs', 0)}\n"
        "# HELP 3gpp_neo4j_sections Total sections in graph\n"
        "# TYPE 3gpp_neo4j_sections gauge\n"
        f"3gpp_neo4j_sections {stats.get('sections', 0)}\n"
        "# HELP 3gpp_neo4j_requirements Total requirements in graph\n"
        "# TYPE 3gpp_neo4j_requirements gauge\n"
        f"3gpp_neo4j_requirements {stats.get('requirements', 0)}\n"
        "# HELP 3gpp_neo4j_concepts Total concepts in graph\n"
        "# TYPE 3gpp_neo4j_concepts gauge\n"
        f"3gpp_neo4j_concepts {stats.get('concepts', 0)}\n"
        "# HELP 3gpp_neo4j_procedures Total procedures in graph\n"
        "# TYPE 3gpp_neo4j_procedures gauge\n"
        f"3gpp_neo4j_procedures {stats.get('procedures', 0)}\n"
        "# HELP 3gpp_neo4j_crossrefs Total cross-references in graph\n"
        "# TYPE 3gpp_neo4j_crossrefs gauge\n"
        f"3gpp_neo4j_crossrefs {stats.get('crossrefs', 0)}\n"
        "# HELP 3gpp_ollama_models Number of LLM models available on endpoint\n"
        "# TYPE 3gpp_ollama_models gauge\n"
        f"3gpp_ollama_models {ollama_models}\n"
    )
    return PlainTextResponse(body, media_type="text/plain; version=0.0.4")


@rt("/log")
def log_view():
    """Display the LLM Wiki log.md."""
    from dashboard.services import wiki_client
    from dashboard.routes.pages import _layout
    from fasthtml.common import H1, Pre
    text = wiki_client.read_log()
    return _layout(
        "Wiki Log",
        H1("Wiki Log", cls="text-3xl font-bold mb-4"),
        Pre(text or "(empty)", cls="stitch-card text-xs whitespace-pre-wrap font-mono"),
    )


@rt("/api/wiki/stream")
def wiki_stream(q: str = ""):
    """SSE endpoint for streaming the LLM Wiki answer."""
    from starlette.responses import StreamingResponse
    from dashboard.routes.api import stream_wiki_answer
    if not q:
        return {"error": "missing q parameter"}
    return StreamingResponse(
        stream_wiki_answer(q),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@rt("/api/graph.json")
def graph_json():
    """Full graph as D3.js / vis.js / cytoscape-compatible JSON.
    Includes specs + concepts + procedures + all 367 edges."""
    from dashboard.services import neo4j_client
    try:
        nodes = neo4j_client.run_query(
            """
            MATCH (n)
            RETURN id(n) AS id, labels(n)[0] AS label,
                   CASE
                     WHEN n:Specification THEN n.id
                     WHEN n:Section THEN '§' + n.num
                     WHEN n:Concept THEN n.name
                     WHEN n:Requirement THEN n.id
                     WHEN n:Procedure THEN n.id
                     ELSE toString(id(n))
                   END AS display
            """
        )
        edges = neo4j_client.run_query(
            """
            MATCH (a)-[r]->(b)
            RETURN id(a) AS source, id(b) AS target, type(r) AS rel
            """
        )
    except Exception as e:
        return {"error": str(e), "nodes": [], "edges": []}
    return {
        "format": "d3",
        "node_count": len(nodes),
        "edge_count": len(edges),
        "nodes": [
            {"id": str(n["id"]), "label": n["display"], "type": n["label"]}
            for n in nodes
        ],
        "edges": [
            {"source": str(e["source"]), "target": str(e["target"]), "rel": e["rel"]}
            for e in edges
        ],
    }


@rt("/api/edges.json")
def edges_json():
    """Edge-only export, lighter than graph.json. Useful for graph analytics without nodes."""
    from dashboard.services import neo4j_client
    try:
        rows = neo4j_client.run_query(
            """
            MATCH (a)-[r]->(b)
            RETURN type(r) AS rel,
                   labels(a)[0] AS source_type,
                   labels(b)[0] AS target_type,
                   count(*) AS count
            ORDER BY rel, source_type, target_type
            """
        )
    except Exception as e:
        return {"error": str(e), "edges": []}
    return {
        "format": "edge-summary",
        "total_types": len(rows),
        "edges": [
            {"rel": r["rel"], "from": r["source_type"], "to": r["target_type"], "count": r["count"]}
            for r in rows
        ],
    }


@rt("/api/specs")
def specs_json(series: str = ""):
    """List all specs in JSON. Optional ?series=36|38 filter."""
    from dashboard.services import neo4j_client
    try:
        if series:
            specs = neo4j_client.run_query(
                """
                MATCH (s:Specification)
                WHERE s.id STARTS WITH $series
                RETURN s.id AS id, s.version AS version, s.title AS title, s.release AS release
                ORDER BY s.id
                """,
                {"series": series},
            )
        else:
            specs = neo4j_client.run_query(
                """
                MATCH (s:Specification)
                RETURN s.id AS id, s.version AS version, s.title AS title, s.release AS release
                ORDER BY s.id
                """
            )
    except Exception as e:
        return {"error": str(e), "count": 0, "specs": []}
    return {"count": len(specs), "specs": specs}


@rt("/api/concepts")
def concepts_json(limit: int = 100):
    """List all concepts in JSON."""
    from dashboard.services import neo4j_client
    try:
        concepts = neo4j_client.run_query(
            """
            MATCH (c:Concept)
            OPTIONAL MATCH (s:Specification)-[:DEFINES]->(c)
            WITH c, collect(DISTINCT s.id) AS defined_in
            RETURN c.name AS name,
                   c.definition AS definition,
                   defined_in
            ORDER BY c.name
            LIMIT $limit
            """,
            {"limit": limit},
        )
    except Exception as e:
        return {"error": str(e), "count": 0, "concepts": []}
    return {"count": len(concepts), "concepts": concepts}


@rt("/api/procedures")
def procedures_json(spec: str = ""):
    """Machine-readable list of all procedures, optionally filtered by spec."""
    from dashboard.services import neo4j_client
    try:
        if spec:
            procs = neo4j_client.run_query(
                """
                MATCH (p:Procedure {specId: $spec})
                RETURN p.id AS id, p.specId AS spec_id, p.sectionNum AS section_num,
                       p.name AS name
                ORDER BY p.sectionNum
                """,
                {"spec": spec},
            )
        else:
            procs = neo4j_client.run_query(
                """
                MATCH (p:Procedure)
                RETURN p.id AS id, p.specId AS spec_id, p.sectionNum AS section_num,
                       p.name AS name
                ORDER BY p.specId, p.sectionNum
                """
            )
    except Exception as e:
        return {"error": str(e), "count": 0, "procedures": []}
    return {"count": len(procs), "procedures": procs}


@rt("/api/procedures/{proc_id}")
def procedure_json(proc_id: str):
    """Machine-readable procedure detail."""
    from dashboard.services import neo4j_client
    try:
        rows = neo4j_client.run_query(
            """
            MATCH (p:Procedure {id: $id})
            OPTIONAL MATCH (p)-[:HAS_STEP]->(r:Requirement)
            OPTIONAL MATCH (s:Specification {id: p.specId})-[:HAS_SECTION]->(sec:Section {num: p.sectionNum})
            RETURN p.id AS id, p.specId AS spec_id, p.sectionNum AS section_num,
                   p.name AS name, p.trigger AS trigger, p.outcome AS outcome,
                   sec.title AS section_title,
                   collect(DISTINCT r.text) AS requirements
            """,
            {"id": proc_id},
        )
        if not rows:
            return {"error": f"procedure {proc_id} not found", "status": 404}
    except Exception as e:
        return {"error": str(e), "status": 500}
    return rows[0]


@rt("/wiki/index")
def wiki_index():
    """Wiki navigator: list all wiki pages grouped by subdir."""
    from dashboard.services import wiki_client
    from dashboard.routes.pages import _layout
    from fasthtml.common import H1, P, Div, Span, Ul, Li, A
    from collections import defaultdict
    grouped: dict[str, list[WikiPage]] = defaultdict(list)
    for sub in ["specs", "concepts", "procedures", "layers", "interfaces", "messages", "requirements", "overview", "comparisons"]:
        pages = wiki_client.list_pages(sub)
        pages = [p for p in pages if "auto-generated stub" not in p.body.lower() and p.frontmatter.get("sources_processed", "0") != "0"]
        grouped[sub] = pages
    items = [
        H1("Wiki Navigator", cls="text-3xl font-bold mb-2"),
        P(f"{sum(len(p) for p in grouped.values())} wiki pages across {len(grouped)} categories.", cls="text-on-surface-variant mb-4"),
    ]
    for sub, pages in grouped.items():
        if not pages:
            continue
        items.append(Div(
            H2(f"{sub.title()} ({len(pages)})", cls="text-xl font-semibold mt-4 mb-2"),
            Ul(*[
                Li(
                    A(p.title or p.path.stem, href=f"/wiki/{sub}/{p.path.stem}", cls="text-primary font-mono"),
                    Span(f"  — {p.frontmatter.get('type', '?')}", cls="text-xs text-on-surface-variant"),
                    cls="text-sm",
                ) for p in sorted(pages, key=lambda x: x.path.stem)
            ], cls="ml-4 space-y-1 grid grid-cols-2 gap-1"),
            cls="stitch-card mb-4 p-4",
        ))
    return _layout("Wiki Navigator", *items)


def simple_markdown_to_html(md: str) -> str:
    """Minimal markdown → HTML for wiki display.
    Handles: frontmatter (stripped), headings, bold/italic, code, lists, links, wikilinks."""
    import re
    import html
    if md.startswith("---"):
        end = md.find("---", 3)
        if end > 0:
            md = md[end + 3:].lstrip("\n")
    out = []
    in_code = False
    in_list = False
    for line in md.split("\n"):
        if line.startswith("```"):
            if in_code:
                out.append("</code></pre>")
                in_code = False
            else:
                out.append("<pre class=\"bg-surface-container p-3 rounded overflow-x-auto\"><code>")
                in_code = True
            continue
        if in_code:
            out.append(html.escape(line))
            continue
        m = re.match(r"^(#{1,6})\s+(.+)$", line)
        if m:
            level = len(m.group(1))
            text = m.group(2).strip()
            out.append(f"<h{level} class=\"text-{3 if level==1 else 2 if level==2 else 'xl' if level==3 else 'lg'} font-semibold mt-6 mb-2\">{text}</h{level}>")
            continue
        if re.match(r"^[-*+]\s+", line):
            if not in_list:
                out.append("<ul class=\"list-disc ml-6 my-2\">")
                in_list = True
            content = re.sub(r"^[-*+]\s+", "", line)
            content = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", content)
            content = re.sub(r"\*(.+?)\*", r"<em>\1</em>", content)
            content = re.sub(r"`([^`]+)`", r"<code class=\"bg-surface-container px-1 rounded\">\1</code>", content)
            out.append(f"<li>{content}</li>")
            continue
        else:
            if in_list:
                out.append("</ul>")
                in_list = False
        if line.strip() == "":
            out.append("")
            continue
        text = line
        text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
        text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
        text = re.sub(r"`([^`]+)`", r"<code class=\"bg-surface-container px-1 rounded\">\1</code>", text)
        text = re.sub(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]",
                     lambda m: f'<a href="/wiki/{m.group(1).replace(":", "/") if "/" not in m.group(1) else m.group(1)}" class="text-primary underline">{m.group(2) or m.group(1)}</a>',
                     text)
        text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2" class="text-primary underline">\1</a>', text)
        out.append(f"<p class=\"my-2\">{text}</p>")
    if in_list:
        out.append("</ul>")
    if in_code:
        out.append("</code></pre>")
    return "\n".join(out)


@rt("/wiki/{path:path}")
def wiki_view(path: str):
    """Render a wiki MD file as HTML."""
    from dashboard.services import wiki_client
    from dashboard.routes.pages import _layout
    from fasthtml.common import H1, P, Div, Pre
    from pathlib import Path as _P
    wiki_root = _P(__file__).parent.parent / "llm-wiki"
    target = wiki_root / path
    if not target.is_file() and (wiki_root / f"{path}.md").is_file():
        target = wiki_root / f"{path}.md"
    if not target.is_file() or not str(target.resolve()).startswith(str(wiki_root.resolve())):
        return _layout("Not found", H1(f"Wiki page '{path}' not found", cls="text-3xl font-bold"))
    md = target.read_text(encoding="utf-8")
    body_html = simple_markdown_to_html(md)
    page = wiki_client.read_page(target)
    title = page.title if page else path
    fm = page.frontmatter if page else {}
    items = [
        H1(title, cls="text-3xl font-bold mb-2"),
        P(f"Path: llm-wiki/{path} · Source: ", A("raw", href=f"/api/wiki/file?path={target.relative_to(wiki_root)}", cls="font-mono text-primary text-sm"),
          cls="text-sm text-on-surface-variant mb-4"),
    ]
    if fm:
        items.append(Div(
            *[
                P(f"  • {k}: ", Safe(f'<code class="bg-surface-container px-1 rounded">{v}</code>'),
                  cls="text-sm text-on-surface-variant")
                for k, v in fm.items()
            ],
            cls="stitch-card mb-4 p-3",
        ))
    items.append(Div(Safe(body_html), cls="stitch-card p-6 prose max-w-none"))
    return _layout(title, *items)


@rt("/api/wiki/file")
def wiki_file(path: str = ""):
    """Raw wiki file as plain text (for download/view-source)."""
    from starlette.responses import PlainTextResponse
    from pathlib import Path as _P
    wiki_root = _P(__file__).parent.parent / "llm-wiki"
    target = wiki_root / path
    if not target.is_file() and (wiki_root / f"{path}.md").is_file():
        target = wiki_root / f"{path}.md"
    if not target.is_file() or not str(target.resolve()).startswith(str(wiki_root.resolve())):
        return PlainTextResponse("not found", status_code=404)
    return PlainTextResponse(target.read_text(encoding="utf-8"))


@rt("/api/wiki/search")
def wiki_search(q: str = "", limit: int = 10):
    """Full-text search across wiki pages, returns ranked results."""
    from dashboard.services import wiki_client
    if not q:
        return {"error": "missing q parameter", "results": []}
    pages = wiki_client.search_text(q, limit=limit)
    results = [
        {
            "path": str(p.path.relative_to(wiki_client.WIKI_ROOT)),
            "title": p.title,
            "excerpt": p.body_excerpt(200),
            "wikilinks": p.wikilinks[:5],
        }
        for p in pages
    ]
    return {"query": q, "count": len(results), "results": results}


@rt("/api/concepts/{name}")
def concept_detail_json(name: str):
    """Machine-readable concept data as JSON."""
    from dashboard.services import neo4j_client
    try:
        c = neo4j_client.find_concept(name)
        if not c:
            return {"error": f"concept {name} not found", "status": 404}
    except Exception as e:
        return {"error": str(e), "status": 500}
    return {
        "name": c.get("name"),
        "definition": c.get("definition"),
        "defined_in": c.get("defined_in", []),
    }


@rt("/api/concepts-diff")
def concepts_diff_json(lte: str = "36.331", nr: str = "38.331"):
    """JSON concept diff between two specs (default: 36.331 vs 38.331)."""
    from dashboard.services import neo4j_client
    try:
        lte_only = neo4j_client.run_query(
            """
            MATCH (s:Specification {id: $lte})-[:DEFINES]->(c:Concept)
            WHERE NOT EXISTS {
              MATCH (n:Specification {id: $nr})-[:DEFINES]->(c2:Concept)
              WHERE c2.name = c.name
            }
            RETURN c.name AS name
            ORDER BY c.name
            """,
            {"lte": lte, "nr": nr},
        )
        nr_only = neo4j_client.run_query(
            """
            MATCH (s:Specification {id: $nr})-[:DEFINES]->(c:Concept)
            WHERE NOT EXISTS {
              MATCH (n:Specification {id: $lte})-[:DEFINES]->(c2:Concept)
              WHERE c2.name = c.name
            }
            RETURN c.name AS name
            ORDER BY c.name
            """,
            {"lte": lte, "nr": nr},
        )
        shared = neo4j_client.run_query(
            """
            MATCH (lte:Specification {id: $lte})-[:DEFINES]->(c:Concept)
            MATCH (nr:Specification {id: $nr})-[:DEFINES]->(c2:Concept)
            WHERE c2.name = c.name
            RETURN c.name AS name
            ORDER BY c.name
            """,
            {"lte": lte, "nr": nr},
        )
    except Exception as e:
        return {"error": str(e)}
    return {
        "lte": lte,
        "nr": nr,
        "shared_count": len(shared),
        "lte_only_count": len(lte_only),
        "nr_only_count": len(nr_only),
        "shared": [c["name"] for c in shared],
        "lte_only": [c["name"] for c in lte_only],
        "nr_only": [c["name"] for c in nr_only],
    }


@rt("/stats")
def stats():
    """Summary stats: graph counts + recent wiki operations + uptime."""
    from dashboard.services import neo4j_client, wiki_client
    from starlette.responses import JSONResponse
    try:
        graph_stats = neo4j_client.stats()
    except Exception:
        graph_stats = {}
    try:
        recent = wiki_client.recent_log_entries(5)
    except Exception:
        recent = []
    return JSONResponse({
        "graph": graph_stats,
        "wiki_recent_operations": [
            e.split("\n", 1)[0] for e in recent
        ],
    })


@rt("/api/openapi.json")
def openapi_spec():
    """OpenAPI 3.0 specification for the JSON API."""
    from pathlib import Path as _P
    from starlette.responses import JSONResponse
    spec_path = PROJECT_ROOT / "docs" / "api.json"
    if spec_path.is_file():
        return JSONResponse(__import__("json").loads(spec_path.read_text(encoding="utf-8")))
    return {"error": "spec not found"}


if __name__ == "__main__":
    import uvicorn
    print(f"🚀 Dashboard: http://{DASHBOARD_HOST}:{DASHBOARD_PORT}")
    print(f"   OLLAMA_ENDPOINT: {OLLAMA_ENDPOINT or '⚠️ not set'}")
    print(f"   NEO4J_URI: {NEO4J_URI}")
    uvicorn.run(
        "dashboard.main:app",
        host=DASHBOARD_HOST,
        port=DASHBOARD_PORT,
        reload=True,
        reload_dirs=[str(PROJECT_ROOT)],
    )


@rt("/api/deploy")
def deploy_page():
    """DEPLOY NEW NODE confirmation page."""
    from dashboard.routes.pages import _layout
    return _layout(
        "Deploy",
        Div(
            Span("DEPLOY", cls="label-caps text-primary"),
            H1("Deploy New Node", cls="text-display-md font-display font-semibold text-on-surface mt-2"),
            P(
                "Run the full ingestion pipeline. This will re-process all .docx files in ",
                Span("raw/{36,37,38}-series/", cls="font-mono text-sm text-primary"),
                " into Neo4j and the LLM wiki.",
                cls="text-on-surface-variant mt-3 max-w-2xl",
            ),
            cls="mb-6",
        ),
        Div(
            H3("Steps performed", cls="font-display text-lg font-semibold text-on-surface mb-3"),
            Ul(
                Li(Span("convert_3gpp.py", cls="font-mono text-sm text-primary"), " — .docx → .md (pandoc)"),
                Li(Span("parse_spec.py", cls="font-mono text-sm text-primary"), " — .md → structured JSON"),
                Li(Span("ingest_graphdb.py", cls="font-mono text-sm text-primary"), " — JSON → Neo4j"),
                Li(Span("ingest_wiki.py", cls="font-mono text-sm text-primary"), " — JSON + LLM → llm-wiki/"),
                cls="flex flex-col gap-2 text-on-surface",
            ),
            Div(
                Span("Estimated time: 5-30 minutes (LLM-bound)", cls="font-mono text-xs text-on-surface-variant"),
                cls="mt-4 pt-3 border-t border-outline-variant",
            ),
            cls="glass-card p-6 mb-6",
        ),
        Div(
            Div(
                A("CANCEL", href="/", cls="stitch-button stitch-button-ghost"),
                Button(
                    Span("DEPLOY", cls="font-mono text-xs font-semibold tracking-wider"),
                    type="button",
                    onclick="startDeploy()",
                    cls="stitch-button stitch-button-primary",
                ),
                cls="flex gap-3",
            ),
            Div(
                Span("DEPLOY OUTPUT", cls="label-caps text-on-surface-variant"),
                Div(
                    id="deploy-output",
                    cls="mt-2 p-4 bg-black/60 rounded-lg font-mono text-xs text-on-surface min-h-[200px] max-h-96 overflow-y-auto",
                ),
                cls="mt-6",
            ),
        ),
    )


@rt("/api/deploy/run", methods=["POST"])
async def deploy_run():
    """SSE stream of real_data_setup.sh output."""
    import asyncio
    from starlette.responses import StreamingResponse
    script = PROJECT_ROOT / "scripts" / "real_data_setup.sh"
    if not script.is_file():
        return {"error": f"{script} not found"}

    async def stream():
        try:
            proc = await asyncio.create_subprocess_exec(
                "bash", str(script),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                cwd=str(PROJECT_ROOT),
            )
            yield f"event: deploy-start\ndata: <div class='text-primary font-mono text-xs'>[deploy] started PID {proc.pid}</div>\n\n"
            async for line in proc.stdout:
                chunk = line.decode("utf-8", errors="replace").rstrip()
                safe = chunk.replace("<", "&lt;").replace(">", "&gt;")
                color = "text-on-surface-variant"
                if "✅" in chunk or "OK" in chunk:
                    color = "text-tertiary"
                elif "❌" in chunk or "ERR" in chunk:
                    color = "text-error"
                elif "⚠️" in chunk or "WARN" in chunk:
                    color = "text-secondary"
                elif "[" in chunk:
                    color = "text-primary"
                yield f"event: message\ndata: <div class='{color} font-mono text-xs'>{safe}</div>\n\n"
            rc = await proc.wait()
            yield f"event: deploy-end\ndata: <div class='text-on-surface font-mono text-xs font-semibold'>[deploy] exit code: {rc}</div>\n\n"
        except Exception as e:
            yield f"event: error\ndata: <div class='text-error font-mono text-xs'>[deploy-error] {e}</div>\n\n"

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
