"""
Shared HTTP helpers with Wikimedia-compliant rate-limit and retry handling.

Wikimedia's robot policy asks automated clients to respect HTTP ``429 Too Many
Requests`` responses and ``Retry-After`` headers with backoff.  This module
provides:

* :func:`create_retrying_session` — a :class:`requests.Session` pre-configured
  with the shared :data:`~wikipediaGATN._meta.USER_AGENT` and a
  :class:`urllib3.util.retry.Retry` adapter that retries ``429`` and transient
  ``5xx`` responses while honouring ``Retry-After``.
* :func:`get_with_retry` — a thin retry loop for call sites that invoke a
  plain ``requests.get`` callable directly (e.g. so unit tests patching
  ``requests.get`` continue to work while production calls still honour
  ``429`` / ``Retry-After`` and exponential backoff).
* :func:`parse_retry_after` — parses numeric delta-seconds and HTTP-date
  ``Retry-After`` header values into a bounded sleep duration.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Callable, Mapping

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from ._meta import USER_AGENT

#: HTTP status codes treated as transient / rate-limited and safe to retry on GET.
RETRY_STATUS_CODES: frozenset[int] = frozenset({429, 500, 502, 503, 504})

#: Default retry configuration.
DEFAULT_MAX_RETRIES: int = 4
DEFAULT_BACKOFF_FACTOR: float = 1.0
DEFAULT_MAX_WAIT: float = 120.0


def parse_retry_after(
    value: str | None,
    *,
    max_wait: float = DEFAULT_MAX_WAIT,
    now: datetime | None = None,
) -> float | None:
    """Parse an HTTP ``Retry-After`` header into a bounded delay in seconds.

    Supports both delta-seconds (``"5"``) and HTTP-date formats per RFC 7231.
    Returns ``None`` if *value* is missing or cannot be parsed.
    """
    if value is None:
        return None
    stripped = value.strip()
    if not stripped:
        return None

    # 1. Delta-seconds (most common for Wikimedia 429 responses).
    try:
        seconds = float(stripped)
        return max(0.0, min(seconds, max_wait))
    except ValueError:
        pass

    # 2. HTTP-date format (e.g. "Wed, 21 Oct 2026 07:28:00 GMT").
    try:
        target = parsedate_to_datetime(stripped)
        if target.tzinfo is None:
            target = target.replace(tzinfo=timezone.utc)
        reference = now if now is not None else datetime.now(timezone.utc)
        delta = (target - reference).total_seconds()
        return max(0.0, min(delta, max_wait))
    except (TypeError, ValueError, OverflowError):
        return None


def create_retrying_session(
    *,
    user_agent: str = USER_AGENT,
    max_retries: int = DEFAULT_MAX_RETRIES,
    backoff_factor: float = DEFAULT_BACKOFF_FACTOR,
    status_forcelist: tuple[int, ...] = (429, 500, 502, 503, 504),
) -> requests.Session:
    """Create a :class:`requests.Session` with User-Agent and 429/5xx backoff."""
    retry = Retry(
        total=max_retries,
        connect=max_retries,
        read=max_retries,
        status=max_retries,
        status_forcelist=status_forcelist,
        backoff_factor=backoff_factor,
        respect_retry_after_header=True,
        allowed_methods=frozenset({"GET", "HEAD"}),
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session = requests.Session()
    session.headers.update({"User-Agent": user_agent})
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def get_with_retry(
    url: str,
    *,
    params: Any = None,
    headers: Mapping[str, str] | None = None,
    timeout: float = 15.0,
    max_retries: int = DEFAULT_MAX_RETRIES,
    backoff_factor: float = DEFAULT_BACKOFF_FACTOR,
    max_wait: float = DEFAULT_MAX_WAIT,
    getter: Callable[..., requests.Response] = requests.get,
    sleep: Callable[[float], None] | None = None,
) -> requests.Response:
    """Issue a GET request via *getter*, retrying HTTP 429 and transient 5xx.

    Honours ``Retry-After`` headers when present and falls back to exponential
    backoff (``backoff_factor * 2**attempt``, capped at *max_wait*).
    """
    sleep_fn = time.sleep if sleep is None else sleep
    kwargs: dict[str, Any] = {"timeout": timeout}
    if params is not None:
        kwargs["params"] = params
    if headers is not None:
        kwargs["headers"] = headers

    response = getter(url, **kwargs)
    for attempt in range(max_retries):
        status = getattr(response, "status_code", None)
        if status not in RETRY_STATUS_CODES:
            return response
        resp_headers = getattr(response, "headers", None) or {}
        retry_after = (
            resp_headers.get("Retry-After") or resp_headers.get("retry-after")
            if hasattr(resp_headers, "get")
            else None
        )
        delay = parse_retry_after(retry_after, max_wait=max_wait)
        if delay is None:
            delay = min(backoff_factor * (2**attempt), max_wait)
        sleep_fn(delay)
        response = getter(url, **kwargs)

    return response


__all__ = [
    "RETRY_STATUS_CODES",
    "DEFAULT_MAX_RETRIES",
    "DEFAULT_BACKOFF_FACTOR",
    "DEFAULT_MAX_WAIT",
    "parse_retry_after",
    "create_retrying_session",
    "get_with_retry",
]
