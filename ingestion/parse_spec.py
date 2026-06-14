"""
Parse a 3GPP .md file into structured data (sections, requirements, procedures, concepts).

Output: a JSON dict per spec that the GraphDB ingestor consumes.

Usage:
    python -m ingestion.parse_spec \\
        --input raw/38-series/38.331/g61.md \\
        --spec-id 38.331 \\
        --version g61
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path


# 3GPP subjects that introduce shall-statements
SHALL_SUBJECTS = (
    "UE", "gNB", "AMF", "SMF", "UPF", "NRF", "AUSF", "UDM", "PCF", "NEF",
    "NSSF", "BSF", "NWDAF", "E-UTRAN", "EPC", "E-UTRA", "network",
    "the UE", "the gNB", "the AMF", "the SMF", "the UPF", "the network",
)
SHALL_RE = re.compile(
    r"^\s*(?:[Tt]he\s+)?(" + "|".join(re.escape(s) for s in SHALL_SUBJECTS) + r")\s+"
    r"(shall|should|may|shall\s+not)\s+(?:[a-zA-Z\-]+\s+)?(.+?)$"
)
SECTION_NUM_RE = re.compile(r"^(?P<num>\d+(?:\.\d+){0,5})\s+(?P<title>.+)$")
SPEC_REF_RE = re.compile(r"\b(?:3GPP\s+TS\s+|TS\s+)?(\d{2}\.\d{3})(?:[#,]?\s*(?:§|clause|section|subclause)\s*([\d\.]+))?", re.IGNORECASE)
INTERNAL_SECTION_REF_RE = re.compile(r"§\s*([\d\.]+)|clause\s+([\d\.]+)|subclause\s+([\d\.]+)", re.IGNORECASE)
TERM_DEFINITION_RE = re.compile(r"^\*\*([^*]+)\*\*:\s+(.+)$")
ASN1_BLOCK_RE = re.compile(r"```\s*asn1[\s\S]*?```", re.IGNORECASE)
ABBREVIATION_HEADER_RE = re.compile(r"^#{1,3}\s+Abbreviations\b", re.IGNORECASE)


@dataclass
class Section:
    spec_id: str
    num: str
    title: str
    level: int
    parent_num: str | None
    full_path: str


@dataclass
class Requirement:
    id: str
    spec_id: str
    section_num: str
    text: str
    subject: str
    modality: str
    is_mandatory: bool


@dataclass
class Procedure:
    id: str
    spec_id: str
    section_num: str
    name: str
    trigger: str | None
    outcome: str | None
    steps: list[str] = field(default_factory=list)


@dataclass
class Concept:
    name: str
    spec_id: str
    definition: str | None
    source: str  # "definitions" or "abbreviations" or "inferred"


@dataclass
class CrossReference:
    from_spec_id: str
    from_section: str
    to_spec_id: str
    to_section: str | None
    ref_type: str  # "external_spec" | "internal_section" | "external_section"


@dataclass
class SpecParseResult:
    spec_id: str
    version: str
    title: str
    sections: list[Section]
    requirements: list[Requirement]
    procedures: list[Procedure]
    concepts: list[Concept]
    cross_references: list[CrossReference]


def split_sections(md: str) -> list[tuple[int, str, str]]:
    """Yield (level, num, title) for each heading; level 0 for preamble."""
    sections: list[tuple[int, str, str]] = []
    for line in md.split("\n"):
        if not line.startswith("#"):
            continue
        hashes, _, rest = line.partition(" ")
        rest = rest.strip()
        m = SECTION_NUM_RE.match(rest)
        if m:
            sections.append((len(hashes), m.group("num"), m.group("title")))
        else:
            sections.append((len(hashes), "", rest))
    return sections


def build_section_hierarchy(sections: list[tuple[int, str, str]], spec_id: str) -> list[Section]:
    """Build Section tree with parent_num and full_path."""
    result: list[Section] = []
    parents: dict[int, str] = {}
    path_stack: list[tuple[int, str]] = []
    for level, num, title in sections:
        while path_stack and path_stack[-1][0] >= level:
            path_stack.pop()
        parent_num = path_stack[-1][1] if path_stack else None
        full_path = ".".join(p[1] for p in path_stack + [(level, num)] if p[1])
        result.append(Section(
            spec_id=spec_id,
            num=num,
            title=title,
            level=level,
            parent_num=parent_num,
            full_path=full_path,
        ))
        if num:
            path_stack.append((level, num))
        parents[level] = num
    return result


def find_section_at_line(sections: list[Section], line_no: int) -> str:
    """Return the most recent section number at or before line_no."""
    current = ""
    for s in sections:
        if s.num:
            current = s.num
    return current


def extract_requirements(md: str, spec_id: str, sections: list[Section]) -> list[Requirement]:
    """Find shall/should/may statements, assign to current section."""
    requirements: list[Requirement] = []
    section_stack: list[str] = []
    seq_per_section: dict[str, int] = {}
    for line_no, line in enumerate(md.split("\n"), start=1):
        if line.startswith("#"):
            for s in sections:
                if s.title and s.title in line:
                    if s.num:
                        section_stack = [s.num]
                        for parent in sections:
                            if parent.num == s.parent_num:
                                section_stack.insert(0, parent.num)
                                break
                    break
        m = SHALL_RE.match(line)
        if m and section_stack:
            current_section = section_stack[-1]
            subject = m.group(1)
            modality = m.group(2).replace(" ", "_")
            text = m.group(3).strip().rstrip(".")
            seq_per_section.setdefault(current_section, 0)
            seq_per_section[current_section] += 1
            req_id = f"REQ-{spec_id}-{current_section}-{seq_per_section[current_section]:03d}"
            requirements.append(Requirement(
                id=req_id,
                spec_id=spec_id,
                section_num=current_section,
                text=f"{subject} {modality.replace('_', ' ')} {text}",
                subject=subject,
                modality=modality,
                is_mandatory=modality == "shall",
            ))
    return requirements


def extract_procedures(md: str, spec_id: str, sections: list[Section]) -> list[Procedure]:
    """Find sections whose title starts with 'Procedure' or whose content has numbered steps."""
    procedures: list[Procedure] = []
    proc_seq = 0
    for s in sections:
        if not s.title.lower().startswith("procedure"):
            continue
        proc_seq += 1
        proc_id = f"PROC-{spec_id}-{s.num or proc_seq}"
        procedures.append(Procedure(
            id=proc_id,
            spec_id=spec_id,
            section_num=s.num,
            name=s.title,
            trigger=None,
            outcome=None,
            steps=[],
        ))
    return procedures


def extract_concepts(md: str, spec_id: str) -> list[Concept]:
    """Find term definitions (bold term: definition) and abbreviation entries."""
    concepts: list[Concept] = []
    in_abbrev_section = False
    for line in md.split("\n"):
        if ABBREVIATION_HEADER_RE.match(line):
            in_abbrev_section = True
            continue
        if line.startswith("#") and in_abbrev_section:
            in_abbrev_section = False
        m = TERM_DEFINITION_RE.match(line)
        if m:
            term = m.group(1).strip()
            defn = m.group(2).strip()
            slug = term.lower().replace(" ", "-").replace("/", "-")
            if not slug or len(slug) < 2:
                continue
            concepts.append(Concept(
                name=slug,
                spec_id=spec_id,
                definition=defn,
                source="abbreviations" if in_abbrev_section else "definitions",
            ))
    return concepts


def extract_cross_references(md: str, spec_id: str, sections: list[Section]) -> list[CrossReference]:
    """Find references to other specs (36.xxx, 38.xxx, 33.xxx etc.) and internal sections."""
    refs: list[CrossReference] = []
    current_section = ""
    for line in md.split("\n"):
        if line.startswith("## "):
            m = SECTION_NUM_RE.match(line.lstrip("# "))
            if m:
                current_section = m.group("num")
        for m in SPEC_REF_RE.finditer(line):
            to_spec = m.group(1)
            to_section = m.group(2)
            if to_spec.replace(".", "").isdigit() and to_spec != spec_id:
                refs.append(CrossReference(
                    from_spec_id=spec_id,
                    from_section=current_section,
                    to_spec_id=to_spec,
                    to_section=to_section,
                    ref_type="external_spec" if not to_section else "external_section",
                ))
        for m in INTERNAL_SECTION_REF_RE.finditer(line):
            section_ref = m.group(1) or m.group(2) or m.group(3)
            if section_ref and current_section:
                refs.append(CrossReference(
                    from_spec_id=spec_id,
                    from_section=current_section,
                    to_spec_id=spec_id,
                    to_section=section_ref,
                    ref_type="internal_section",
                ))
    return refs


def parse(input_path: Path, spec_id: str, version: str) -> SpecParseResult:
    if not input_path.is_file():
        raise FileNotFoundError(f"Input not found: {input_path}")
    md = input_path.read_text(encoding="utf-8")
    raw_sections = split_sections(md)
    sections = build_section_hierarchy(raw_sections, spec_id)
    requirements = extract_requirements(md, spec_id, sections)
    procedures = extract_procedures(md, spec_id, sections)
    concepts = extract_concepts(md, spec_id)
    cross_refs = extract_cross_references(md, spec_id, sections)
    title = sections[0].title if sections and sections[0].num == "" else (sections[0].title if sections else spec_id)
    return SpecParseResult(
        spec_id=spec_id,
        version=version,
        title=title,
        sections=sections,
        requirements=requirements,
        procedures=procedures,
        concepts=concepts,
        cross_references=cross_refs,
    )


def serialize(result: SpecParseResult) -> dict:
    return {
        "spec_id": result.spec_id,
        "version": result.version,
        "title": result.title,
        "sections": [asdict(s) for s in result.sections],
        "requirements": [asdict(r) for r in result.requirements],
        "procedures": [asdict(p) for p in result.procedures],
        "concepts": [asdict(c) for c in result.concepts],
        "cross_references": [asdict(x) for x in result.cross_references],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Parse 3GPP .md into structured data")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--spec-id", required=True, help="e.g., 38.331")
    parser.add_argument("--version", required=True, help="e.g., g61")
    parser.add_argument("--output", type=Path, help="Write JSON here (else stdout)")
    args = parser.parse_args()

    result = parse(args.input, args.spec_id, args.version)
    data = serialize(result)
    text = json.dumps(data, indent=2, ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
        print(f"wrote {args.output}")
        print(f"  sections:        {len(result.sections)}")
        print(f"  requirements:    {len(result.requirements)}")
        print(f"  procedures:      {len(result.procedures)}")
        print(f"  concepts:        {len(result.concepts)}")
        print(f"  cross_refs:      {len(result.cross_references)}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
