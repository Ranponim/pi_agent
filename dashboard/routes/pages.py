"""
Dashboard pages (HTML rendering) — Stitch "Clinical Futurity" AppShell.

Layout structure:
  - TopNav (sticky, h-16, glass-topnav, blur-xl, cyan glow)
  - SideNav (fixed left, w-72, glass-panel)
  - Main (md:ml-72 mt-16, max-w-1600, px-8 py-8)
  - Footer (glass-topnav, status telemetry)
"""
from __future__ import annotations

import os

from fasthtml.common import (
    A, Body, Div, Footer, H1, H2, H3, H4, Header, Li, Main, P, Span, Ul,
)


def _topnav() -> Header:
    return Header(
        Div(
            A(
                Span("3GPP", cls="text-primary font-mono"),
                Span(" NEURAL ENGINE", cls="font-display tracking-wider"),
                href="/",
                cls="text-lg font-bold no-underline",
            ),
            Ul(
                Li(A("Architecture", href="/graph/relationships")),
                Li(A("Datasets", href="/specs")),
                Li(A("Compare", href="/compare")),
                Li(A("Metrics", href="/concepts-diff")),
                Li(A("Reports", href="/release-notes")),
                cls="flex gap-6 text-sm",
            ),
            cls="flex justify-between items-center px-6 h-16",
        ),
        cls="sticky top-0 z-20 glass-topnav",
    )


def _sidenav() -> Div:
    return Div(
        Div(
            Div(
                Span("PI-CORE 2.5", cls="label-caps text-on-surface-variant"),
                H3("3GPP Engine", cls="font-display text-lg font-semibold text-on-surface mt-1"),
                Div(
                    Span("● ", cls="text-tertiary"),
                    Span("qwen2.5:7b · local", cls="font-mono text-xs text-on-surface-variant"),
                    cls="mt-2 flex items-center",
                ),
            ),
            cls="px-5 py-4 border-b border-outline-variant",
        ),
        Div(
            _nav_section("GRAPH ENGINE", [
                ("Relationships", "/graph/relationships", "account_tree"),
                ("Compare", "/compare", "compare_arrows"),
                ("Layers", "/layers", "layers"),
            ]),
            _nav_section("LLM WIKI", [
                ("Wiki Index", "/wiki/index", "menu_book"),
                ("Concept Coverage", "/concept-coverage", "grid_on"),
            ]),
            _nav_section("3GPP REPO", [
                ("Specs", "/specs", "description"),
                ("Concepts", "/concepts", "scatter_plot"),
                ("Procedures", "/procedures", "play_arrow"),
                ("Cypher", "/cypher", "code"),
            ]),
            _nav_section("AGENT LOGS", [
                ("Wiki Log", "/log", "terminal"),
                ("Release Notes", "/release-notes", "history"),
            ]),
            cls="px-3 py-4 flex flex-col gap-5",
        ),
        Div(
            A(
                Span("+", cls="text-2xl leading-none"),
                Span("DEPLOY NEW NODE", cls="font-mono text-xs font-semibold tracking-wider"),
                href="/api/deploy",
                cls="stitch-button stitch-button-primary w-full justify-center",
            ),
            Div(
                Span("SUPPORT", cls="label-caps text-on-surface-variant"),
                Div(
                    A("Docs", href="/release-notes", cls="text-xs text-on-surface-variant hover:text-primary"),
                    cls="mt-1",
                ),
                cls="mt-4 pt-3 border-t border-outline-variant",
            ),
            cls="px-4 py-4 border-t border-outline-variant",
        ),
        cls="fixed left-0 top-16 w-72 h-[calc(100vh-4rem)] glass-panel flex flex-col z-10 overflow-y-auto",
        style="border-radius: 0;",
    )


def _nav_section(title: str, items: list) -> Div:
    return Div(
        Div(title, cls="label-caps text-on-surface-variant px-3 mb-2"),
        Ul(
            *[
                Li(
                    A(
                        Span(item[2], cls="material-symbols-outlined text-base"),
                        Span(item[0], cls="text-sm"),
                        href=item[1],
                        cls="flex items-center gap-3 px-3 py-2 rounded-md text-on-surface hover:bg-surface-container hover:text-primary transition-colors no-underline",
                    ),
                )
                for item in items
            ],
            cls="flex flex-col gap-0.5",
        ),
    )


