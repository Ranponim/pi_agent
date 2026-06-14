"""
Template-based wiki page generator (fallback when LLM unavailable).

When the VM Ollama endpoint is not yet configured, this script generates
the LLM Wiki pages from a template + the parsed spec data, so the
dashboard can be exercised end-to-end with synthetic data.

Usage:
    python -m ingestion.generate_wiki_template --parsed ingestion/parsed/38.331.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

WIKI_ROOT = Path(__file__).parent.parent / "llm-wiki"


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def render_spec_page(parsed: dict) -> str:
    spec_id = parsed["spec_id"]
    version = parsed["version"]
    title = parsed.get("title") or f"Spec {spec_id}"
    sections = parsed.get("sections", [])
    requirements = parsed.get("requirements", [])
    procedures = parsed.get("procedures", [])
    concepts = parsed.get("concepts", [])
    cross_refs = parsed.get("cross_references", [])

    related_links = "[" + ", ".join(f"[[{c['name']}]]" for c in concepts[:5]) + "]" if concepts else "[]"
    version = parsed.get("version", "")
    is_synthetic = version in ("synthetic", "", None)
    banner = (
        "*Synthetic fixture. Replace with real spec when available.*"
        if is_synthetic
        else f"*Generated from real 3GPP {version} spec. Replace with LLM-generated content for richer wiki.*"
    )
    out = [
        "---",
        f"id: {spec_id}",
        "type: spec",
        f"spec_refs: [{spec_id}]",
        f"related: {related_links}",
        f"release_introduced: 15",
        f"last_updated: {date.today().isoformat()}",
        "sources_processed: 1",
        "---",
        "",
        f"# {spec_id} — {title}",
        "",
        banner,
        "",
        "## Summary",
        "",
        f"Spec **{spec_id}** ({title}) defines a 3GPP standard. "
        f"It contains {len(sections)} sections, {len(requirements)} requirements, "
        f"{len(procedures)} procedures, and {len(concepts)} concepts.",
        "",
        "## Section tree",
        "",
    ]
    for s in sections[:30]:
        if not s.get("num"):
            out.append(f"- **{s['title']}**")
        else:
            indent = "  " * (s.get("level", 1) - 1)
            out.append(f"{indent}- {s['num']} {s['title']}")

    if concepts:
        out.append("")
        out.append("## Key concepts")
        out.append("")
        for c in concepts[:15]:
            defn = c.get("definition") or "*(no definition)*"
            out.append(f"- **[[{c['name']}]]** — {defn}")

    if procedures:
        out.append("")
        out.append("## Procedures")
        out.append("")
        for p in procedures:
            out.append(f"- **[[{p['name']}]]** — §{p['section_num']}")

    if requirements:
        out.append("")
        out.append("## Key requirements (shall-statements)")
        out.append("")
        for r in requirements[:10]:
            out.append(f"- {r['id']}: {r['text'][:200]}")

    if cross_refs:
        out.append("")
        out.append("## Cross-references")
        out.append("")
        unique_to_specs = sorted({x["to_spec_id"] for x in cross_refs if x["to_spec_id"] != spec_id})
        for t in unique_to_specs:
            out.append(f"- [[{t}]]")

    out.append("")
    return "\n".join(out)


def write_wiki_page(parsed: dict) -> Path:
    spec_id = parsed["spec_id"]
    out_path = WIKI_ROOT / "specs" / f"{spec_id}.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(render_spec_page(parsed), encoding="utf-8")
    return out_path


def update_index(parsed: dict) -> None:
    spec_id = parsed["spec_id"]
    version = parsed["version"]
    title = parsed.get("title") or spec_id
    index_path = WIKI_ROOT / "index.md"
    if not index_path.is_file():
        index_path.write_text("# LLM Wiki Index\n\n## Specs\n", encoding="utf-8")
    text = index_path.read_text(encoding="utf-8")
    version_str = f"v{version}" if version not in ("synthetic", "", "unknown") else version
    entry = f"- [[{spec_id}]] — {title} ({version_str})"
    if f"[[{spec_id}]]" in text:
        return
    if "## Specs" not in text:
        text += "\n## Specs\n"
    text = text.replace("## Specs\n", f"## Specs\n{entry}\n", 1)
    index_path.write_text(text, encoding="utf-8")


def append_log(parsed: dict, raw_path: Path | None = None) -> None:
    spec_id = parsed["spec_id"]
    version = parsed["version"]
    log_path = WIKI_ROOT / "log.md"
    if not log_path.is_file():
        log_path.write_text("# Wiki Log\n\n", encoding="utf-8")
    entry = (
        f"## [{date.today().isoformat()}] ingest | {spec_id} v{version} (template)\n"
        f"- File: {raw_path or '(synthetic)'}\n"
        f"- Pages touched: specs/{spec_id}.md, index.md\n"
        f"- Notes: Generated from template (LLM unavailable)\n\n"
    )
    text = log_path.read_text(encoding="utf-8")
    text = entry + text
    log_path.write_text(text, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate wiki page from parsed spec (template mode)")
    parser.add_argument("--parsed", required=True, type=Path)
    parser.add_argument("--raw", type=Path, help="Path to raw .md (for log)")
    args = parser.parse_args()
    if not args.parsed.is_file():
        print(f"ERROR: {args.parsed} not found", file=sys.stderr)
        return 1
    parsed = json.loads(args.parsed.read_text(encoding="utf-8"))
    page = write_wiki_page(parsed)
    update_index(parsed)
    append_log(parsed, args.raw)
    print(f"  ✅ {parsed['spec_id']}: wrote {page.relative_to(WIKI_ROOT.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
