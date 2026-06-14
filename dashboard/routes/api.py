"""
API routes (HTMX / SSE endpoints).
"""
from __future__ import annotations

import re
from pathlib import Path

from fasthtml.common import Div, P, Span, H3

from dashboard.services import llm_client, neo4j_client, wiki_client

WIKI_ROOT = Path(__file__).parent.parent.parent / "llm-wiki"


def build_wiki_prompt(question: str) -> str:
    """Build a prompt that asks the LLM to read the wiki and answer, with citations."""
    index = wiki_client.read_index()
    relevant_pages = wiki_client.search_text(question, limit=5)
    if not relevant_pages and not index:
        return (
            f"Answer this question about 3GPP standards. The wiki is empty.\n\n"
            f"Question: {question}\n\n"
            f"Reply briefly: 'No wiki content available yet. Ingest specs first.'"
        )
    parts = [
        "You are an expert on 3GPP standards. Read the following wiki excerpts and answer the question.",
        "Use Obsidian-style wikilinks like [[38.331#5.3.5]] for citations. Be concise but precise.",
        "",
        "## Wiki index",
        index or "(empty)",
        "",
        "## Relevant excerpts",
    ]
    for page in relevant_pages:
        parts.append(f"\n### {page.path.relative_to(WIKI_ROOT)}")
        parts.append(page.body_excerpt(800))
    parts.append(f"\n## Question\n{question}\n\n## Answer")
    return "\n".join(parts)


async def stream_wiki_answer(question: str):
    """Async generator yielding SSE-formatted HTML chunks for HTMX."""
    prompt = build_wiki_prompt(question)
    chunk_count = 0
    for chunk in llm_client.stream_chat(prompt):
        chunk_count += 1
        html = chunk.replace("&", "&amp;").replace("<", "&lt;").replace("\n", "<br>")
        yield f"event: message\ndata: <span>{html}</span>\n\n"
    yield f"event: done\ndata: <span class='text-xs text-on-surface-variant'>({chunk_count} chunks)</span>\n\n"
