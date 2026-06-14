"""
Drive the LLM Wiki ingest via the Pi agent.

For each parsed spec, the script:
1. Generates a context file (structured data from parse_spec.py) plus a snippet of the raw .md
2. Invokes the Pi agent runner with ingest_spec.md prompt
3. Verifies the output wiki page has frontmatter, ≥1 wikilink, and citations
4. Updates llm-wiki/index.md and llm-wiki/log.md

Usage:
    python -m ingestion.ingest_wiki --parsed ingestion/parsed/38.331.json --raw-context raw/38-series/38.331/g61.md
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

PROJECT_ROOT = Path(__file__).parent.parent
WIKI_ROOT = PROJECT_ROOT / "llm-wiki"
PROMPT_PATH = PROJECT_ROOT / "pi-agent" / "prompts" / "ingest_spec.md"
INDEX_PATH = WIKI_ROOT / "index.md"
LOG_PATH = WIKI_ROOT / "log.md"


def today_iso() -> str:
    return date.today().isoformat()


def build_context(parsed_path: Path, raw_path: Path, max_raw_chars: int = 50_000) -> Path:
    """Compose a context file: structured JSON + truncated raw .md."""
    parts = [
        "# Parsed structured data\n",
        parsed_path.read_text(encoding="utf-8"),
    ]
    if raw_path.is_file():
        raw = raw_path.read_text(encoding="utf-8")
        if len(raw) > max_raw_chars:
            raw = raw[:max_raw_chars] + "\n\n[... truncated for context window ...]"
        parts.append("\n\n# Raw spec excerpt (truncated)\n")
        parts.append(raw)
    ctx = PROJECT_ROOT / ".work" / f"ctx_{parsed_path.stem}.md"
    ctx.parent.mkdir(parents=True, exist_ok=True)
    ctx.write_text("\n".join(parts), encoding="utf-8")
    return ctx


def invoke_pi_agent(context_path: Path, output_path: Path) -> tuple[bool, str]:
    """Run the Pi agent to write a spec page. Returns (success, message)."""
    cmd = [
        sys.executable, "-m", "pi-agent.runner", "run",
        "--prompt", str(PROMPT_PATH),
        "--context", str(context_path),
        "--output", str(output_path),
    ]
    try:
        result = subprocess.run(cmd, cwd=PROJECT_ROOT, capture_output=True, text=True, timeout=1800)
    except subprocess.TimeoutExpired:
        return False, "Pi agent timeout (>30min)"
    if result.returncode != 0:
        return False, f"Pi agent failed (exit {result.returncode}): {result.stderr[-500:]}"
    return True, result.stderr[-500:]


def verify_wiki_page(page_path: Path, spec_id: str) -> list[str]:
    """Check the produced page has frontmatter, ≥1 wikilink, and a citation to the spec."""
    if not page_path.is_file():
        return [f"  ❌ {spec_id}: wiki page not created at {page_path}"]
    content = page_path.read_text(encoding="utf-8")
    issues: list[str] = []
    if not content.startswith("---"):
        issues.append(f"  ❌ {spec_id}: missing frontmatter (no leading ---)")
    else:
        fm_end = content.find("---", 3)
        if fm_end == -1:
            issues.append(f"  ❌ {spec_id}: unterminated frontmatter")
        else:
            fm = content[3:fm_end]
            for required in ["id", "type", "last_updated"]:
                if not re.search(rf"^{required}:", fm, re.MULTILINE):
                    issues.append(f"  ❌ {spec_id}: frontmatter missing field {required!r}")
    if not re.search(r"\[\[[^\]]+\]\]", content):
        issues.append(f"  ❌ {spec_id}: no wikilinks in page")
    if spec_id not in content:
        issues.append(f"  ❌ {spec_id}: page doesn't mention the spec id {spec_id!r}")
    return issues


def update_index(spec_id: str, title: str, version: str) -> None:
    """Append the spec to the Specs section of index.md (idempotent)."""
    if not INDEX_PATH.is_file():
        INDEX_PATH.write_text("# LLM Wiki Index\n\n## Specs\n", encoding="utf-8")
    text = INDEX_PATH.read_text(encoding="utf-8")
    version_str = f"v{version}" if version not in ("synthetic", "", "unknown") else version
    entry = f"- [[{spec_id}]] — {title} ({version_str})"
    if f"[[{spec_id}]]" in text:
        text = re.sub(rf"- \?\?{re.escape(spec_id)}\?\?.*\n", entry + "\n", text)
    else:
        if "## Specs" not in text:
            text += "\n## Specs\n"
        text = text.replace("## Specs\n", f"## Specs\n{entry}\n", 1)
    INDEX_PATH.write_text(text, encoding="utf-8")


def append_log(spec_id: str, version: str, raw_path: Path, notes: str = "") -> None:
    """Append a new log entry (most recent at top)."""
    if not LOG_PATH.is_file():
        LOG_PATH.write_text("# Wiki Log\n\n", encoding="utf-8")
    version_str = f"v{version}" if version not in ("synthetic", "", "unknown") else version
    entry = (
        f"## [{today_iso()}] ingest | {spec_id} {version_str}\n"
        f"- File: {raw_path.relative_to(PROJECT_ROOT)}\n"
        f"- Pages touched: specs/{spec_id}.md, index.md\n"
        f"- Notes: {notes or '(no summary)'}\n\n"
    )
    text = LOG_PATH.read_text(encoding="utf-8")
    body_idx = text.find("\n## [")
    if body_idx == -1:
        text += entry
    else:
        text = text[:body_idx + 1] + entry + text[body_idx + 1:]
    LOG_PATH.write_text(text, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Drive the LLM Wiki ingest via Pi agent")
    parser.add_argument("--parsed", required=True, type=Path, help="Parsed JSON (from parse_spec.py)")
    parser.add_argument("--raw-context", type=Path, help="Path to raw .md to include in LLM context")
    parser.add_argument("--title", help="Override spec title (else derived from parsed JSON)")
    args = parser.parse_args()

    if not args.parsed.is_file():
        print(f"ERROR: {args.parsed} not found", file=sys.stderr)
        return 1
    import json
    parsed = json.loads(args.parsed.read_text(encoding="utf-8"))
    spec_id = parsed["spec_id"]
    version = parsed["version"]
    title = args.title or parsed.get("title", spec_id)

    wiki_page = WIKI_ROOT / "specs" / f"{spec_id}.md"
    context = build_context(args.parsed, args.raw_context) if args.raw_context else args.parsed
    print(f"[ingest_wiki] spec={spec_id} v={version}")
    print(f"[ingest_wiki] context={context}")
    print(f"[ingest_wiki] target={wiki_page}")

    success, msg = invoke_pi_agent(context, wiki_page)
    if not success:
        print(f"ERROR: {msg}", file=sys.stderr)
        return 2
    print(f"[ingest_wiki] pi-agent: {msg}")

    issues = verify_wiki_page(wiki_page, spec_id)
    if issues:
        print("Verification issues:")
        print("\n".join(issues))
        return 3
    print(f"  ✅ {spec_id}: frontmatter valid, ≥1 wikilink, spec cited")

    update_index(spec_id, title, version)
    print(f"  ✅ updated {INDEX_PATH.relative_to(PROJECT_ROOT)}")
    append_log(spec_id, version, args.raw_context or args.parsed)
    print(f"  ✅ appended {LOG_PATH.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
