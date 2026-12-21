"""Minimal LLM client (Google Gemini REST) returning parsed JSON, with an on-disk response cache.

The cache ("cassette") makes benchmark runs reproducible and lets CI replay real-model answers for free.
The key comes from LLM_API_KEY, else GOOGLE_API_KEY / GEMINI_API_KEY in the environment; it is never logged.
"""

import hashlib
import json
import os
import threading
import time
from pathlib import Path

import httpx

from app.config import get_settings

CASSETTE = Path(__file__).resolve().parents[2] / "eval" / "results" / "llm_cassette.json"
_lock = threading.Lock()
_cache: dict | None = None


class LLMError(Exception):
    """The model could not be reached or returned unusable output. Callers fall back to a safe planner."""


def _key() -> str:
    s = get_settings()
    key = (s.llm_api_key.get_secret_value() if s.llm_api_key else "") or os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    if not key:
        raise LLMError("no LLM key: set LLM_API_KEY or GOOGLE_API_KEY")
    return key


def _load() -> dict:
    global _cache
    if _cache is None:
        _cache = json.loads(CASSETTE.read_text(encoding="utf-8")) if CASSETTE.exists() else {}
    return _cache


def enabled() -> bool:
    return get_settings().llm_provider == "gemini"


def complete_json(system: str, user: str, *, use_cache: bool = True, retries: int = 4) -> dict:
    model, temperature = get_settings().llm_model or "gemini-3.5-flash-lite", get_settings().llm_temperature
    # Temperature joins the cache key only when non-zero, so the existing temperature-0 cassette stays valid.
    key = f"{model}\n{system}\n{user}" + (f"\ntemperature={temperature}" if temperature else "")
    digest = hashlib.sha256(key.encode()).hexdigest()
    with _lock:
        if use_cache and digest in _load():
            return _load()[digest]
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {"temperature": temperature,"responseMimeType": "application/json"},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    for attempt in range(retries):
        try:
            r = httpx.post(url, json=body, headers={"x-goog-api-key": _key()}, timeout=30)
        except httpx.HTTPError as exc:
            raise LLMError(f"network error: {type(exc).__name__}") from exc
        if r.status_code in (429, 500, 503) and attempt < retries - 1:
            time.sleep(min(60, 5 * 2 ** attempt))  # free-tier rate limit or transient error
            continue
        if r.status_code != 200:
            raise LLMError(f"HTTP {r.status_code}: {r.text[:200]}")
        try:
            text = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])
            result = json.loads(text)
        except (KeyError, IndexError, ValueError) as exc:
            raise LLMError("model returned no parseable JSON") from exc
        if not isinstance(result, dict):
            raise LLMError("model returned JSON that is not an object")
        with _lock:
            _load()[digest] = result
            CASSETTE.parent.mkdir(exist_ok=True)
            CASSETTE.write_text(json.dumps(_load(), indent=1, sort_keys=True), encoding="utf-8")
        return result
    raise LLMError("rate limited after retries")
