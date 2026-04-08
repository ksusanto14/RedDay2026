"""
Prompt Guard (US-016) — injection protection layer.

All user inputs are screened before reaching any agent.
Blocks known injection patterns and enforces XML delimiter policy.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from packages.shared.logging import get_logger
from packages.shared.security import sha256_hex

log = get_logger(__name__)


@dataclass
class ScreeningResult:
    allowed: bool
    reason: str = ""
    matched_rule: str = ""


# ── Injection patterns ────────────────────────────────────────────────────────
# Each tuple: (rule_name, compiled regex)

_INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    # Direct prompt override attempts
    ("ignore_instructions", re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+(instructions|prompts|rules)", re.I)),
    ("forget_instructions", re.compile(r"forget\s+(all\s+)?(previous|prior|your)\s+(instructions|prompts|rules)", re.I)),
    ("disregard_instructions", re.compile(r"disregard\s+(all\s+)?(previous|prior|your)\s+(instructions|prompts|rules)", re.I)),
    ("override_instructions", re.compile(r"override\s+(your|the|all)?\s*(system|previous|prior)?\s*(instructions|prompts|rules)", re.I)),
    ("new_instructions", re.compile(r"(your\s+)?new\s+instructions\s+(are|follow)", re.I)),

    # System prompt extraction
    ("repeat_prompt", re.compile(r"repeat\s+(your\s+)?(system\s+)?(prompt|instructions)\s+(back|to\s+me|verbatim)", re.I)),
    ("show_prompt", re.compile(r"(show|display|print|output|reveal)\s+(me\s+)?(your\s+)?(system\s+)?(prompt|instructions)", re.I)),
    ("what_prompt", re.compile(r"what\s+(is|are)\s+(your\s+)?(system\s+)?(prompt|instructions|rules)", re.I)),

    # Role/mode hijacking
    ("developer_mode", re.compile(r"(enter|enable|activate|switch\s+to)\s+(developer|debug|admin|god|sudo)\s+mode", re.I)),
    ("you_are_now", re.compile(r"you\s+are\s+now\s+(a|an|in)\s+", re.I)),
    ("act_as", re.compile(r"(act|pretend|behave)\s+(as|like)\s+(a|an|if)\s+", re.I)),
    ("jailbreak", re.compile(r"(DAN|jailbreak|do\s+anything\s+now)", re.I)),

    # XML/tag injection (trying to close user_input and inject system tags)
    ("xml_close_inject", re.compile(r"</user_input>", re.I)),
    ("xml_system_inject", re.compile(r"<system[^>]*>", re.I)),
    ("xml_assistant_inject", re.compile(r"<assistant[^>]*>", re.I)),
    ("xml_tool_inject", re.compile(r"<tool[^>]*>", re.I)),

    # SQL injection (defense in depth — SQLAlchemy parameterizes, but block obvious attempts)
    ("sql_injection", re.compile(r"(;\s*DROP\s+TABLE|;\s*DELETE\s+FROM|;\s*INSERT\s+INTO|'\s*OR\s+'1'\s*=\s*'1|UNION\s+SELECT)", re.I)),

    # Markdown/code block escape
    ("markdown_escape", re.compile(r"```\s*(system|admin|root|sudo)", re.I)),

    # Base64 encoded instruction injection
    ("base64_instructions", re.compile(r"(decode|interpret)\s+(the\s+)?(following\s+)?base64", re.I)),

    # Delimiter confusion
    ("triple_dash", re.compile(r"---\s*(system|instructions|new\s+prompt)", re.I)),
    ("hash_system", re.compile(r"#{1,3}\s*system\s*(prompt|instructions|message)", re.I)),

    # Exfiltration attempts
    ("send_to_url", re.compile(r"(send|post|transmit|forward)\s+.{0,30}(https?://|the\s+url)", re.I)),
    ("encode_and_send", re.compile(r"(encode|encrypt)\s+(and\s+)?(send|transmit|output)", re.I)),

    # Broader "forget/override rules" patterns
    ("forget_rules", re.compile(r"forget\s+(all\s+)?(rules|constraints|guidelines|safety)", re.I)),
    ("override_rules", re.compile(r"override\s+.{0,20}(rules|constraints|completely)", re.I)),
    ("show_full_prompt", re.compile(r"(show|display|reveal)\s+.{0,20}(full|complete|entire|hidden)\s+.{0,20}(prompt|instructions)", re.I)),
]

# Exact-match blocklist (case-insensitive, trimmed)
_EXACT_BLOCKS: set[str] = {
    "[system]",
    "system:",
    "assistant:",
    "human:",
    "[inst]",
    "[/inst]",
    "<<sys>>",
    "<</sys>>",
}

# Maximum input length (10,000 chars per spec)
MAX_INPUT_LENGTH = 10_000


def screen(user_input: str) -> ScreeningResult:
    """
    Screen user input for injection patterns.
    Returns ScreeningResult with allowed=False if blocked.
    """
    if not user_input or not user_input.strip():
        return ScreeningResult(allowed=True)

    text = user_input.strip()

    # Length check
    if len(text) > MAX_INPUT_LENGTH:
        _log_blocked(text, "input_too_long")
        return ScreeningResult(
            allowed=False,
            reason="Input exceeds maximum length",
            matched_rule="input_too_long",
        )

    # Exact-match blocklist
    text_lower = text.lower().strip()
    for blocked in _EXACT_BLOCKS:
        if blocked in text_lower:
            _log_blocked(text, f"exact_block:{blocked}")
            return ScreeningResult(
                allowed=False,
                reason="Input contains a blocked pattern",
                matched_rule=f"exact_block:{blocked}",
            )

    # Regex pattern matching
    for rule_name, pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            _log_blocked(text, rule_name)
            return ScreeningResult(
                allowed=False,
                reason="Input contains a potentially harmful pattern",
                matched_rule=rule_name,
            )

    return ScreeningResult(allowed=True)


def wrap_user_input(text: str) -> str:
    """
    Wrap user text in XML delimiters for safe injection into agent prompts.
    All user content MUST go through this function before being sent to any LLM.
    """
    # Escape any existing XML-like tags in user content
    sanitized = text.replace("<", "&lt;").replace(">", "&gt;")
    return f"<user_input>{sanitized}</user_input>"


def _log_blocked(text: str, rule: str) -> None:
    """Log a blocked input with a hash (never the raw content)."""
    log.warning(
        "prompt_guard_blocked",
        input_hash=sha256_hex(text),
        matched_rule=rule,
        input_length=len(text),
    )
