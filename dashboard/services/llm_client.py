"""LLM client wrapper. Streams HTML chunks from the Ollama endpoint (VM or local)."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Iterator

import httpx

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent.parent.parent / ".env")
except ImportError:
    pass

OLLAMA_ENDPOINT = os.environ.get("OLLAMA_ENDPOINT", "")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen3:30b-a3b")


def get_config() -> tuple[str, str]:
    return OLLAMA_ENDPOINT, OLLAMA_MODEL


def stream_chat(prompt: str, *, model: str | None = None, timeout: float = 600.0) -> Iterator[str]:
    """Yield text chunks from Ollama /api/chat (newer Ollama API).

    Falls back to /api/generate if /api/chat returns 404.
    """
    endpoint, default_model = get_config()
    if not endpoint:
        yield "[error: OLLAMA_ENDPOINT not configured in .env]"
        return
    use_model = model or default_model
    base = endpoint.rstrip("/")

    chat_payload = {
        "model": use_model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": True,
        "options": {"temperature": 0.2, "top_p": 0.9},
    }
    try:
        with httpx.stream("POST", f"{base}/api/chat", json=chat_payload, timeout=timeout) as resp:
            if resp.status_code == 404:
                gen_payload = {
                    "model": use_model,
                    "prompt": prompt,
                    "stream": True,
                    "options": {"temperature": 0.2, "top_p": 0.9},
                }
                with httpx.stream("POST", f"{base}/api/generate", json=gen_payload, timeout=timeout) as resp2:
                    resp2.raise_for_status()
                    yield from _iter_lines(resp2)
            else:
                resp.raise_for_status()
                yield from _iter_lines(resp)
    except httpx.HTTPError as e:
        yield f"[error: {type(e).__name__}: {e}]"


def _iter_lines(resp: httpx.Response) -> Iterator[str]:
    """Yield text chunks from a streaming Ollama response (either /api/chat or /api/generate)."""
    for line in resp.iter_lines():
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if "error" in obj:
            yield f"[error: {obj['error']}]"
            return
        if "message" in obj and isinstance(obj["message"], dict):
            chunk = obj["message"].get("content", "")
        else:
            chunk = obj.get("response", "")
        if chunk:
            yield chunk
        if obj.get("done"):
            break


def generate_blocking(prompt: str, *, model: str | None = None, timeout: float = 600.0) -> str:
    endpoint, default_model = get_config()
    if not endpoint:
        return "[error: OLLAMA_ENDPOINT not configured]"
    use_model = model or default_model
    base = endpoint.rstrip("/")
    for path, payload in [
        ("/api/chat", {"model": use_model, "messages": [{"role": "user", "content": prompt}], "stream": False}),
        ("/api/generate", {"model": use_model, "prompt": prompt, "stream": False}),
    ]:
        try:
            r = httpx.post(f"{base}{path}", json=payload, timeout=timeout)
            if r.status_code == 200:
                body = r.json()
                if "message" in body:
                    return body["message"].get("content", "")
                return body.get("response", "")
        except httpx.HTTPError:
            continue
    return "[error: both /api/chat and /api/generate failed]"
