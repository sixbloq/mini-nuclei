"""Template loading, validation and filtering."""

from __future__ import annotations

from pathlib import Path

import yaml

from .models import SEVERITIES, Matcher, Template, TemplateRequest


class TemplateError(ValueError):
    """Invalid or unreadable template."""


def load_templates(paths: list[Path]) -> list[Template]:
    """Load every .yaml/.yml file from files and directories."""
    files: list[Path] = []
    for path in paths:
        if path.is_dir():
            files.extend(sorted(path.glob("*.yaml")))
            files.extend(sorted(path.glob("*.yml")))
        elif path.is_file():
            files.append(path)
        else:
            raise TemplateError(f"no existe la ruta de plantillas: {path}")

    templates: list[Template] = []
    seen: set[str] = set()
    for file in files:
        try:
            data = yaml.safe_load(file.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as error:
            raise TemplateError(f"{file}: {error}") from error
        template = parse_template(data, source=str(file))
        if template.id in seen:
            continue
        seen.add(template.id)
        templates.append(template)
    if not templates:
        raise TemplateError(f"no se encontró ninguna plantilla en: {', '.join(map(str, paths))}")
    return templates


def parse_template(data: object, source: str = "<memory>") -> Template:
    if not isinstance(data, dict):
        raise TemplateError(f"{source}: la plantilla debe ser un mapa YAML")

    template_id = str(data.get("id") or "").strip()
    if not template_id:
        raise TemplateError(f"{source}: falta 'id'")

    info = data.get("info") or {}
    if not isinstance(info, dict):
        raise TemplateError(f"{source}: 'info' debe ser un mapa")
    severity = str(info.get("severity", "info")).lower()
    if severity not in SEVERITIES:
        raise TemplateError(f"{source}: severidad inválida {severity!r}")

    requests_data = data.get("requests")
    if not isinstance(requests_data, list) or not requests_data:
        raise TemplateError(f"{source}: falta la lista 'requests'")
    requests = tuple(
        _parse_request(item, source) for item in requests_data
    )

    tags = info.get("tags") or []
    if isinstance(tags, str):
        tags = [tag.strip() for tag in tags.split(",") if tag.strip()]

    return Template(
        id=template_id,
        name=str(info.get("name") or template_id),
        severity=severity,
        description=str(info.get("description") or ""),
        tags=tuple(str(tag) for tag in tags),
        requests=requests,
        source=source,
    )


def _parse_request(data: object, source: str) -> TemplateRequest:
    if not isinstance(data, dict):
        raise TemplateError(f"{source}: cada petición debe ser un mapa")

    method = str(data.get("method", "GET")).upper()
    paths = data.get("paths") or data.get("path") or ["/"]
    if isinstance(paths, str):
        paths = [paths]
    if not isinstance(paths, list) or not paths:
        raise TemplateError(f"{source}: 'paths' debe ser una lista no vacía")

    matchers_data = data.get("matchers")
    if not isinstance(matchers_data, list) or not matchers_data:
        raise TemplateError(f"{source}: cada petición necesita 'matchers'")
    matchers = tuple(_parse_matcher(item, source) for item in matchers_data)

    condition = str(data.get("matchers_condition", "or")).lower()
    if condition not in {"and", "or"}:
        raise TemplateError(f"{source}: matchers_condition debe ser 'and' u 'or'")

    headers = data.get("headers") or {}
    if not isinstance(headers, dict):
        raise TemplateError(f"{source}: 'headers' debe ser un mapa")

    return TemplateRequest(
        method=method,
        paths=tuple(str(path) for path in paths),
        headers={str(key): str(value) for key, value in headers.items()},
        body=data.get("body"),
        matchers=matchers,
        matchers_condition=condition,
        follow_redirects=bool(data.get("follow_redirects", True)),
    )


def _parse_matcher(data: object, source: str) -> Matcher:
    if not isinstance(data, dict):
        raise TemplateError(f"{source}: cada matcher debe ser un mapa")
    matcher_type = str(data.get("type", "")).lower()
    if matcher_type not in {"status", "word", "regex", "header"}:
        raise TemplateError(f"{source}: tipo de matcher no soportado {matcher_type!r}")

    words = tuple(str(word) for word in data.get("words", []) or [])
    regex = tuple(str(pattern) for pattern in data.get("regex", []) or [])
    status = tuple(int(code) for code in data.get("status", []) or [])
    header = data.get("header")
    condition = str(data.get("condition", "or")).lower()
    part = str(data.get("part", "body")).lower()

    if matcher_type == "status" and not status:
        raise TemplateError(f"{source}: el matcher status necesita 'status'")
    if matcher_type in {"word", "regex"} and not (words or regex):
        raise TemplateError(f"{source}: el matcher {matcher_type} necesita 'words' o 'regex'")
    if matcher_type == "header" and not header:
        raise TemplateError(f"{source}: el matcher header necesita 'header'")
    if condition not in {"and", "or"}:
        raise TemplateError(f"{source}: 'condition' debe ser 'and' u 'or'")
    if part not in {"body", "headers", "all"}:
        raise TemplateError(f"{source}: 'part' debe ser body, headers o all")

    return Matcher(
        type=matcher_type,
        words=words,
        regex=regex,
        status=status,
        header=str(header) if header else None,
        condition=condition,
        negative=bool(data.get("negative", False)),
        part=part,
    )


def filter_templates(
    templates: list[Template],
    severities: set[str] | None = None,
    tags: set[str] | None = None,
    exclude_tags: set[str] | None = None,
) -> list[Template]:
    selected = []
    for template in templates:
        if severities and template.severity not in severities:
            continue
        template_tags = {tag.lower() for tag in template.tags}
        if tags and not (template_tags & tags):
            continue
        if exclude_tags and (template_tags & exclude_tags):
            continue
        selected.append(template)
    return selected
