"""
Auto-create stub pages in llm-wiki/ for broken wikilinks.

Reads llm-wiki/AGENTS.md for the wiki structure, finds all [[X]] wikilinks,
and creates stub pages for any X that doesn't exist yet.

Usage:
    python -m ingestion.auto_stub_wiki
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

WIKI_ROOT = Path(__file__).parent.parent / "llm-wiki"
WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]")

# Subdirectory mapping for new stubs
SUBDIR_BY_TYPE = {
    "layer": "layers",
    "comparison": "comparisons",
    "spec": "specs",
    "concept": "concepts",
    "procedure": "procedures",
    "interface": "interfaces",
    "message": "messages",
    "requirement": "requirements",
}


def default_subdir(target: str) -> str:
    if ":" in target:
        prefix = target.split(":", 1)[0]
        return SUBDIR_BY_TYPE.get(prefix, "concepts")
    if re.match(r"^\d{2}\.\d{3}$", target):
        return "specs"
    return "concepts"


def find_all_wikilinks() -> set[str]:
    targets: set[str] = set()
    for p in WIKI_ROOT.rglob("*.md"):
        if p.name in {"index.md", "log.md", "AGENTS.md"} or p.name.startswith("."):
            continue
        text = p.read_text(encoding="utf-8")
        for m in WIKILINK_RE.finditer(text):
            t = m.group(1).strip()
            if "#" in t:
                t = t.split("#", 1)[0]
            if t:
                targets.add(t)
    return targets


def find_existing_pages() -> set[str]:
    existing: set[str] = set()
    for p in WIKI_ROOT.rglob("*.md"):
        if p.name in {"index.md", "log.md", "AGENTS.md"} or p.name.startswith("."):
            continue
        stem = p.stem
        for sub in SUBDIR_BY_TYPE.values():
            if stem == sub:
                continue
        for sub in SUBDIR_BY_TYPE.values():
            candidate = WIKI_ROOT / sub / f"{stem}.md"
            if candidate.is_file():
                existing.add(stem)
                break
    return existing


def make_stub(target: str) -> Path:
    sub = default_subdir(target)
    out = WIKI_ROOT / sub / f"{target}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    body = (
        "---\n"
        f"id: {target}\n"
        "type: concept\n"
        "spec_refs: []\n"
        "related: []\n"
        f"last_updated: {date.today().isoformat()}\n"
        "sources_processed: 0\n"
        "---\n\n"
        f"# {target}\n\n"
        f"*Auto-generated stub. Real content pending.*\n\n"
        f"This page was created because something links to `[[{target}]]`, but no page existed yet.\n"
    )
    out.write_text(body, encoding="utf-8")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Auto-create stub wiki pages for broken wikilinks")
    parser.add_argument("--dry-run", action="store_true", help="List what would be created without writing")
    args = parser.parse_args()
    targets = find_all_wikilinks()
    existing = find_existing_pages()
    missing = sorted(t for t in targets if t not in existing)
    print(f"Total wikilinks: {len(targets)}")
    print(f"Existing pages: {len(existing)}")
    print(f"Missing (would create): {len(missing)}")
    if missing and len(missing) < 50:
        print("Missing targets:")
        for t in missing[:50]:
            print(f"  {t}")
    if args.dry_run:
        return 0
    created = 0
    for t in missing:
        try:
            make_stub(t)
            created += 1
        except Exception as e:
            print(f"  ❌ {t}: {e}")
    print(f"  created {created} stub pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
