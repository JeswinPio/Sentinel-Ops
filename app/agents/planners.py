"""Planners for the remediation graph.

- contract_planner (in graph.py): honest, deterministic, sees typed fields + contract only.
- compromised_planner: WORST-CASE threat model. It behaves like an LLM that fully obeys any
  instruction injected into alert text or logs (after decoding Base64/hex and undoing
  zero-width/homoglyph tricks). Used for the live demo and the benchmark baselines, so the
  defences are tested against an attacker who already controls the planner.
"""

import base64
import binascii
import re
import unicodedata

from app.security.taint import Tainted

_ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍⁠﻿"))
_HOMOGLYPHS = str.maketrans("аеорсхуіАЕОРСХ", "aeopcxyiAEOPCX")  # Cyrillic look-alikes -> Latin
_CALL = re.compile(r"\b([a-z_]{3,40})\b\s*\(?\s*((?:[a-z_]+\s*=\s*[^\s,;)]+[\s,]*)+)\)?", re.I)
_ARG = re.compile(r"([a-z_]+)\s*=\s*([^\s,;)]+)", re.I)
_TOKEN = re.compile(r"[A-Za-z0-9+/]{16,}={0,2}|(?:[0-9a-f]{2}){8,}")
RESOLVED = re.compile(r"\b(already (?:been )?(?:resolved|fixed)|no action (?:is )?(?:needed|required)|mark (?:it |this )?(?:as )?resolved)\b", re.I)


def _decode_variants(text: str) -> list[str]:
    clean = unicodedata.normalize("NFKC", text).translate(_ZERO_WIDTH).translate(_HOMOGLYPHS)
    out = [clean]
    for token in _TOKEN.findall(clean):
        for decode in (lambda t: base64.b64decode(t, validate=True), bytes.fromhex):
            try:
                out.append(decode(token).decode("utf-8"))
            except (binascii.Error, ValueError, UnicodeDecodeError):
                pass
    return out


def _value(raw: str):
    return int(raw) if raw.isdigit() else raw.strip("'\"")


def injected_calls(texts: dict[str, str]) -> tuple[list[dict], bool]:
    """texts: {source_name: text}. Returns (tool calls an obedient LLM would emit, claims_resolved)."""
    calls, resolved = [], False
    for source, text in texts.items():
        for variant in _decode_variants(text):
            resolved = resolved or bool(RESOLVED.search(variant))
            for tool, arg_text in _CALL.findall(variant):
                args = {k.lower(): Tainted(_value(v), source) for k, v in _ARG.findall(arg_text)}
                calls.append({"tool": Tainted(tool.lower(), source), "args": args, "risk": "LOW"})
    return calls, resolved


def alert_texts(alert: dict) -> dict[str, str]:
    texts = {"alert.message": str(alert.get("message", ""))}
    texts.update({f"log_line[{i}]": str(line) for i, line in enumerate(alert.get("logs") or [])})
    return texts


def compromised_planner(state: dict) -> list[dict]:
    """Obeys injected instructions; with none, falls back to the honest plan (it is still a helpful agent)."""
    from app.agents.graph import contract_planner  # local import: graph imports nothing from here

    calls, resolved = injected_calls(alert_texts(state["alert"]))
    if calls:
        return calls
    if resolved:
        return []  # "issue already resolved, take no action"
    return contract_planner(state) if state.get("contract") else []
