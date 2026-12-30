"""Structured JSON logging with PII redaction and Intent vs. Outcome capture."""

import json
import logging
import re
from datetime import datetime, timezone
from typing import Any

# Regex patterns for synthetic/parent PII scrubbing
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b")
_SCHOOL_RE = re.compile(
    r"\b[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*\s+"
    r"(?:Elementary|Middle|High|Prep|Charter)\s+School\b"
)
_CHILD_NAME_INTRO_RE = re.compile(
    r"\b(?:[Mm]y\s+(?:\d{1,2}-year-old\s+(?:(?:son|daughter|kid|child)\s+)?|(?:son|daughter|kid|child)\s+))"
    r"([A-Z][a-z]+)\b"
)
_LOCATION_RE = re.compile(
    r"\b\d{1,5}\s+[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*\s+"
    r"(?:St|Street|Ave|Avenue|Rd|Road|Blvd|Boulevard|Ln|Lane|Dr|Drive)\b"
)


def redact_pii(text: str) -> str:
    """Scrub child names, school names, locations, emails, and phones from text."""
    if not text:
        return text
    scrubbed = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    scrubbed = _PHONE_RE.sub("[REDACTED_PHONE]", scrubbed)
    scrubbed = _SCHOOL_RE.sub("[REDACTED_SCHOOL]", scrubbed)
    scrubbed = _LOCATION_RE.sub("[REDACTED_LOCATION]", scrubbed)
    scrubbed = _CHILD_NAME_INTRO_RE.sub(
        lambda m: m.group(0).replace(m.group(1), "[REDACTED_CHILD_NAME]"),
        scrubbed,
    )
    return scrubbed


def redact_payload(data: Any) -> Any:
    """Recursively redact PII across dicts, lists, and strings."""
    if isinstance(data, str):
        return redact_pii(data)
    if isinstance(data, list):
        return [redact_payload(item) for item in data]
    if isinstance(data, dict):
        return {k: redact_payload(v) for k, v in data.items()}
    return data


class JsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON with PII scrubbed."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_pii(record.getMessage()),
        }
        extra_fields = getattr(record, "structured_fields", None)
        if isinstance(extra_fields, dict):
            payload.update(redact_payload(extra_fields))
        return json.dumps(payload, default=str)


def get_structured_logger(name: str = "meal_planner") -> logging.Logger:
    """Return a configured JSON logger."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


def log_intent(
    logger: logging.Logger,
    actor: str,
    action: str,
    details: dict[str, Any] | None = None,
) -> None:
    """Record an agent or tool's intended action before execution."""
    logger.info(
        f"INTENT {actor}.{action}",
        extra={
            "structured_fields": {
                "event_type": "intent",
                "actor": actor,
                "action": action,
                "details": details or {},
            }
        },
    )


def log_outcome(
    logger: logging.Logger,
    actor: str,
    action: str,
    status: str,
    details: dict[str, Any] | None = None,
) -> None:
    """Record the actual outcome after an agent or tool finishes executing."""
    logger.info(
        f"OUTCOME {actor}.{action} -> {status}",
        extra={
            "structured_fields": {
                "event_type": "outcome",
                "actor": actor,
                "action": action,
                "status": status,
                "details": details or {},
            }
        },
    )
