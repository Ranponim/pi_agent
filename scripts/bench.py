"""Performance benchmark for the dashboard routes.

Run after each major change. Writes docs/performance.md with timing.
"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

DASHBOARD = "http://127.0.0.1:5001"

ROUTES = [
    ("GET", "/", "Landing page (with graph + wiki stats)"),
    ("GET", "/specs", "Specs list"),
    ("GET", "/specs/38.331", "Spec detail (NR RRC, largest)"),
    ("GET", "/specs/37.324", "Spec detail (SDAP, smallest)"),
    ("GET", "/compare", "Compare view (no q)"),
    ("GET", "/compare?q=harq", "Compare view (HARQ query)"),
    ("GET", "/concepts", "Concepts list"),
    ("GET", "/concepts/harq", "Concept detail"),
    ("GET", "/concepts?q=ldpc", "Concepts filtered"),
    ("GET", "/concepts-diff", "Concept diff (v12)"),
    ("GET", "/procedures", "Procedures list"),
    ("GET", "/procedures/PROC-38.331-5", "Procedure detail"),
    ("GET", "/graph/relationships", "Spec relationships graph"),
    ("GET", "/graph/spec/38.331", "Spec graph (v12)"),
    ("GET", "/graph/impact/REQ-38.331-5.3.5-001", "Impact analysis"),
    ("GET", "/wiki/index", "Wiki index (v12)"),
    ("GET", "/wiki/specs/38.331", "Wiki spec page"),
    ("GET", "/cypher", "Cypher demo library"),
    ("GET", "/concept-coverage", "Concept coverage (v12)"),
    ("GET", "/release-notes", "Release notes"),
    ("GET", "/sitemap-html", "Visual sitemap (v12)"),
    ("GET", "/api/specs", "JSON: all specs"),
    ("GET", "/api/concepts", "JSON: all concepts"),
    ("GET", "/api/graph.json", "JSON: full graph"),
    ("GET", "/api/summary", "JSON: summary (v12)"),
    ("GET", "/api/openapi.json", "JSON: OpenAPI spec"),
    ("GET", "/log", "Wiki log"),
    ("GET", "/health", "Health probe"),
    ("GET", "/metrics", "Prometheus metrics"),
    ("GET", "/css/tokens.css", "Static CSS"),
    ("GET", "/js/cytoscape-init.js", "Static JS"),
]


def bench(method: str, path: str, n_iter: int = 5) -> tuple[float, float, float]:
    """Run n_iter requests, return (p50, p95, max) in milliseconds."""
    samples: list[float] = []
    with httpx.Client(timeout=30.0) as client:
        for _ in range(n_iter):
            url = f"{DASHBOARD}{path}"
            start = time.perf_counter()
            try:
                resp = client.request(method, url)
                _ = resp.text
                resp.raise_for_status()
            except Exception as e:
                print(f"    ! {path}: {e}")
                continue
            elapsed_ms = (time.perf_counter() - start) * 1000
            samples.append(elapsed_ms)
    if not samples:
        return float("nan"), float("nan"), float("nan")
    samples.sort()
    p50 = samples[len(samples) // 2]
    p95 = samples[int(len(samples) * 0.95)] if len(samples) > 1 else samples[-1]
    pmax = max(samples)
    return p50, p95, pmax


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark dashboard routes")
    parser.add_argument("--iterations", type=int, default=5)
    parser.add_argument("--output", type=Path, default=Path("docs/performance.md"))
    args = parser.parse_args()

    print("=" * 60)
    print(f"  Benchmarking {len(ROUTES)} routes × {args.iterations} iterations")
    print(f"  Target: {DASHBOARD}")
    print("=" * 60)

    results = []
    for method, path, desc in ROUTES:
        p50, p95, pmax = bench(method, path, args.iterations)
        results.append((method, path, desc, p50, p95, pmax))
        print(f"  {p50:6.1f} ms (p50)  {p95:6.1f} ms (p95)  {pmax:6.1f} ms (max)  {method} {path}")

    print()
    print("Writing report...")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as f:
        f.write(f"# 3GPP Dashboard — Performance Benchmark\n\n")
        f.write(f"**Generated**: {datetime.now().isoformat()}\n")
        f.write(f"**Target**: {DASHBOARD}\n")
        f.write(f"**Iterations per route**: {args.iterations}\n")
        f.write(f"**Synthetic data**: 19 specs, 178 sections, 95 requirements, 26 wiki pages\n")
        f.write(f"**Dashboard version**: v12 (40 routes + 1 static, 31 benchmarked)\n\n")
        f.write("## Methodology\n\n")
        f.write("- Each route is hit N times sequentially\n")
        f.write("- p50 = median, p95 = 95th percentile, max = peak\n")
        f.write("- HTTP keep-alive enabled (single Client reused)\n")
        f.write("- Cold cache: not measured (would require separate process per route)\n")
        f.write("- Hardware: see VM spec in `docs/handoff.md`\n\n")
        f.write("## Results\n\n")
        f.write("| Method | Path | Description | p50 (ms) | p95 (ms) | max (ms) |\n")
        f.write("|--------|------|-------------|----------|----------|----------|\n")
        for method, path, desc, p50, p95, pmax in results:
            f.write(f"| {method} | `{path}` | {desc} | {p50:.1f} | {p95:.1f} | {pmax:.1f} |\n")
        f.write("\n## Observations\n\n")
        slow_routes = [r for r in results if r[4] > 200]
        if slow_routes:
            f.write("### Slow routes (>200ms p95)\n\n")
            for r in slow_routes:
                f.write(f"- `{r[1]}`: p95={r[4]:.1f}ms — investigate\n")
        else:
            f.write("All routes under 200ms p95. \n")
        fast_routes = [r for r in results if r[3] < 50]
        if fast_routes:
            f.write(f"\n### Fast routes (<50ms p50): {len(fast_routes)}\n\n")
        f.write("\n## v12 Success Criteria Compliance\n\n")
        f.write("- GraphDB query p95 < 100ms: ")
        graphdb_routes = [r for r in results if r[1].startswith("/specs/") or r[1] == "/specs" or "/concepts/" in r[1] or "/procedures/" in r[1]]
        if graphdb_routes:
            worst = max(r[4] for r in graphdb_routes)
            if worst < 100:
                f.write(f"✅ PASS (worst p95 = {worst:.1f}ms)\n")
            else:
                f.write(f"❌ FAIL (worst p95 = {worst:.1f}ms)\n")
        f.write("- Dashboard page load < 2s: ")
        landing = [r for r in results if r[1] == "/"][0]
        if landing[4] < 2000:
            f.write(f"✅ PASS (p95 = {landing[4]:.1f}ms)\n")
        else:
            f.write(f"❌ FAIL (p95 = {landing[4]:.1f}ms)\n")
    print(f"  wrote {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
