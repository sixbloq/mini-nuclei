"""Concurrent scan orchestration."""

from __future__ import annotations

import http.client
import ssl
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from urllib.parse import urljoin

from .client import HttpClient
from .matchers import evaluate_request
from .models import SEVERITY_RANK, Match, Template


@dataclass
class ScanOptions:
    concurrency: int = 10
    timeout: float = 10.0
    insecure: bool = False
    user_agent: str = "mininuclei/0.1"
    headers: dict[str, str] = field(default_factory=dict)
    rate_limit: float | None = None
    debug: bool = False


def scan(targets: list[str], templates: list[Template], options: ScanOptions) -> list[Match]:
    """Scan every target with every template, concurrently by target."""
    client = HttpClient(
        timeout=options.timeout,
        insecure=options.insecure,
        user_agent=options.user_agent,
        headers=options.headers,
        rate_limit=options.rate_limit,
    )
    matches: list[Match] = []
    with ThreadPoolExecutor(max_workers=max(1, options.concurrency)) as pool:
        futures = {
            pool.submit(scan_target, target, templates, client, options): target
            for target in targets
        }
        for future in as_completed(futures):
            target = futures[future]
            try:
                matches.extend(future.result())
            except Exception as error:  # keep scanning the rest
                print(f"aviso: {target}: {error}", file=sys.stderr)

    unique: dict[tuple[str, str], Match] = {}
    for match in matches:
        unique.setdefault((match.template_id, match.url), match)
    return sorted(
        unique.values(),
        key=lambda match: (-SEVERITY_RANK[match.severity], match.template_id, match.url),
    )


def scan_target(
    target: str,
    templates: list[Template],
    client: HttpClient,
    options: ScanOptions,
) -> list[Match]:
    matches: list[Match] = []
    base = target.rstrip("/") + "/"
    for template in templates:
        for request in template.requests:
            for path in request.paths:
                url = urljoin(base, path.lstrip("/"))
                try:
                    response = client.request(
                        request.method,
                        url,
                        headers=request.headers,
                        body=request.body,
                        follow_redirects=request.follow_redirects,
                    )
                except (OSError, ssl.SSLError, http.client.HTTPException, ValueError) as error:
                    if options.debug:
                        print(f"debug: {url}: {error}", file=sys.stderr)
                    continue
                if options.debug:
                    print(
                        f"debug: {request.method} {url} -> {response.status}",
                        file=sys.stderr,
                    )
                matched, detail = evaluate_request(response, request)
                if matched:
                    matches.append(
                        Match(
                            template_id=template.id,
                            name=template.name,
                            severity=template.severity,
                            target=target,
                            url=url,
                            detail=detail,
                        )
                    )
                    break
    return matches
