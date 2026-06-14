"""
Automated demo script: run the 5 demo questions against both backends,
capture timing + first-line output, and write a report.

Usage:
    python -m scripts.demo --output docs/demo-results.md
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

DASHBOARD = "http://127.0.0.1:5001"

DEMO_QUESTIONS = [
    {
        "id": "Q1",
        "topic": "Concept comparison",
        "q": "What is HARQ and how does it differ between LTE and 5G NR?",
        "expected": "GraphDB shows multiple HARQ concepts across specs; LLM streams a prose answer with citations.",
    },
    {
        "id": "Q2",
        "topic": "Spec lookup",
        "q": "What does 38.331 §5.3.5 specify?",
        "expected": "GraphDB returns section title + requirements; LLM explains the RRC reconfiguration procedure.",
    },
    {
        "id": "Q3",
        "topic": "Impact analysis",
        "q": "What is the impact of REQ-38.331-5.3.5-001?",
        "expected": "GraphDB shows blast radius (currently 0 since no DEPENDS_ON in synthetic); LLM describes what 'impact analysis' means.",
    },
    {
        "id": "Q4",
        "topic": "Cross-spec comparison",
        "q": "Why was SDAP added in 5G NR but not LTE?",
        "expected": "GraphDB: 37.324 defined_in info; LLM: explains QoS flow vs EPS bearer architecture.",
    },
    {
        "id": "Q5",
        "topic": "Concept definition",
        "q": "What is PDCP security?",
        "expected": "GraphDB: pdcp-security concept; LLM: streams from wiki/concepts/pdcp-security.md.",
    },
]


def time_call(method: str, path: str, params: dict | None = None) -> tuple[float, str]:
    """Time an HTTP call, return (elapsed_seconds, body_text)."""
    url = f"{DASHBOARD}{path}"
    start = time.time()
    try:
        with httpx.Client(timeout=120.0) as client:
            if method == "GET":
                resp = client.get(url, params=params)
            else:
                resp = client.post(url, params=params)
        elapsed = time.time() - start
        return elapsed, resp.text
    except Exception as e:
        elapsed = time.time() - start
        return elapsed, f"[error: {type(e).__name__}: {e}]"


def time_stream(path: str, params: dict | None = None) -> tuple[float, str, int]:
    """Time an SSE stream. Return (elapsed, first_chunk_text, chunk_count)."""
    url = f"{DASHBOARD}{path}"
    start = time.time()
    chunks: list[str] = []
    first_chunk = ""
    try:
        with httpx.Client(timeout=180.0) as client:
            with client.stream("GET", url, params=params) as resp:
                for line in resp.iter_lines():
                    if line.startswith("data:"):
                        text = line[5:].strip()
                        if text and not first_chunk:
                            first_chunk = text
                        chunks.append(text)
                    if "event: done" in line:
                        break
    except Exception as e:
        elapsed = time.time() - start
        return elapsed, f"[error: {type(e).__name__}: {e}]", len(chunks)
    elapsed = time.time() - start
    return elapsed, first_chunk, len(chunks)


def extract_compare_graphdb(html: str) -> str:
    """Pull the GraphDB panel content from the /compare page."""
    m = re.search(r'id="graphdb-result"[^>]*>(.*?)</div>\s*</div>', html, re.DOTALL)
    if not m:
        return "(no graphdb-result found)"
    text = re.sub(r"<[^>]+>", " ", m.group(1))
    return re.sub(r"\s+", " ", text).strip()[:300]


def main() -> int:
    parser = argparse.ArgumentParser(description="Run 5-question demo against the dashboard")
    parser.add_argument("--output", type=Path, default=Path("docs/demo-results.md"))
    parser.add_argument("--runs", type=int, default=3, help="Number of runs to compute variance")
    args = parser.parse_args()

    print("=" * 60)
    print("  3GPP Dashboard — Automated Demo")
    print(f"  Dashboard: {DASHBOARD}")
    print(f"  Questions: {len(DEMO_QUESTIONS)}")
    print(f"  Runs: {args.runs}")
    print("=" * 60)

    all_runs: list[list[dict]] = []
    for run_idx in range(args.runs):
        print(f"\n--- Run {run_idx + 1}/{args.runs} ---")
        results = []
        for q in DEMO_QUESTIONS:
            t1, compare_html = time_call("GET", "/compare", params={"q": q["q"]})
            graphdb_excerpt = extract_compare_graphdb(compare_html)
            t2, first_chunk, n_chunks = time_stream("/api/wiki/stream", params={"q": q["q"]})
            print(f"  [{q['id']}] GraphDB {t1*1000:.0f}ms · LLM {t2:.2f}s ({n_chunks} chunks)")
            results.append({
                "id": q["id"],
                "topic": q["topic"],
                "question": q["q"],
                "expected": q["expected"],
                "graphdb_ms": int(t1 * 1000),
                "graphdb_excerpt": graphdb_excerpt,
                "llm_total_s": round(t2, 2),
                "llm_chunks": n_chunks,
                "llm_first_chunk": first_chunk,
            })
        all_runs.append(results)

    results = all_runs[0]
    print("\n" + "=" * 60)
    print("  Writing report")
    print("=" * 60)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as f:
        f.write(f"# 3GPP Dashboard — Demo Results\n\n")
        f.write(f"**Generated**: {datetime.now().isoformat()}\n")
        f.write(f"**Dashboard**: {DASHBOARD}\n")
        f.write(f"**Synthetic data**: 19 specs ingested, qwen2.5:7b local LLM\n")
        f.write(f"**Runs**: {args.runs} (variance computed below)\n\n")
        f.write("---\n\n")
        f.write("## Run-by-run results (showing first run)\n\n")
        for r in results:
            f.write(f"### {r['id']}: {r['topic']}\n\n")
            f.write(f"**Question**: {r['question']}\n\n")
            f.write(f"**Expected**: {r['expected']}\n\n")
            f.write(f"**GraphDB**: {r['graphdb_ms']} ms\n\n")
            f.write(f"> {r['graphdb_excerpt'][:300]}\n\n")
            f.write(f"**LLM Wiki**: {r['llm_total_s']}s, {r['llm_chunks']} chunks\n\n")
            f.write(f"> First chunk: {r['llm_first_chunk'][:300]}\n\n")
            f.write("---\n\n")
        f.write("## Variance across runs\n\n")
        f.write("| Q | Topic | GraphDB mean (ms) | LLM mean (s) | LLM stdev (s) |\n")
        f.write("|---|-------|-------------------|--------------|---------------|\n")
        import statistics
        for i, q in enumerate(DEMO_QUESTIONS):
            graphdb_vals = [r[i]["graphdb_ms"] for r in all_runs]
            llm_vals = [r[i]["llm_total_s"] for r in all_runs]
            g_mean = statistics.mean(graphdb_vals)
            l_mean = statistics.mean(llm_vals)
            l_stdev = statistics.stdev(llm_vals) if len(llm_vals) > 1 else 0
            f.write(f"| {q['id']} | {q['topic']} | {g_mean:.0f} | {l_mean:.2f} | {l_stdev:.2f} |\n")
        f.write("\n")
    print(f"  wrote {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
