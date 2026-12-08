"""HTTP client built on http.client with redirects and rate limiting."""

from __future__ import annotations

import http.client
import ssl
import threading
import time
from urllib.parse import urljoin, urlsplit

from .models import Response

MAX_BODY = 2 * 1024 * 1024
REDIRECT_STATUSES = {301, 302, 303, 307, 308}


class RateLimiter:
    """Global requests-per-second limiter shared by all threads."""

    def __init__(self, per_second: float):
        if per_second <= 0:
            raise ValueError("el rate limit debe ser mayor que 0")
        self._interval = 1.0 / per_second
        self._next = time.monotonic()
        self._lock = threading.Lock()

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            if now < self._next:
                time.sleep(self._next - now)
                now = self._next
            self._next = now + self._interval


class HttpClient:
    """Small stateless HTTP client: one connection per request."""

    def __init__(
        self,
        timeout: float = 10.0,
        insecure: bool = False,
        user_agent: str = "mininuclei/0.1",
        headers: dict[str, str] | None = None,
        rate_limit: float | None = None,
    ):
        self.timeout = timeout
        self.insecure = insecure
        self.user_agent = user_agent
        self.headers = headers or {}
        self.rate_limiter = RateLimiter(rate_limit) if rate_limit else None
        if insecure:
            self._ssl_context = ssl.create_default_context()
            self._ssl_context.check_hostname = False
            self._ssl_context.verify_mode = ssl.CERT_NONE
        else:
            self._ssl_context = ssl.create_default_context()

    def request(
        self,
        method: str,
        url: str,
        headers: dict[str, str] | None = None,
        body: str | None = None,
        follow_redirects: bool = True,
        max_redirects: int = 5,
    ) -> Response:
        current_url = url
        current_method = method.upper()
        current_body = body
        response: Response | None = None
        for _ in range(max_redirects + 1):
            if self.rate_limiter is not None:
                self.rate_limiter.wait()
            response = self._once(current_method, current_url, headers or {}, current_body)
            if not follow_redirects or response.status not in REDIRECT_STATUSES:
                return response
            location = response.headers.get("location")
            if not location:
                return response
            current_url = urljoin(current_url, location)
            if response.status == 303:
                current_method = "GET"
                current_body = None
        assert response is not None
        return response

    def _once(
        self,
        method: str,
        url: str,
        extra_headers: dict[str, str],
        body: str | None,
    ) -> Response:
        parts = urlsplit(url)
        scheme = parts.scheme or "http"
        if scheme not in {"http", "https"}:
            raise ValueError(f"esquema no soportado: {scheme}")
        host = parts.hostname
        if not host:
            raise ValueError(f"URL sin host: {url!r}")
        port = parts.port or (443 if scheme == "https" else 80)
        path = parts.path or "/"
        if parts.query:
            path += "?" + parts.query

        if scheme == "https":
            connection: http.client.HTTPConnection = http.client.HTTPSConnection(
                host, port, timeout=self.timeout, context=self._ssl_context
            )
        else:
            connection = http.client.HTTPConnection(host, port, timeout=self.timeout)

        request_headers = {"User-Agent": self.user_agent, "Accept": "*/*"}
        request_headers.update(self.headers)
        request_headers.update(extra_headers)
        payload = body.encode("utf-8") if body is not None else None
        if payload is not None:
            request_headers.setdefault("Content-Length", str(len(payload)))

        started = time.monotonic()
        try:
            connection.request(method, path, body=payload, headers=request_headers)
            raw = connection.getresponse()
            data = raw.read(MAX_BODY)
            response_headers = {
                name.lower(): value for name, value in raw.getheaders()
            }
            return Response(
                url=url,
                status=raw.status,
                reason=raw.reason,
                headers=response_headers,
                body=data,
                elapsed=time.monotonic() - started,
            )
        finally:
            connection.close()
