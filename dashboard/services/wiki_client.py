"""
LLM Wiki client. Reads from the on-disk markdown wiki.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

WIKI_ROOT = Path(__file__).parent.parent.parent / "llm-wiki"
FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)
WIKILINK_RE = re.compile(r"\[\[([^\[\]|]+)(?:\|[^\]]+)?\]\]")


@dataclass
class WikiPage:
    path: Path
    title: str
    frontmatter: dict[str, str]
    content: str
    wikilinks: list[str]
    body: str

    def body_excerpt(self, max_chars: int = 600) -> str:
        return self.body[:max_chars] + ("..." if len(self.body) > max_chars else "")


def _parse_frontmatter(content: str) -> tuple[dict[str, str], str]:
    m = FRONTMATTER_RE.match(content)
    if not m:
        return {}, content
    fields: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, _, v = line.partition(":")
            fields[k.strip()] = v.strip().strip('"').strip("'")
    body = content[m.end():]
    return fields, body


def list_pages(subdir: str | None = None) -> list[WikiPage]:
    base = WIKI_ROOT / subdir if subdir else WIKI_ROOT
    if not base.is_dir():
        return []
    out: list[WikiPage] = []
    for p in sorted(base.rglob("*.md")):
        if p.name in {"index.md", "log.md", "AGENTS.md"} or p.name.startswith("."):
            continue
        page = read_page(p)
        if page:
            out.append(page)
    return out


def read_page(path: Path) -> WikiPage | None:
    if not path.is_file():
        return None
    content = path.read_text(encoding="utf-8")
    fm, body = _parse_frontmatter(content)
    return WikiPage(
        path=path,
        title=fm.get("title") or fm.get("id") or path.stem,
        frontmatter=fm,
        content=content,
        wikilinks=[m.group(1).strip() for m in WIKILINK_RE.finditer(content)],
        body=body,
    )


def find_page(slug: str, subdirs: list[str] | None = None) -> WikiPage | None:
    subdirs = subdirs or ["specs", "concepts", "procedures", "comparisons", "layers", "interfaces", "messages", "requirements", "overview"]
    for sub in subdirs:
        for ext in (".md", "/index.md"):
            p = WIKI_ROOT / sub / f"{slug}{ext}"
            if p.is_file():
                return read_page(p)
    return None


def search_text(text: str, limit: int = 25) -> list[WikiPage]:
    """Find pages whose body contains text (case-insensitive)."""
    text_l = text.lower()
    results: list[WikiPage] = []
    for p in WIKI_ROOT.rglob("*.md"):
        if p.name in {"index.md", "log.md", "AGENTS.md"} or p.name.startswith("."):
            continue
        page = read_page(p)
        if page and text_l in page.body.lower():
            results.append(page)
            if len(results) >= limit:
                break
    return results


def read_index() -> str:
    p = WIKI_ROOT / "index.md"
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def read_log() -> str:
    p = WIKI_ROOT / "log.md"
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def recent_log_entries(n: int = 10) -> list[str]:
    text = read_log()
    if not text:
        return []
    entries = re.findall(r"## \[[^\]]+\][^\n]*(?:\n(?:- .*\n?|\n))*", text)
    return entries[:n]
