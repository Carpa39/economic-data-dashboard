"""Minimal FRED / ALFRED API client.

Docs: https://fred.stlouisfed.org/docs/api/fred/
The API key is read from the FRED_API_KEY environment variable (a GitHub Actions
secret). It is never written to disk or printed; error messages are redacted.
"""
from __future__ import annotations

import os
import time

import requests

BASE = "https://api.stlouisfed.org/fred/"
MISSING = "."  # FRED's marker for a missing observation


class FredError(RuntimeError):
    pass


class FredClient:
    # FRED documents HTTP 429 for rate limiting (published guidance: 120 requests
    # per minute). Spacing requests at >= 0.55 s keeps well inside that.
    MIN_INTERVAL = 0.55

    def __init__(self, api_key: str | None = None, session: requests.Session | None = None):
        self.api_key = api_key or os.environ.get("FRED_API_KEY", "").strip()
        if not self.api_key:
            raise FredError("FRED_API_KEY is not set")
        self.session = session or requests.Session()
        self.session.headers["User-Agent"] = "economic-data-dashboard (GitHub Actions)"
        self._last = 0.0
        self.calls = 0

    # ----------------------------------------------------------------- core
    def _redact(self, text: str) -> str:
        return str(text).replace(self.api_key, "***")

    def get(self, endpoint: str, **params) -> dict:
        params = {k: v for k, v in params.items() if v is not None}
        params.update(api_key=self.api_key, file_type="json")
        last_err = None
        for attempt in range(5):
            wait = self.MIN_INTERVAL - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            self.calls += 1
            try:
                r = self.session.get(BASE + endpoint, params=params, timeout=30)
            except requests.RequestException as exc:
                last_err = self._redact(exc)
                time.sleep(2 ** attempt)
                continue
            if r.status_code == 429 or r.status_code >= 500:
                last_err = f"HTTP {r.status_code}"
                time.sleep(min(60, 5 * 2 ** attempt))
                continue
            if r.status_code != 200:
                try:
                    msg = r.json().get("error_message", "")
                except ValueError:
                    msg = r.text[:200]
                raise FredError(self._redact(f"{endpoint}: HTTP {r.status_code} {msg}"))
            try:
                return r.json()
            except ValueError as exc:
                raise FredError(f"{endpoint}: invalid JSON") from exc
        raise FredError(self._redact(f"{endpoint}: failed after retries ({last_err})"))

    # ------------------------------------------------------------- endpoints
    def series_meta(self, series_id: str) -> dict:
        data = self.get("series", series_id=series_id)
        seriess = data.get("seriess") or []
        if not seriess:
            raise FredError(f"{series_id}: no metadata returned")
        return seriess[0]

    def observations(self, series_id: str, start: str) -> list[tuple[str, float]]:
        data = self.get("series/observations", series_id=series_id, observation_start=start)
        out = []
        for o in data.get("observations", []):
            v = o.get("value")
            if v in (None, "", MISSING):
                continue  # missing is missing: never zero
            try:
                out.append((o["date"], float(v)))
            except ValueError as exc:
                raise FredError(f"{series_id}: non-numeric value {v!r} on {o.get('date')}") from exc
        return out

    def observation_vintages(self, series_id: str, obs_date: str) -> list[dict]:
        """All real-time versions of a single observation (ALFRED)."""
        data = self.get(
            "series/observations",
            series_id=series_id,
            observation_start=obs_date,
            observation_end=obs_date,
            realtime_start="1776-07-04",
            realtime_end="9999-12-31",
        )
        return [
            {"realtime_start": o["realtime_start"], "realtime_end": o["realtime_end"], "value": o["value"]}
            for o in data.get("observations", [])
            if o.get("date") == obs_date
        ]

    def vintage_dates(self, series_id: str, since: str) -> list[str]:
        data = self.get("series/vintagedates", series_id=series_id, realtime_start=since, limit=10000)
        return list(data.get("vintage_dates", []))

    def series_release(self, series_id: str) -> dict:
        data = self.get("series/release", series_id=series_id)
        rel = (data.get("releases") or [None])[0]
        if not rel:
            raise FredError(f"{series_id}: no release")
        return {"id": rel["id"], "name": rel.get("name"), "link": rel.get("link")}

    def release_dates(self, release_id: int, since: str) -> list[str]:
        data = self.get(
            "release/dates",
            release_id=release_id,
            realtime_start=since,
            realtime_end="9999-12-31",
            include_release_dates_with_no_data="true",
            sort_order="desc",
            limit=10000,
        )
        return sorted({d["date"] for d in data.get("release_dates", [])})
