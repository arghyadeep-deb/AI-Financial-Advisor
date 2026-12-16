"""Shared plumbing for the model-backed agents.

Only the flow that is identical across agents lives here: fence stripping,
parse-or-fallback, and call-or-fallback. Each agent keeps its own field
mapping (the ``on_parsed`` callback) and its own deterministic fallback.
"""
import json
from contextlib import contextmanager
from contextvars import ContextVar
from decimal import Decimal

from backend.core.money import format_inr


# Whether the current analysis run may send data to an outside model provider. Default is no:
# only the caller that has checked the user's model_inference choice may turn it on.
_MODEL_CONSENT: ContextVar[bool] = ContextVar("model_consent", default=False)


@contextmanager
def model_consent(granted: bool):
    token = _MODEL_CONSENT.set(bool(granted))
    try:
        yield
    finally:
        _MODEL_CONSENT.reset(token)


def strip_code_fences(raw: str) -> str:
    """Trim a model reply and drop any markdown fence lines around the JSON."""
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = [line for line in cleaned.split("\n") if not line.startswith("```")]
        cleaned = "\n".join(lines)
    return cleaned


def parse_json_reply(raw: str, on_parsed, fallback) -> dict:
    """Parse a JSON model reply and hand it to ``on_parsed``.

    Invalid JSON yields ``fallback()`` flagged ``parse_error`` (a degraded result).
    """
    try:
        return on_parsed(json.loads(strip_code_fences(raw)))
    except json.JSONDecodeError:
        result = fallback()
        if isinstance(result, dict):
            result["parse_error"] = True
        return result


def call_agent(llm, *, system_prompt: str, user_message: str, max_tokens: int,
               agent_name: str, parse, fallback) -> dict:
    """Call the model and ``parse(raw)``; on any failure return ``fallback()`` marked as such.

    ``llm`` is the caller's own ``call_llm`` reference so per-agent patching keeps working.
    """
    if not _MODEL_CONSENT.get():
        result = fallback()
        result["fallback_used"] = True
        result["consent_off"] = True
        return result
    try:
        raw = llm(
            system_prompt=system_prompt,
            user_message=user_message,
            max_tokens=max_tokens,
            agent_name=agent_name,
        )
        return parse(raw)
    except Exception as e:
        result = fallback()
        result["llm_error"] = str(e)
        result["fallback_used"] = True
        return result


def money(value) -> str:
    """Format a rupee amount for prompts; ``unavailable`` when unknown."""
    return "unavailable" if value is None else format_inr(int(Decimal(str(value)) * 100))
