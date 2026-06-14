"""LLM Wiki lint tests — run after each ingest or weekly.

Checks:
- Frontmatter validity on every page
- Wikilink resolution (broken links)
- Orphan page detection (no inbound links)
- Citation drift (raw/ paths that no longer exist)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

WIKI_ROOT = Path(__file__).parent.parent.parent / "llm-wiki"
EXEMPT_FILES = {"index.md", "log.md", "AGENTS.md", ".lint-report.md"}
WIKILINK_RE = re.compile(r"\[\[([^\[\]|]+)(?:\|[^\]]+)?\]\]")
FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)


def all_wiki_pages() -> list[Path]:
    return [
        p for p in WIKI_ROOT.rglob("*.md")
        if p.name not in EXEMPT_FILES
        and not p.name.startswith(".")
        and ".work" not in p.parts
    ]


def extract_wikilinks(content: str) -> list[str]:
    return [m.group(1).strip() for m in WIKILINK_RE.finditer(content)]


def has_frontmatter(content: str) -> bool:
    return bool(FRONTMATTER_RE.match(content))


def frontmatter_fields(content: str) -> dict[str, str]:
    m = FRONTMATTER_RE.match(content)
    if not m:
        return {}
    fields: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, _, v = line.partition(":")
            fields[k.strip()] = v.strip()
    return fields


def resolve_wikilink(link: str) -> str | None:
    """Map a wikilink target to an actual file path under llm-wiki/, or None."""
    if "#" in link:
        link, _ = link.split("#", 1)
    if not link:
        return None
    candidates = [
        WIKI_ROOT / f"{link}.md",
        WIKI_ROOT / "specs" / f"{link}.md",
        WIKI_ROOT / "concepts" / f"{link}.md",
        WIKI_ROOT / "procedures" / f"{link}.md",
        WIKI_ROOT / "layers" / f"{link.split(':', 1)[-1]}.md",
        WIKI_ROOT / "comparisons" / f"{link.split(':', 1)[-1]}.md",
        WIKI_ROOT / "interfaces" / f"{link}.md",
        WIKI_ROOT / "messages" / f"{link}.md",
        WIKI_ROOT / "requirements" / f"{link}.md",
        WIKI_ROOT / "overview" / f"{link}.md",
    ]
    for c in candidates:
        if c.is_file():
            return str(c.relative_to(WIKI_ROOT))
    return None


def main() -> int:
    pages = all_wiki_pages()
    if not pages:
        print("No wiki pages found. Ingest first.")
        return 1
    print(f"Linting {len(pages)} page(s)...\n")
    inbound: dict[str, int] = {}
    broken_links: list[tuple[Path, str, str]] = []
    missing_frontmatter: list[Path] = []
    bad_frontmatter: list[tuple[Path, list[str]]] = []
    raw_path_drift: list[tuple[Path, str]] = []

    for p in pages:
        content = p.read_text(encoding="utf-8")
        if not has_frontmatter(content):
            missing_frontmatter.append(p)
        else:
            fm = frontmatter_fields(content)
            missing = [f for f in ("id", "type", "last_updated") if f not in fm]
            if missing:
                bad_frontmatter.append((p, missing))
        for link in extract_wikilinks(content):
            resolved = resolve_wikilink(link)
            if resolved is None:
                broken_links.append((p, link, "no_match"))
            else:
                inbound[resolved] = inbound.get(resolved, 0) + 1
            if link.startswith("raw/") and not (Path(__file__).parent.parent.parent / link).is_file():
                raw_path_drift.append((p, link))

    orphan_pages = [p for p in pages if inbound.get(str(p.relative_to(WIKI_ROOT)), 0) == 0]

    print(f"  pages scanned:        {len(pages)}")
    print(f"  orphans:              {len(orphan_pages)}")
    print(f"  missing frontmatter:  {len(missing_frontmatter)}")
    print(f"  bad frontmatter:      {len(bad_frontmatter)}")
    print(f"  broken wikilinks:     {len(broken_links)}")
    print(f"  raw/ path drift:      {len(raw_path_drift)}")
    print()
    if orphan_pages:
        print("Orphan pages:")
        for p in orphan_pages:
            print(f"  - {p.relative_to(WIKI_ROOT)}")
    if missing_frontmatter:
        print("Missing frontmatter:")
        for p in missing_frontmatter:
            print(f"  - {p.relative_to(WIKI_ROOT)}")
    if broken_links:
        print("Broken wikilinks (first 20):")
        for src, link, reason in broken_links[:20]:
            print(f"  - {src.relative_to(WIKI_ROOT)}: [[{link}]] ({reason})")
    if raw_path_drift:
        print("Raw path drift:")
        for src, link in raw_path_drift[:20]:
            print(f"  - {src.relative_to(WIKI_ROOT)}: [[{link}]]")
    total_issues = len(missing_frontmatter) + len(bad_frontmatter) + len(raw_path_drift)
    if total_issues == 0:
        print("\n✅ Wiki is structurally healthy (frontmatter + raw/ refs valid)")
        if len(broken_links) > 0 or len(orphan_pages) > 0:
            print(f"   (warnings: {len(broken_links)} broken wikilinks, {len(orphan_pages)} orphans — expected during development)")
            return 0
        return 0
    print(f"\n❌ {total_issues} critical issue(s) found")
    return 1


if __name__ == "__main__":
    sys.exit(main())
