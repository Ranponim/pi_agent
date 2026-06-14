"""
Minimal in-house Pi agent (reference implementation).

NOTE: As of v12, the production dashboard uses `dashboard/services/llm_client.py`
for LLM streaming. This runner is kept as a reference / standalone CLI for
offline LLM calls (e.g., bulk wiki generation outside the dashboard).

Reads a prompt file + optional context files, calls Ollama /api/generate
(streamed), and writes the response to a target file.

Endpoint and model are configured via environment variables:
  OLLAMA_ENDPOINT — e.g. http://192.168.1.100:11434
  OLLAMA_MODEL    — e.g. qwen3:30b-a3b

Usage:
    python -m pi-agent.runner \\
        --prompt pi-agent/prompts/ingest_spec.md \\
        --context raw/38-series/38.331/g61.md \\
        --output llm-wiki/specs/38.331.md
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Iterator

import httpx


def _load_dotenv() -> None:
    """Load .env from project root if python-dotenv is available."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    project_root = Path(__file__).parent.parent
    env_path = project_root / ".env"
    if env_path.is_file():
        load_dotenv(env_path)


# ─── Config from env ──────────────────────────────────────────
def get_endpoint() -> str:
    ep = os.environ.get("OLLAMA_ENDPOINT", "")
    if not ep or "CHANGE-ME" in ep:
        print("ERROR: OLLAMA_ENDPOINT not set in environment (.env)", file=sys.stderr)
        sys.exit(1)
    return ep.rstrip("/")


def get_model() -> str:
    return os.environ.get("OLLAMA_MODEL", "qwen3:30b-a3b")


# ─── Ollama client ───────────────────────────────────────────
def stream_generate(
    endpoint: str,
    model: str,
    prompt: str,
    *,
    timeout: float = 600.0,
) -> Iterator[str]:
    """Stream tokens from Ollama /api/generate. Yields decoded text chunks."""
    url = f"{endpoint}/api/generate"
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": True,
        "options": {
            "temperature": 0.2,  # low for factual/wiki work
            "top_p": 0.9,
        },
    }
    with httpx.stream("POST", url, json=payload, timeout=timeout) as resp:
        resp.raise_for_status()
        for line in resp.iter_lines():
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "error" in obj:
                raise RuntimeError(f"Ollama error: {obj['error']}")
            chunk = obj.get("response", "")
            if chunk:
                yield chunk
            if obj.get("done"):
                break


def generate_blocking(
    endpoint: str,
    model: str,
    prompt: str,
    *,
    timeout: float = 600.0,
) -> str:
    """One-shot generate (non-streamed). Returns full text."""
    url = f"{endpoint}/api/generate"
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.2, "top_p": 0.9},
    }
    resp = httpx.post(url, json=payload, timeout=timeout)
    resp.raise_for_status()
    return resp.json().get("response", "")


# ─── CLI ──────────────────────────────────────────────────────
def build_prompt(prompt_path: Path, context_paths: list[Path]) -> str:
    """Load prompt template + optional context files into a single string."""
    parts = [f"# Instructions\n\n{prompt_path.read_text(encoding='utf-8')}\n"]
    if context_paths:
        parts.append("\n# Context\n")
        for cp in context_paths:
            parts.append(f"\n## {cp}\n```\n{cp.read_text(encoding='utf-8')}\n```\n")
    return "\n".join(parts)


