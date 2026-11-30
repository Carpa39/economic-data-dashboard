"""Pure functions: transformations, historical comparisons, publication logic and
metadata checks. No network or file access, so everything here is unit-tested."""
from __future__ import annotations

import datetime as dt
import re

from common import (
    FREQ_CODES,
    index_to_date,
    parse_date,
    period_index,
    round_half_up,
    shift_months,
)

Series = list[tuple[str, float]]  # [(ISO date, value)], ascending, no missing values


# ============================================================ transformations
def transform(series: Series, freq: str, kind: str, scale: float = 1.0, decimals: int = 1) -> Series:
    """Apply a transformation. Periods are matched exactly: a change is only
    calculated when the comparison period exists. Gaps are never filled."""
    if not series:
        return []
    out: Series = []
    if kind == "level":
        out = list(series)
    elif kind in ("pct_mom", "pct_qoq", "pct_yoy", "diff", "sum_12m"):
        if kind == "pct_mom" and freq != "monthly":
            raise ValueError("pct_mom requires a monthly series")
        if kind == "pct_qoq" and freq != "quarterly":
            raise ValueError("pct_qoq requires a quarterly series")
        if kind == "sum_12m" and freq != "monthly":
            raise ValueError("sum_12m requires a monthly series")
        if freq in ("monthly", "quarterly"):
            by_idx = {period_index(parse_date(d), freq): v for d, v in series}
            lag = {"pct_yoy": 12 if freq == "monthly" else 4}.get(kind, 1)
            for d, v in series:
                i = period_index(parse_date(d), freq)
                if kind == "sum_12m":
                    window = [by_idx.get(i - k) for k in range(12)]
                    if all(w is not None for w in window):
                        out.append((d, sum(window)))
                    continue
                prev = by_idx.get(i - lag)
                if prev is None:
                    continue
                if kind == "diff":
                    out.append((d, v - prev))
                else:
                    if prev == 0:
                        continue
                    out.append((d, (v / prev - 1.0) * 100.0))
        elif freq == "weekly" and kind == "diff":
            by_date = {parse_date(d): v for d, v in series}
            for d, v in series:
                prev = by_date.get(parse_date(d) - dt.timedelta(days=7))
                if prev is not None:
                    out.append((d, v - prev))
        else:
            raise ValueError(f"transform {kind} not supported for {freq} series")
    else:
        raise ValueError(f"unknown transform {kind}")
    return [(d, round_half_up(v * scale, decimals)) for d, v in out]


# ================================================================ comparisons
COMPARISON_SPECS = {
    "monthly": [("-1M", 1), ("-2M", 2), ("-3M", 3), ("-12M", 12)],
    "quarterly": [("-1Q", 1), ("-2Q", 2), ("-3Q", 3)],
    "weekly": [("-1W", 7), ("-2W", 14), ("-3W", 21), ("-52W", 364)],
    "daily": [("Prev.", None), ("-1M", -1), ("-3M", -3), ("-1Y", -12)],
}

TOLERANCE_DAYS = {"weekly": 6, "daily": 7}


def _on_or_before(dates: list[dt.date], values: dict, target: dt.date, tolerance: int):
    """Nearest observation on or before target, within tolerance days."""
    lo, hi = 0, len(dates)
    while lo < hi:  # bisect right
        mid = (lo + hi) // 2
        if dates[mid] <= target:
            lo = mid + 1
        else:
            hi = mid
    if lo == 0:
        return None
    d = dates[lo - 1]
    if (target - d).days > tolerance:
        return None
    return d.isoformat(), values[d]


def comparisons(series: Series, freq: str) -> dict | None:
    """Latest observation plus historical comparisons, relative to the latest
    observation of this series (never to the calendar date)."""
    if not series:
        return None
    latest_d, latest_v = series[-1]
    latest = parse_date(latest_d)
    cells = []
    if freq in ("monthly", "quarterly"):
        by_idx = {period_index(parse_date(d), freq): (d, v) for d, v in series}
        li = period_index(latest, freq)
        for key, k in COMPARISON_SPECS[freq]:
            target = index_to_date(li - k, freq).isoformat()
            hit = by_idx.get(li - k)
            cells.append({"key": key, "date": target, "value": hit[1] if hit else None})
    else:
        dates = [parse_date(d) for d, _ in series]
        values = {parse_date(d): v for d, v in series}
        tol = TOLERANCE_DAYS[freq]
        for key, k in COMPARISON_SPECS[freq]:
            if freq == "daily" and k is None:
                hit = (dates[-2].isoformat(), values[dates[-2]]) if len(dates) > 1 else None
                target = hit[0] if hit else None
            elif freq == "daily":
                target_d = shift_months(latest, k)
                hit = _on_or_before(dates, values, target_d, tol)
                target = target_d.isoformat()
            else:
                target_d = latest - dt.timedelta(days=k)
                hit = _on_or_before(dates, values, target_d, tol)
                target = target_d.isoformat()
            cells.append(
                {
                    "key": key,
                    "target": target,
                    "date": hit[0] if hit else None,  # actual observation date used
                    "value": hit[1] if hit else None,
                }
            )
    return {"latest": {"date": latest_d, "value": latest_v}, "comparisons": cells}


