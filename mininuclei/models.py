"""Data model for templates, HTTP responses and matches."""

from __future__ import annotations

from dataclasses import dataclass, field

SEVERITIES = ("info", "low", "medium", "high", "critical")
SEVERITY_RANK = {severity: index for index, severity in enumerate(SEVERITIES)}
SEVERITY_LABELS = {
    "info": "INFO",
    "low": "BAJO",
    "medium": "MEDIO",
    "high": "ALTO",
    "critical": "CRÍTICO",
}


@dataclass(frozen=True)
class Matcher:
    type: str  # status | word | regex | header
    words: tuple[str, ...] = ()
    regex: tuple[str, ...] = ()
    status: tuple[int, ...] = ()
    header: str | None = None
    condition: str = "or"  # or | and
    negative: bool = False
    part: str = "body"  # body | headers | all


@dataclass(frozen=True)
class TemplateRequest:
    method: str
    paths: tuple[str, ...]
    headers: dict[str, str] = field(default_factory=dict)
    body: str | None = None
    matchers: tuple[Matcher, ...] = ()
    matchers_condition: str = "or"
    follow_redirects: bool = True


@dataclass(frozen=True)
class Template:
    id: str
    name: str
    severity: str
    description: str
    tags: tuple[str, ...]
    requests: tuple[TemplateRequest, ...]
    source: str = ""


@dataclass(frozen=True)
class Response:
    url: str
    status: int
    reason: str
    headers: dict[str, str]
    body: bytes
    elapsed: float

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")


@dataclass(frozen=True)
class Match:
    template_id: str
    name: str
    severity: str
    target: str
    url: str
    detail: str

    def as_dict(self) -> dict:
        return {
            "template_id": self.template_id,
            "name": self.name,
            "severity": self.severity,
            "target": self.target,
            "url": self.url,
            "detail": self.detail,
        }
