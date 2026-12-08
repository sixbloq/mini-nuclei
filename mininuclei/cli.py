"""Command-line interface for mini-Nuclei."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from .engine import ScanOptions, scan
from .models import SEVERITY_LABELS, SEVERITY_RANK, Match
from .templates import TemplateError, filter_templates, load_templates

DEFAULT_TEMPLATES = Path(__file__).resolve().parent / "templates"


def _comma_list(value: str | None) -> set[str] | None:
    if not value:
        return None
    items = {item.strip().lower() for item in value.split(",") if item.strip()}
    return items or None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mininuclei",
        description=(
            "Mini-Nuclei: escáner web basado en plantillas YAML al estilo Nuclei "
            "(status, palabra, regex y cabecera)."
        ),
        epilog=(
            "Ejemplos:\n"
            "  python -m mininuclei -u http://127.0.0.1:8000\n"
            "  python -m mininuclei -u https://ejemplo.com -s high,critical\n"
            "  python -m mininuclei -l objetivos.txt --tags exposure --json salida.json\n"
            "  python -m mininuclei -u http://host -t mis-plantillas/ --list-templates\n\n"
            "Escanea solo sitios que te pertenezcan o para los que tengas autorización."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("targets", nargs="*", metavar="URL", help="URL(s) objetivo")
    parser.add_argument(
        "-u", "--url", action="append", default=[], metavar="URL", help="objetivo (repetible)"
    )
    parser.add_argument(
        "-l", "--targets-file", metavar="ARCHIVO", help="archivo con un objetivo por línea"
    )
    parser.add_argument(
        "-t",
        "--templates",
        action="append",
        default=[],
        metavar="RUTA",
        help="plantilla .yaml o directorio (repetible; por defecto las incluidas)",
    )
    parser.add_argument(
        "-s", "--severity", metavar="LISTA", help="filtrar: info,low,medium,high,critical"
    )
    parser.add_argument("--tags", metavar="LISTA", help="solo plantillas con estas etiquetas")
    parser.add_argument("--exclude-tags", metavar="LISTA", help="excluir plantillas con estas etiquetas")
    parser.add_argument(
        "-c", "--concurrency", type=int, default=10, help="objetivos en paralelo (por defecto 10)"
    )
    parser.add_argument(
        "--timeout", type=float, default=10.0, help="timeout por petición en segundos (por defecto 10)"
    )
    parser.add_argument(
        "-H",
        "--header",
        action="append",
        default=[],
        metavar="'Clave: Valor'",
        help="cabecera extra (repetible)",
    )
    parser.add_argument("--insecure", action="store_true", help="no verificar certificados TLS")
    parser.add_argument(
        "--rate-limit", type=float, metavar="N", help="máximo de peticiones por segundo"
    )
    parser.add_argument("--user-agent", default="mininuclei/0.1", help="User-Agent")
    parser.add_argument("--json", metavar="ARCHIVO", help="guardar los resultados en JSON")
    parser.add_argument("--silent", action="store_true", help="mostrar solo los hallazgos")
    parser.add_argument("--debug", action="store_true", help="mostrar cada petición en stderr")
    parser.add_argument(
        "--list-templates",
        action="store_true",
        help="listar las plantillas disponibles y salir",
    )
    return parser


def _parse_headers(values: list[str]) -> dict[str, str]:
    headers: dict[str, str] = {}
    for value in values:
        if ":" not in value:
            raise ValueError(f"cabecera inválida {value!r} (formato 'Clave: Valor')")
        name, _, header_value = value.partition(":")
        headers[name.strip()] = header_value.strip()
    return headers


def _collect_targets(args: argparse.Namespace, parser: argparse.ArgumentParser) -> list[str]:
    targets = list(args.targets) + list(args.url)
    if args.targets_file:
        try:
            lines = Path(args.targets_file).read_text(encoding="utf-8").splitlines()
        except OSError as error:
            parser.error(f"no se pudo leer {args.targets_file}: {error}")
        targets.extend(
            line.strip()
            for line in lines
            if line.strip() and not line.strip().startswith("#")
        )
    if not targets and not sys.stdin.isatty():
        targets = [
            line.strip()
            for line in sys.stdin
            if line.strip() and not line.strip().startswith("#")
        ]

    normalized: list[str] = []
    for target in targets:
        if "://" not in target:
            target = "http://" + target
        if target not in normalized:
            normalized.append(target)
    if not normalized:
        parser.error("no hay objetivos: pasa URLs, usa -l o stdin")
    return normalized


def _print_match(match: Match) -> None:
    label = SEVERITY_LABELS[match.severity]
    print(f"[{label:<8}] {match.template_id:<24} {match.url}")
    detail = f"  ({match.detail})" if match.detail else ""
    print(f"           {match.name}{detail}")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    template_paths = [Path(path) for path in args.templates] or [DEFAULT_TEMPLATES]
    try:
        templates = load_templates(template_paths)
    except TemplateError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if args.list_templates:
        for template in templates:
            tags = f" [{', '.join(template.tags)}]" if template.tags else ""
            print(f"{template.severity:<8} {template.id:<24} {template.name}{tags}")
        return 0

    severities = _comma_list(args.severity)
    if severities:
        invalid = severities - set(SEVERITY_RANK)
        if invalid:
            parser.error(f"gravedades inválidas: {', '.join(sorted(invalid))}")
    templates = filter_templates(
        templates, severities, _comma_list(args.tags), _comma_list(args.exclude_tags)
    )
    if not templates:
        print("error: ninguna plantilla cumple los filtros", file=sys.stderr)
        return 2

    targets = _collect_targets(args, parser)

    try:
        extra_headers = _parse_headers(args.header)
    except ValueError as error:
        parser.error(str(error))

    if args.concurrency < 1:
        parser.error("--concurrency debe ser al menos 1")
    if args.timeout <= 0:
        parser.error("--timeout debe ser mayor que 0")
    if args.rate_limit is not None and args.rate_limit <= 0:
        parser.error("--rate-limit debe ser mayor que 0")

    if not args.silent:
        print(
            f"Mini-Nuclei: {len(targets)} objetivo(s), "
            f"{len(templates)} plantilla(s), concurrencia {args.concurrency}"
        )
        print()

    options = ScanOptions(
        concurrency=args.concurrency,
        timeout=args.timeout,
        insecure=args.insecure,
        user_agent=args.user_agent,
        headers=extra_headers,
        rate_limit=args.rate_limit,
        debug=args.debug,
    )
    matches = scan(targets, templates, options)
    for match in matches:
        _print_match(match)

    if not args.silent:
        print()
        if matches:
            counts = Counter(match.severity for match in matches)
            parts = [
                f"{counts[severity]} {SEVERITY_LABELS[severity].lower()}"
                for severity in ("critical", "high", "medium", "low", "info")
                if counts[severity]
            ]
            print("Resumen: " + ", ".join(parts))
        else:
            print("Sin hallazgos.")

    if args.json:
        counts = Counter(match.severity for match in matches)
        payload = {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "targets": targets,
            "templates": len(templates),
            "summary": {
                severity: counts[severity]
                for severity in ("critical", "high", "medium", "low", "info")
            },
            "matches": [match.as_dict() for match in matches],
        }
        Path(args.json).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"Informe guardado en {args.json}")

    return 1 if matches else 0
