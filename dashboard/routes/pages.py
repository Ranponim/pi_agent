"""
Dashboard pages (HTML rendering).
"""
from __future__ import annotations

import os

from fasthtml.common import (
    A, Body, Div, Footer, H1, H2, H3, Header, Li, Main, P, Span, Ul,
)

from dashboard.services import neo4j_client, wiki_client


def _layout(title: str, *content) -> Body:
    return Body(
        Header(
            Div(
                A("3GPP Dashboard", href="/", cls="text-2xl font-bold"),
                Ul(
                    Li(A("Specs", href="/specs")),
                    Li(A("Compare", href="/compare")),
                    Li(A("Concepts", href="/concepts")),
                    Li(A("Diff", href="/concepts-diff", title="LTE vs NR concept diff")),
                    Li(A("Procedures", href="/procedures")),
                    Li(A("Layers", href="/layers")),
                    Li(A("Graph", href="/graph/relationships")),
                    Li(A("Cypher", href="/cypher")),
                    Li(A("Stats", href="/stats")),
                    cls="flex gap-4 text-sm",
                ),
                cls="flex justify-between items-center p-4 border-b bg-white",
            ),
        ),
        Main(*content, cls="p-8 max-w-6xl mx-auto"),
        Footer(
            P(
                Span("3GPP Dashboard · "),
                Span(f"OLLAMA_ENDPOINT: {os.environ.get('OLLAMA_ENDPOINT', 'not set')}", cls="font-mono text-xs"),
            ),
            cls="p-4 text-center text-sm text-gray-500",
        ),
        cls="min-h-screen",
    )


def render_landing() -> Body:
    try:
        stats = neo4j_client.stats()
    except Exception as e:
        stats = {"error": str(e)}
    try:
        specs = neo4j_client.list_specs()
    except Exception as e:
        specs = []
    try:
        log_entries = wiki_client.recent_log_entries(5)
    except Exception:
        log_entries = []
    return _layout(
        "3GPP Dashboard",
        H1("3GPP Knowledge Graph vs LLM Wiki", cls="text-4xl font-bold mb-4"),
        P(
            "Comparison dashboard for 3GPP telecom standards (LTE / 5G NR / SDAP). "
            "Same data, two views: structural (Neo4j) and interpretive (LLM Wiki).",
            cls="mb-8 text-lg",
        ),
        Div(
            Div(
                H2("GraphDB", cls="text-2xl font-semibold mb-2"),
                Div(
                    Span(f"{stats.get('specs', 0)}", cls="text-3xl font-bold text-blue-600"),
                    Span(" specs", cls="ml-1"),
                    cls="mb-2",
                ),
                Div(
                    Span(f"{stats.get('requirements', 0):,}", cls="text-2xl font-bold text-blue-600"),
                    Span(" requirements", cls="ml-1"),
                ),
                Div(
                    Span(f"{stats.get('concepts', 0):,}", cls="text-2xl font-bold text-blue-600"),
                    Span(" concepts", cls="ml-1"),
                ),
                Div(
                    Span(f"{stats.get('sections', 0):,}", cls="text-2xl font-bold text-blue-600"),
                    Span(" sections", cls="ml-1"),
                ),
                cls="stitch-card",
            ),
            Div(
                H2("LLM Wiki", cls="text-2xl font-semibold mb-2"),
                P(f"{len(log_entries)} recent operations in log.md", cls="text-gray-600 mb-2"),
                Ul(*[Li(e.split("\n", 1)[0]) for e in log_entries[:5]], cls="text-sm font-mono"),
                cls="stitch-card",
            ),
            cls="grid grid-cols-2 gap-4 mb-8",
        ),
        Div(
            H2("Ingested specs", cls="text-2xl font-semibold mb-2"),
            Ul(*[Li(A(f"{s['id']} — {s['title']}", href=f"/specs/{s['id']}")) for s in specs]) if specs else P("No specs ingested yet."),
            cls="stitch-card",
        ),
    )