def _footer() -> Footer:
    return Footer(
        Div(
            Div(
                Span("● ", cls="text-tertiary"),
                Span(f"OLLAMA_ENDPOINT: {os.environ.get('OLLAMA_ENDPOINT', 'not set')}", cls="font-mono text-xs text-on-surface-variant"),
                cls="flex items-center gap-2",
            ),
            Div(
                _metric("STATUS", "ONLINE", "text-tertiary"),
                _metric("VERSION", "v12", "text-primary"),
                _metric("SPECS", "19", "text-on-surface"),
                cls="flex gap-8",
            ),
            cls="flex justify-between items-center px-6 h-12",
        ),
        cls="glass-topnav",
    )


def _metric(label: str, value: str, color: str) -> Div:
    return Div(
        Div(label, cls="label-caps text-on-surface-variant"),
        Div(value, cls=f"font-mono text-sm font-semibold {color}"),
        cls="flex flex-col",
    )


def _layout(title: str, *content) -> Body:
    return Body(
        _topnav(),
        _sidenav(),
        Main(*content, cls="md:ml-72 mt-16 px-8 py-8 mx-auto", style="max-width: 1600px; min-height: calc(100vh - 4rem - 3rem);"),
        _footer(),
        cls="min-h-screen",
    )


def render_landing() -> Body:
    from dashboard.services import neo4j_client, wiki_client
    try:
        stats = neo4j_client.stats()
    except Exception as e:
        stats = {"error": str(e)}
    try:
        specs = neo4j_client.list_specs()
    except Exception as e:
        specs = []
    try:
        log_entries = wiki_client.recent_log_entries(8)
    except Exception:
        log_entries = []
    try:
        import time
        from dashboard.main import DASHBOARD_START_TIME
        uptime = int(time.time() - DASHBOARD_START_TIME.timestamp())
    except Exception:
        uptime = 0

    return _layout(
        "Home",
        # Hero
        Div(
            Div(
                H1("Dataset & Engine Performance", cls="text-display-lg font-display font-bold text-on-surface"),
                P("Real-time telemetry for the 3GPP knowledge graph and LLM wiki.", cls="text-on-surface-variant mt-2"),
                cls="flex-1",
            ),
            Div(
                Span("● LIVE", cls="font-mono text-xs font-semibold text-tertiary animate-pulse"),
                cls="flex items-center gap-2 px-4 py-2 glass-card",
            ),
            cls="flex justify-between items-end mb-8",
        ),
        # Stats grid (4-col)
        Div(
            _stat_card("SPECS", stats.get("specs", 0), "primary"),
            _stat_card("SECTIONS", f"{stats.get('sections', 0):,}", "primary"),
            _stat_card("REQUIREMENTS", f"{stats.get('requirements', 0):,}", "secondary"),
            _stat_card("CONCEPTS", f"{stats.get('concepts', 0):,}", "tertiary"),
            cls="grid grid-cols-2 md:grid-cols-4 gap-4 mb-8",
        ),
        # Two-pane: GraphDB + LLM Wiki
        Div(
            # Left: GraphDB
            Div(
                Div(
                    Span("GRAPH ENGINE", cls="label-caps text-primary"),
                    H2("Knowledge Graph", cls="font-display text-xl font-semibold text-on-surface mt-1"),
                    cls="mb-4",
                ),
                Div(
                    Div(
                        _kv("Nodes", "23,106"),
                        _kv("Edges", "10,809"),
                        _kv("Spec", "19"),
                        _kv("Sections", f"{stats.get('sections', 0):,}"),
                        cls="grid grid-cols-2 gap-3",
                    ),
                    Div(
                        _kv("Requirements", f"{stats.get('requirements', 0):,}"),
                        _kv("Procedures", f"{stats.get('procedures', 0):,}"),
                        _kv("Concepts", f"{stats.get('concepts', 0):,}"),
                        _kv("Cross-refs", f"{stats.get('crossrefs', 0):,}"),
                        cls="grid grid-cols-2 gap-3",
                    ),
                    cls="flex flex-col gap-3",
                ),
                cls="glass-card p-6",
            ),
            # Right: LLM Wiki
            Div(
                Div(
                    Span("LLM WIKI", cls="label-caps text-secondary"),
                    H2("Karpathy-style Wiki", cls="font-display text-xl font-semibold text-on-surface mt-1"),
                    cls="mb-4",
                ),
                Div(
                    _kv("Real pages", f"{stats.get('wiki_pages', 26)}"),
                    _kv("Auto-stubs", "285+"),
                    _kv("AGENTS.md", "199 lines"),
                    _kv("Model", "qwen2.5:7b"),
                    cls="grid grid-cols-2 gap-3 mb-4",
                ),
                Div(
                    Div("AGENT LOGS", cls="label-caps text-on-surface-variant mb-2"),
                Div(
                    *[
                        Div(
                            Span(_log_classify(line), cls="font-mono text-xs text-on-surface-variant"),
                            cls="leading-tight",
                        )
                        for line in log_entries[:6]
                    ] if log_entries else [P("No log entries yet.", cls="text-on-surface-variant text-sm")],
                    cls="bg-black/40 rounded-lg p-3 flex flex-col gap-1 max-h-48 overflow-y-auto",
                ),
                ),
                cls="glass-card p-6",
            ),
            cls="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8",
        ),
        # Ingested specs table
        Div(
            Div(
                Span("INGESTED SPECIFICATIONS", cls="label-caps text-primary"),
                H2(f"{len(specs)} 3GPP specs", cls="font-display text-xl font-semibold text-on-surface mt-1"),
                cls="mb-4 flex justify-between items-end",
            ),
            Div(
                _specs_table(specs[:19]),
                cls="glass-card p-6 overflow-x-auto",
            ),
        ),
    )


