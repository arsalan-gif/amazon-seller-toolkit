"""A tiny HTTP layer on the standard library, easy to swap out in tests."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Callable


@dataclass
class Response:
    status: int
    headers: dict
    body: bytes

    def json(self):
        return json.loads(self.body or b"null")


class ApiError(Exception):
    def __init__(self, status: int, body: bytes):
        super().__init__(f"HTTP {status}: {body[:500]!r}")
        self.status = status
        self.body = body


Transport = Callable[[str, str, dict, bytes | None], Response]


def urllib_transport(method: str, url: str, headers: dict, body: bytes | None) -> Response:
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return Response(r.status, dict(r.headers), r.read())
    except urllib.error.HTTPError as e:
        return Response(e.code, dict(e.headers or {}), e.read())


def request_with_retry(
    transport: Transport,
    method: str,
    url: str,
    headers: dict,
    body: bytes | None = None,
    *,
    max_retries: int = 5,
    base_delay: float = 1.0,
    sleep: Callable[[float], None] = time.sleep,
) -> Response:
    """Send a request, backing off on 429 (throttling) and 5xx responses."""
    for attempt in range(max_retries + 1):
        resp = transport(method, url, headers, body)
        if resp.status != 429 and resp.status < 500:
            return resp
        if attempt == max_retries:
            break
        retry_after = {k.lower(): v for k, v in resp.headers.items()}.get("retry-after")
        try:
            delay = float(retry_after) if retry_after else base_delay * 2 ** attempt
        except ValueError:
            delay = base_delay * 2 ** attempt
        sleep(delay)
    return resp


def build_url(base: str, path: str, params: dict | None = None) -> str:
    url = base.rstrip("/") + "/" + path.lstrip("/")
    if params:
        clean = {k: (",".join(v) if isinstance(v, (list, tuple)) else v)
                 for k, v in params.items() if v is not None}
        url += "?" + urllib.parse.urlencode(clean)
    return url
