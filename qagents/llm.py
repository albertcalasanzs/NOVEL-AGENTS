"""Client for the local MTPLX server (OpenAI-compatible)."""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

import httpx

from .config import MODES, Mode, settings

log = logging.getLogger("qagents.llm")


class LLMError(RuntimeError):
    pass


def _client() -> httpx.AsyncClient:
    s = settings()
    return httpx.AsyncClient(
        base_url=s.llm_base_url,
        headers={"Authorization": f"Bearer {s.api_key}"},
        timeout=httpx.Timeout(s.request_timeout, connect=10.0),
    )


async def complete(
    *,
    system: str,
    user: str,
    mode: str | Mode = "analytic",
    max_tokens: int | None = None,
    stop: list[str] | None = None,
) -> str:
    m = MODES[mode] if isinstance(mode, str) else mode
    s = settings()
    payload: dict[str, Any] = {
        "model": s.llm_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": m.temperature,
        "top_p": m.top_p,
        "max_tokens": max_tokens or m.max_tokens,
        "stream": False,
    }
    if stop:
        payload["stop"] = stop
    # MTPLX Chat Completions accepts these as top-level request fields.
    payload["enable_thinking"] = m.thinking is not None
    if m.thinking is not None:
        payload["reasoning_effort"] = m.thinking
    # Grammar-constrained decoding is strictly better than asking nicely, but MTPLX
    # only offers it when llguidance is installed and refuses (400) otherwise rather
    # than silently returning unconstrained text. So it is opt-in: set QA_JSON_MODE=1
    # once `llguidance` is present in the server's environment.
    if m.json and os.environ.get("QA_JSON_MODE", "0") == "1":
        payload["response_format"] = {"type": "json_object"}

    async with _client() as c:
        r = await c.post("/chat/completions", json=payload)
        if r.status_code >= 400:
            raise LLMError(f"{r.status_code}: {r.text[:400]}")
        data = r.json()
    try:
        choice = data["choices"][0]
        content = choice["message"].get("content") or ""
    except (KeyError, IndexError) as e:  # pragma: no cover
        raise LLMError(f"unexpected response shape: {json.dumps(data)[:400]}") from e
    if not content and choice.get("finish_reason") == "length":
        # Thinking consumed the whole budget. Silently returning "" would surface
        # downstream as a mysterious empty analysis, so name the actual cause.
        used = (data.get("usage") or {}).get("completion_tokens_details", {})
        raise LLMError(
            f"model produced only reasoning tokens ({used.get('reasoning_tokens')}) "
            f"and hit the {payload['max_tokens']}-token ceiling before answering. "
            "Raise max_tokens or lower Mode.thinking for this task."
        )
    return content


_FENCE = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$", re.MULTILINE)


def parse_json(text: str) -> Any:
    """Best-effort JSON recovery.

    Local models in JSON mode still occasionally wrap output in fences or emit a
    preamble. Recovering is cheaper and less annoying than a retry, so try hard
    before giving up.
    """
    t = _FENCE.sub("", text).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    # Fall back to the outermost balanced {...} or [...] span.
    for opener, closer in (("{", "}"), ("[", "]")):
        i, j = t.find(opener), t.rfind(closer)
        if i != -1 and j > i:
            try:
                return json.loads(t[i : j + 1])
            except json.JSONDecodeError:
                continue
    raise LLMError(f"could not parse JSON from model output: {t[:300]}")


JSON_ONLY = (
    "\n\n# OUTPUT FORMAT\n\nReply with a single valid JSON object and nothing else. "
    "No prose before or after it, no markdown code fences. Start with { and end with }. "
    "Every string must be valid JSON: escape internal quotes, and never emit a raw "
    "newline inside a string value."
)


async def complete_json(
    *, system: str, user: str, mode: str | Mode = "analytic", retries: int = 1
) -> Any:
    if os.environ.get("QA_JSON_MODE", "0") != "1":
        system = system + JSON_ONLY
    last: Exception | None = None
    for attempt in range(retries + 1):
        raw = await complete(system=system, user=user, mode=mode)
        try:
            return parse_json(raw)
        except LLMError as e:
            last = e
            log.warning("JSON parse failed (attempt %d/%d)", attempt + 1, retries + 1)
            user = (
                user
                + "\n\nYour previous reply was not valid JSON. Reply with the JSON "
                "object ONLY — no prose, no code fences."
            )
    raise last  # type: ignore[misc]


async def health() -> dict[str, Any]:
    async with _client() as c:
        r = await c.get("/models")
        r.raise_for_status()
        return r.json()