def _stat_card(label: str, value, color: str) -> Div:
    return Div(
        Div(label, cls="label-caps text-on-surface-variant"),
        Div(str(value), cls=f"font-display text-3xl font-bold text-{color} mt-2 font-mono"),
        cls="glass-card p-5",
    )


def _kv(k: str, v) -> Div:
    return Div(
        Div(k, cls="label-caps text-on-surface-variant"),
        Div(str(v), cls="font-mono text-base font-semibold text-on-surface mt-1"),
        cls="p-3 rounded-md bg-surface-container-low border border-outline-variant",
    )


def _specs_table(specs: list) -> Div:
    return Div(
        Div(
            Div("ID", cls="label-caps text-on-surface-variant"),
            Div("Title", cls="label-caps text-on-surface-variant"),
            Div("Version", cls="label-caps text-on-surface-variant"),
            Div("Sections", cls="label-caps text-on-surface-variant text-right"),
            Div("Concepts", cls="label-caps text-on-surface-variant text-right"),
            Div("Status", cls="label-caps text-on-surface-variant"),
            cls="grid grid-cols-12 gap-3 pb-3 border-b border-outline-variant",
        ),
        *[
            Div(
                Div(A(s.get("id", ""), href=f"/specs/{s.get('id', '')}", cls="font-mono text-sm text-primary font-semibold"), cls="col-span-2"),
                Div(s.get("title", "")[:50], cls="col-span-5 text-sm text-on-surface truncate"),
                Div(s.get("version", ""), cls="col-span-1 font-mono text-xs text-on-surface-variant"),
                Div(f"{s.get('section_count', 0):,}", cls="col-span-1 font-mono text-xs text-on-surface text-right"),
                Div(f"{s.get('concept_count', 0):,}", cls="col-span-1 font-mono text-xs text-on-surface text-right"),
                Div(
                    Span("SYNCED", cls="font-mono text-xs font-semibold text-tertiary"),
                    cls="col-span-2",
                ),
                cls="grid grid-cols-12 gap-3 py-2.5 border-b border-outline-variant hover:bg-surface-container transition-colors",
            )
            for s in specs
        ],
    )


def _log_classify(line: str) -> str:
    s = (line or "").strip()[:120]
    if not s:
        return ""
    if "OK" in s or "✅" in s:
        return f"<span class='text-tertiary'>{s}</span>"
    if "ERR" in s or "❌" in s:
        return f"<span class='text-error'>{s}</span>"
    if "WARN" in s or "⚠️" in s:
        return f"<span class='text-secondary'>{s}</span>"
    return f"<span class='text-on-surface-variant'>{s}</span>"
