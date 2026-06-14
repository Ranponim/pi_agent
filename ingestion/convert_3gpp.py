"""
Convert 3GPP .docx (or legacy .doc) to clean .md via pandoc.

Usage:
    python -m ingestion.convert_3gpp \\
        --input raw/38-series/38.331/g61.docx \\
        --output raw/38-series/38.331/g61.md

The converter:
1. Detects file format (.docx vs .doc)
2. For .doc: converts to .docx via libreoffice headless
3. Runs pandoc -f docx -t gfm
4. Strips images, page headers/footers, tracked changes
5. Preserves section hierarchy (H1/H2/H3)
6. Reports section count for downstream validation
"""
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass
class ConversionResult:
    spec_id: str
    version: str
    input_path: Path
    output_path: Path
    input_sha256: str
    section_count: int
    h1_count: int
    h2_count: int
    h3_count: int
    byte_size: int
    pandoc_warnings: list[str]


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def doc_to_docx(input_path: Path, work_dir: Path) -> Path:
    """Convert legacy .doc → .docx via libreoffice headless."""
    work_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "soffice", "--headless", "--nologo", "--nofirststartwizard",
            "--convert-to", "docx",
            "--outdir", str(work_dir),
            str(input_path),
        ],
        check=True,
        capture_output=True,
        timeout=600,
    )
    converted = work_dir / (input_path.stem + ".docx")
    if not converted.is_file():
        raise RuntimeError(f"libreoffice did not produce {converted}")
    return converted


def run_pandoc(docx_path: Path, output_path: Path) -> str:
    """Run pandoc docx → gfm. Returns the markdown text."""
    proc = subprocess.run(
        [
            "pandoc",
            "-f", "docx",
            "-t", "gfm",
            "--wrap=none",
            "--markdown-headings=atx",
            str(docx_path),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=600,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(proc.stdout, encoding="utf-8")
    return proc.stdout


def strip_noise(md: str) -> str:
    """Remove page footers, image-only lines, and tracked-change markers."""
    lines = md.split("\n")
    cleaned: list[str] = []
    skip_until_blank = False
    for line in lines:
        stripped = line.strip()
        if not stripped:
            cleaned.append(line)
            skip_until_blank = False
            continue
        if re.match(r"^\s*ETSI\s*$", stripped, re.IGNORECASE):
            skip_until_blank = True
            continue
        if skip_until_blank:
            continue
        if re.match(r"^\s*!\[[^\]]*\]\([^)]+\)\s*$", line):
            continue
        if "[ins]" in stripped or "[del]" in stripped:
            stripped = re.sub(r"\[/?(ins|del)\]", "", stripped)
        cleaned.append(stripped)
    return "\n".join(cleaned)


def count_sections(md: str) -> tuple[int, int, int, int]:
    """Return (h1, h2, h3, total_non_empty_sections) counts."""
    h1 = h2 = h3 = 0
    for line in md.split("\n"):
        if line.startswith("### "):
            h3 += 1
        elif line.startswith("## "):
            h2 += 1
        elif line.startswith("# "):
            h1 += 1
    return h1, h2, h3, h1 + h2 + h3


def derive_spec_paths(input_path: Path, output: Path | None) -> tuple[str, str, Path]:
    """Given raw/38-series/38.331/g61.docx → ('38.331', 'g61', output_path)."""
    parts = input_path.parts
    try:
        series_idx = next(i for i, p in enumerate(parts) if p.endswith("-series"))
        spec_id = parts[series_idx + 1]
        version = input_path.stem
    except (StopIteration, IndexError) as e:
        raise ValueError(
            f"Cannot derive spec_id from path {input_path}; "
            f"expected layout: raw/{{NN}}-series/{{spec-id}}/{{version}}.{{doc,docx}}"
        ) from e
    if output is None:
        output = input_path.with_suffix(".md")
    return spec_id, version, output


def convert(input_path: Path, output: Path | None = None, *, keep_docx: bool = False) -> ConversionResult:
    if not input_path.is_file():
        raise FileNotFoundError(f"Input not found: {input_path}")
    spec_id, version, output_path = derive_spec_paths(input_path, output)
    work_dir = input_path.parent / ".work"
    work_dir.mkdir(exist_ok=True)

    if input_path.suffix.lower() == ".doc":
        docx_path = doc_to_docx(input_path, work_dir)
    else:
        docx_path = input_path

    raw_md = run_pandoc(docx_path, output_path)
    cleaned = strip_noise(raw_md)
    output_path.write_text(cleaned, encoding="utf-8")

    h1, h2, h3, total = count_sections(cleaned)
    if not keep_docx and work_dir.exists():
        shutil.rmtree(work_dir, ignore_errors=True)

    return ConversionResult(
        spec_id=spec_id,
        version=version,
        input_path=input_path,
        output_path=output_path,
        input_sha256=sha256_of(input_path),
        section_count=total,
        h1_count=h1,
        h2_count=h2,
        h3_count=h3,
        byte_size=output_path.stat().st_size,
        pandoc_warnings=[],
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert 3GPP .docx to .md via pandoc")
    parser.add_argument("--input", required=True, type=Path, help="Path to .docx or .doc file")
    parser.add_argument("--output", type=Path, help="Override output .md path")
    parser.add_argument("--keep-docx", action="store_true", help="Keep intermediate .docx in .work/")
    parser.add_argument("--json", action="store_true", help="Emit JSON result on stdout")
    args = parser.parse_args()

    try:
        result = convert(args.input, args.output, keep_docx=args.keep_docx)
    except subprocess.CalledProcessError as e:
        print(f"ERROR: subprocess failed: {e.stderr.decode() if e.stderr else e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    if args.json:
        import json
        print(json.dumps({
            "spec_id": result.spec_id,
            "version": result.version,
            "input": str(result.input_path),
            "output": str(result.output_path),
            "input_sha256": result.input_sha256,
            "h1": result.h1_count,
            "h2": result.h2_count,
            "h3": result.h3_count,
            "section_count": result.section_count,
            "byte_size": result.byte_size,
        }, indent=2))
    else:
        print(f"  spec_id:      {result.spec_id}")
        print(f"  version:      {result.version}")
        print(f"  input:        {result.input_path}")
        print(f"  output:       {result.output_path}")
        print(f"  input_sha256: {result.input_sha256}")
        print(f"  H1/H2/H3:     {result.h1_count}/{result.h2_count}/{result.h3_count}")
        print(f"  total sects:  {result.section_count}")
        print(f"  size:         {result.byte_size:,} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