def atomic_write(target: Path, content: str) -> None:
    """Write to target atomically (write to .tmp then rename)."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(target)


def cmd_run(args: argparse.Namespace) -> int:
    endpoint = get_endpoint()
    model = args.model or get_model()

    prompt_path = Path(args.prompt)
    if not prompt_path.is_file():
        print(f"ERROR: prompt file not found: {prompt_path}", file=sys.stderr)
        return 1
    context_paths = [Path(p) for p in (args.context or [])]
    for cp in context_paths:
        if not cp.is_file():
            print(f"ERROR: context file not found: {cp}", file=sys.stderr)
            return 1

    full_prompt = build_prompt(prompt_path, context_paths)

    print(f"[pi-agent] endpoint={endpoint} model={model}", file=sys.stderr)
    print(f"[pi-agent] prompt={prompt_path} contexts={len(context_paths)}", file=sys.stderr)
    if args.dry_run:
        print(full_prompt[:500] + "\n... [truncated]")
        return 0

    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    if args.append and target.exists():
        # Prepend existing content as context
        full_prompt = f"# Existing content\n```\n{target.read_text(encoding='utf-8')}\n```\n\n{full_prompt}"

    start = time.time()
    chunks: list[str] = []
    first_token_at: float | None = None
    try:
        for chunk in stream_generate(endpoint, model, full_prompt, timeout=args.timeout):
            if first_token_at is None:
                first_token_at = time.time() - start
                print(f"[pi-agent] first token at {first_token_at:.2f}s", file=sys.stderr)
            chunks.append(chunk)
            if args.verbose:
                print(chunk, end="", flush=True)
    except httpx.HTTPError as e:
        print(f"ERROR: HTTP error: {e}", file=sys.stderr)
        return 2
    except RuntimeError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 3

    full_response = "".join(chunks)
    atomic_write(target, full_response)
    elapsed = time.time() - start
    print(
        f"[pi-agent] done: {len(full_response)} chars in {elapsed:.2f}s "
        f"({len(chunks)} chunks, first_token={first_token_at:.2f}s) -> {target}",
        file=sys.stderr,
    )
    return 0


def cmd_health(args: argparse.Namespace) -> int:
    """Check that the VM Ollama endpoint is reachable and the model is loaded."""
    endpoint = get_endpoint()
    model = args.model or get_model()
    try:
        resp = httpx.get(f"{endpoint}/api/tags", timeout=10.0)
        resp.raise_for_status()
        tags = resp.json().get("models", [])
        names = [t.get("name", "") for t in tags]
        print(f"endpoint={endpoint} models={names}")
        if model not in names and not any(n.startswith(model + ":") for n in names):
            print(f"WARNING: {model!r} not in available models", file=sys.stderr)
            return 1
        return 0
    except httpx.HTTPError as e:
        print(f"ERROR: cannot reach {endpoint}: {e}", file=sys.stderr)
        return 2


def cmd_smoke(args: argparse.Namespace) -> int:
    """Send a tiny prompt to verify the full stack works."""
    endpoint = get_endpoint()
    model = args.model or get_model()
    prompt = "Reply with exactly: OK"
    print(f"[smoke] {endpoint} model={model}", file=sys.stderr)
    try:
        text = generate_blocking(endpoint, model, prompt, timeout=60.0)
        print(f"[smoke] response: {text!r}")
        return 0 if "OK" in text else 1
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


def main() -> int:
    _load_dotenv()
    parser = argparse.ArgumentParser(description="Minimal in-house Pi agent")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="Run an LLM task with prompt + context → output file")
    p_run.add_argument("--prompt", required=True, help="Path to prompt .md file")
    p_run.add_argument("--context", action="append", default=[], help="Path to context file (repeatable)")
    p_run.add_argument("--output", required=True, help="Path to write response to")
    p_run.add_argument("--model", help="Override OLLAMA_MODEL")
    p_run.add_argument("--append", action="store_true", help="Prepend existing target content as context")
    p_run.add_argument("--timeout", type=float, default=600.0, help="HTTP timeout (s)")
    p_run.add_argument("--dry-run", action="store_true", help="Print prompt, do not call LLM")
    p_run.add_argument("--verbose", action="store_true", help="Stream tokens to stdout as they arrive")
    p_run.set_defaults(func=cmd_run)

    p_health = sub.add_parser("health", help="Check endpoint + model availability")
    p_health.add_argument("--model", help="Override OLLAMA_MODEL")
    p_health.set_defaults(func=cmd_health)

    p_smoke = sub.add_parser("smoke", help="Send 'Reply with OK' to verify stack")
    p_smoke.add_argument("--model", help="Override OLLAMA_MODEL")
    p_smoke.set_defaults(func=cmd_smoke)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
