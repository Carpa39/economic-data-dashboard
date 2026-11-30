"""Shared helpers: paths, registry loading, dates and periods."""
from __future__ import annotations

import calendar
import datetime as dt
import json
import os
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "indicators.yaml"
# DASHBOARD_DATA_DIR lets the test-suite write to a temporary folder.
DATA = Path(os.environ.get("DASHBOARD_DATA_DIR") or (ROOT / "data"))
HISTORY = DATA / "history"
SERIES_CSV = DATA / "series"

FREQ_CODES = {"daily": "D", "weekly": "W", "monthly": "M", "quarterly": "Q"}


# --------------------------------------------------------------------------- io
def read_json(path: Path, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(path: Path, obj, compact: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        if compact:
            json.dump(obj, fh, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(obj, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, path)


# --------------------------------------------------------------------- registry
def load_registry(path: Path = CONFIG) -> dict:
    with open(path, encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    defaults = raw.get("defaults", {})
    cats = {c["id"]: c["name"] for c in raw["categories"]}
    out = []
    for item in raw["indicators"]:
        ind = dict(defaults)
        ind.update(item)
        if ind["category"] not in cats:
            raise ValueError(f"{ind['id']}: unknown category {ind['category']}")
        if ind["frequency"] not in FREQ_CODES:
            raise ValueError(f"{ind['id']}: unknown frequency {ind['frequency']}")
        if ind["status"] == "implemented":
            for key in ("series_id", "transform", "unit", "provider"):
                if not ind.get(key):
                    raise ValueError(f"{ind['id']}: implemented indicator missing '{key}'")
        else:
            ind["provider"] = item.get("provider", "none")
        out.append(ind)
    ids = [i["id"] for i in out]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate indicator ids in registry")
    return {"categories": raw["categories"], "indicators": out, "defaults": defaults}


# ------------------------------------------------------------------------ dates
def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def today_us() -> dt.date:
    """'Today' for release-calendar purposes.

    Release calendars use US Eastern dates. GitHub runners use UTC, and between
    00:00 and 04:00/05:00 UTC the US date is still the previous day."""
    try:
        from zoneinfo import ZoneInfo

        return utc_now().astimezone(ZoneInfo("America/New_York")).date()
    except Exception:  # tz database missing: conservative fixed offset
        return (utc_now() - dt.timedelta(hours=5)).date()


def parse_date(s: str) -> dt.date:
    return dt.date.fromisoformat(s[:10])


def month_index(d: dt.date) -> int:
    return d.year * 12 + d.month - 1


def quarter_index(d: dt.date) -> int:
    return d.year * 4 + (d.month - 1) // 3


def period_index(d: dt.date, freq: str) -> int:
    if freq == "monthly":
        return month_index(d)
    if freq == "quarterly":
        return quarter_index(d)
    raise ValueError(freq)


def index_to_date(idx: int, freq: str) -> dt.date:
    if freq == "monthly":
        return dt.date(idx // 12, idx % 12 + 1, 1)
    if freq == "quarterly":
        return dt.date(idx // 4, (idx % 4) * 3 + 1, 1)
    raise ValueError(freq)


def shift_months(d: dt.date, months: int) -> dt.date:
    """Same calendar day `months` earlier (negative) or later, clamped to month end."""
    idx = month_index(d) + months
    y, m = idx // 12, idx % 12 + 1
    last = calendar.monthrange(y, m)[1]
    return dt.date(y, m, min(d.day, last))


# --------------------------------------------------------------------- numbers
def round_half_up(x: float, decimals: int) -> float:
    q = Decimal(1).scaleb(-decimals)
    # Pre-round to 10 dp to remove binary floating-point noise (e.g. 2.9499999999)
    return float(Decimal(repr(round(x, 10))).quantize(q, rounding=ROUND_HALF_UP))