# ========================================================= publication logic
def publication_info(
    *,
    obs_vintages: list[dict],
    vintage_dates: list[str],
    release_dates: list[str],
    today: dt.date,
    stages: list[str] | None = None,
) -> dict:
    """Derive Published On, release stage and Next Release for the latest observation.

    obs_vintages : ALFRED real-time versions of the latest observation
    vintage_dates: series vintage dates on or after the observation's first appearance
    release_dates: FRED release calendar (past and scheduled) for the series' release

    A date is shown only when it appears in the official release calendar. Retrieval
    dates are never used as publication dates."""
    cal = sorted(set(release_dates))
    cal_set = set(cal)
    today_s = today.isoformat()
    starts = sorted(v["realtime_start"] for v in obs_vintages if v.get("value") not in (None, "", "."))
    first_seen = starts[0] if starts else None
    current = [v for v in obs_vintages if v.get("realtime_end", "") >= "9999-12-31"]
    value_since = current[0]["realtime_start"] if current else (starts[-1] if starts else None)

    releases = sorted(
        d for d in set(vintage_dates) | ({first_seen} if first_seen else set())
        if first_seen and first_seen <= d <= today_s and d in cal_set
    )
    published_on = releases[-1] if releases else None
    first_published = first_seen if first_seen in cal_set else None

    stage = None
    if stages and releases and first_published:
        n = len(releases)
        stage = stages[n - 1] if n <= len(stages) else "Revised"

    latest_known = max([d for d in (published_on, first_seen) if d] or [""])
    upcoming = [d for d in cal if d >= today_s and d > latest_known]
    return {
        "published_on": published_on,
        "first_published": first_published,
        "value_since": value_since if value_since and value_since in cal_set else None,
        "release_count": len(releases),
        "stage": stage,
        "next_release": upcoming[0] if upcoming else None,
        "verified": published_on is not None,
    }


# ============================================================ metadata checks
def check_metadata(meta: dict, check: dict | None, frequency: str) -> list[str]:
    """Compare FRED series metadata with the registry's expectations. Returns a list
    of problems; empty list means the series is accepted."""
    problems: list[str] = []
    check = check or {}
    title = (meta.get("title") or "").lower()
    units = (meta.get("units") or "").lower()
    for kw in check.get("title", []):
        if not any(alt.strip().lower() in title for alt in kw.split("|")):
            problems.append(f"title lacks '{kw}' (FRED title: {meta.get('title')})")
    for kw in check.get("units", []):
        if not any(alt.strip().lower() in units for alt in kw.split("|")):
            problems.append(f"units lack '{kw}' (FRED units: {meta.get('units')})")
    expected_f = check.get("frequency") or FREQ_CODES[frequency]
    got_f = (meta.get("frequency_short") or "").upper()
    if not got_f.startswith(expected_f):
        problems.append(f"frequency {got_f or '?'} != expected {expected_f}")
    sa = check.get("sa")
    got_sa = (meta.get("seasonal_adjustment_short") or "").upper()
    if sa:
        ok = got_sa == sa or (sa == "SA" and got_sa in ("SA", "SAAR"))
        if not ok:
            problems.append(f"seasonal adjustment {got_sa or '?'} != expected {sa}")
    return problems


def is_discontinued(meta: dict) -> bool:
    return "discontinued" in (meta.get("title") or "").lower()


DELAY_RE = re.compile(r"\bdelayed\b|\bdelay of\b", re.I)


def source_delay_note(meta: dict) -> str | None:
    """FRED states in the series notes when a source requires a publication delay."""
    notes = meta.get("notes") or ""
    m = DELAY_RE.search(notes)
    if not m:
        return None
    # Return the sentence containing the match, trimmed
    start = notes.rfind(".", 0, m.start()) + 1
    end = notes.find(".", m.end())
    return notes[start : end + 1 if end != -1 else None].strip()[:300]


# ============================================================ data validation
def validate_series(series: Series, frequency: str, today: dt.date) -> list[str]:
    problems = []
    prev = None
    for d, v in series:
        try:
            dd = parse_date(d)
        except ValueError:
            problems.append(f"bad date {d}")
            continue
        if not isinstance(v, float) or v != v or v in (float("inf"), float("-inf")):
            problems.append(f"non-finite value on {d}")
        if prev and dd <= prev:
            problems.append(f"dates not strictly increasing at {d}")
        prev = dd
    if series and parse_date(series[-1][0]) > today + dt.timedelta(days=1) and frequency in ("daily", "weekly"):
        problems.append(f"observation dated in the future: {series[-1][0]}")
    if frequency in ("monthly", "quarterly"):
        for d, _ in series:
            dd = parse_date(d)
            if dd.day != 1 or (frequency == "quarterly" and dd.month not in (1, 4, 7, 10)):
                problems.append(f"unexpected {frequency} observation date {d}")
                break
    return problems
