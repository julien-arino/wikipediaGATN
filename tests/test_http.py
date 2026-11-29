"""Tests for shared HTTP 429 / Retry-After and transient 5xx retry helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import format_datetime
from unittest.mock import MagicMock, patch

import pytest
from requests.adapters import HTTPAdapter

from wikipediaGATN._http import (
    RETRY_STATUS_CODES,
    create_retrying_session,
    get_with_retry,
    parse_retry_after,
)
from wikipediaGATN._meta import USER_AGENT
from wikipediaGATN.extract_iata_from_wikipedia import _extract_iata_from_wikipedia_page


class TestParseRetryAfter:
    def test_none_and_empty_return_none(self) -> None:
        assert parse_retry_after(None) is None
        assert parse_retry_after("") is None
        assert parse_retry_after("   ") is None

    def test_numeric_delta_seconds(self) -> None:
        assert parse_retry_after("5") == pytest.approx(5.0)
        assert parse_retry_after("2.5") == pytest.approx(2.5)
        assert parse_retry_after(" 0 ") == pytest.approx(0.0)

    def test_negative_clamped_to_zero(self) -> None:
        assert parse_retry_after("-3") == pytest.approx(0.0)

    def test_large_value_capped_at_max_wait(self) -> None:
        assert parse_retry_after("9999", max_wait=60.0) == pytest.approx(60.0)

    def test_http_date_future_and_past(self) -> None:
        now = datetime(2026, 11, 28, 12, 0, 0, tzinfo=timezone.utc)
        future = datetime(2026, 11, 28, 12, 0, 15, tzinfo=timezone.utc)
        past = datetime(2026, 11, 28, 11, 59, 0, tzinfo=timezone.utc)

        assert parse_retry_after(format_datetime(future, usegmt=True), now=now) == (
            pytest.approx(15.0)
        )
        assert parse_retry_after(format_datetime(past, usegmt=True), now=now) == (
            pytest.approx(0.0)
        )

    def test_unparseable_value_returns_none(self) -> None:
        assert parse_retry_after("not-a-date-or-number") is None


class TestCreateRetryingSession:
    def test_mounts_retry_adapter_with_429_and_retry_after(self) -> None:
        session = create_retrying_session()
        assert session.headers["User-Agent"] == USER_AGENT

        for prefix in ("https://", "http://"):
            adapter = session.get_adapter(prefix + "en.wikipedia.org")
            assert isinstance(adapter, HTTPAdapter)
            retry = adapter.max_retries
            assert retry.respect_retry_after_header is True
            assert 429 in retry.status_forcelist
            assert 503 in retry.status_forcelist
            assert retry.backoff_factor > 0


class TestGetWithRetry:
    def test_200_returns_immediately_without_sleep(self) -> None:
        ok = MagicMock(status_code=200, headers={})
        sleeps: list[float] = []
        getter = MagicMock(return_value=ok)

        resp = get_with_retry(
            "https://en.wikipedia.org/wiki/Test",
            getter=getter,
            sleep=sleeps.append,
        )
        assert resp is ok
        assert getter.call_count == 1
        assert sleeps == []

    def test_429_honours_retry_after_header(self) -> None:
        throttled = MagicMock(status_code=429, headers={"Retry-After": "7"})
        ok = MagicMock(status_code=200, headers={})
        sleeps: list[float] = []
        getter = MagicMock(side_effect=[throttled, ok])

        resp = get_with_retry(
            "https://en.wikipedia.org/wiki/Test",
            getter=getter,
            sleep=sleeps.append,
        )
        assert resp is ok
        assert getter.call_count == 2
        assert sleeps == [7.0]

    def test_429_without_retry_after_uses_exponential_backoff(self) -> None:
        r1 = MagicMock(status_code=429, headers={})
        r2 = MagicMock(status_code=503, headers={})
        ok = MagicMock(status_code=200, headers={})
        sleeps: list[float] = []
        getter = MagicMock(side_effect=[r1, r2, ok])

        resp = get_with_retry(
            "https://en.wikipedia.org/wiki/Test",
            backoff_factor=1.5,
            getter=getter,
            sleep=sleeps.append,
        )
        assert resp is ok
        assert getter.call_count == 3
        assert sleeps == [1.5, 3.0]

    def test_exhausted_retries_returns_final_response(self) -> None:
        throttled = MagicMock(status_code=429, headers={"Retry-After": "1"})
        sleeps: list[float] = []
        getter = MagicMock(return_value=throttled)

        resp = get_with_retry(
            "https://en.wikipedia.org/wiki/Test",
            max_retries=2,
            getter=getter,
            sleep=sleeps.append,
        )
        assert resp is throttled
        assert getter.call_count == 3
        assert sleeps == [1.0, 1.0]

    def test_404_is_not_retried(self) -> None:
        not_found = MagicMock(status_code=404, headers={})
        sleeps: list[float] = []
        getter = MagicMock(return_value=not_found)

        resp = get_with_retry(
            "https://en.wikipedia.org/wiki/Missing",
            getter=getter,
            sleep=sleeps.append,
        )
        assert resp is not_found
        assert getter.call_count == 1
        assert sleeps == []
        assert 404 not in RETRY_STATUS_CODES

    @patch("wikipediaGATN._http.time.sleep")
    @patch("wikipediaGATN.extract_iata_from_wikipedia.requests.get")
    def test_extract_iata_retries_on_429(
        self, mock_get: MagicMock, mock_sleep: MagicMock
    ) -> None:
        throttled = MagicMock(status_code=429, headers={"Retry-After": "3"})
        ok = MagicMock(
            status_code=200,
            headers={},
            content=b"<html><body><p>Winnipeg Airport (IATA: YWG, ICAO: CYWG).</p></body></html>",
        )
        ok.raise_for_status = MagicMock()
        mock_get.side_effect = [throttled, ok]

        res = _extract_iata_from_wikipedia_page(
            "https://en.wikipedia.org/wiki/Winnipeg_James_Armstrong_Richardson_International_Airport"
        )
        assert res["iata"] == "YWG"
        assert res["icao"] == "CYWG"
        mock_sleep.assert_called_once_with(3.0)
