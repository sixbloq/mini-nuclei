"""Matcher evaluation against an HTTP response."""

from __future__ import annotations

import re

from .models import Matcher, Response, TemplateRequest


def _part(response: Response, part: str) -> str:
    if part == "body":
        return response.text
    headers = "\n".join(f"{name}: {value}" for name, value in sorted(response.headers.items()))
    if part == "headers":
        return headers
    return headers + "\n\n" + response.text


def evaluate(response: Response, matcher: Matcher) -> tuple[bool, str]:
    """Return (matched, human-readable reason)."""
    if matcher.type == "status":
        matched = response.status in matcher.status
        reason = f"status {response.status}"
    elif matcher.type == "word":
        haystack = _part(response, matcher.part)
        hits = [word for word in matcher.words if word in haystack]
        matched = (
            bool(hits)
            if matcher.condition == "or"
            else len(hits) == len(matcher.words)
        )
        reason = f"palabra(s): {', '.join(hits)}" if hits else "sin palabras"
    elif matcher.type == "regex":
        haystack = _part(response, matcher.part)
        hits = [pattern for pattern in matcher.regex if re.search(pattern, haystack)]
        matched = (
            bool(hits)
            if matcher.condition == "or"
            else len(hits) == len(matcher.regex)
        )
        reason = f"regex: {', '.join(hits)}" if hits else "sin regex"
    elif matcher.type == "header":
        name = (matcher.header or "").lower()
        value = response.headers.get(name, "")
        if matcher.words:
            hits = [word for word in matcher.words if word.lower() in value.lower()]
            matched = bool(hits)
        else:
            matched = bool(value)
        reason = f"{name}: {value or '(ausente)'}"
    else:
        raise ValueError(f"matcher desconocido: {matcher.type}")

    if matcher.negative:
        matched = not matched
        reason = f"NO {reason}"
    return matched, reason


def evaluate_request(
    response: Response, request: TemplateRequest
) -> tuple[bool, str]:
    """Combine all matchers of a request with its and/or condition."""
    results = [evaluate(response, matcher) for matcher in request.matchers]
    flags = [matched for matched, _reason in results]
    if request.matchers_condition == "and":
        matched = all(flags)
    else:
        matched = any(flags)
    reasons = [reason for flag, reason in results if flag]
    return matched, "; ".join(reasons)
