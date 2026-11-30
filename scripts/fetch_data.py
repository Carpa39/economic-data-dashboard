"""Retrieval layer: fetch one source series (observations, metadata, release and
vintage information) with caching of slow-changing metadata.

Results are returned to build_data.py; nothing here decides what is displayed."""
from __future__ import annotations

import datetime as dt

from common import HISTORY, parse_date, read_json, utc_now, write_json
from providers import treasury
from providers.fred import FredClient

OBS_START = {"daily": "2010-01-01", "weekly": "2000-01-01", "monthly": "1990-01-01", "quarterly": "1990-01-01"}
RELEASE_META_MAX_AGE_DAYS = 7
META_KEYS = (
    "id", "title", "units", "frequency", "frequency_short", "seasonal_adjustment",
    "seasonal_adjustment_short", "last_updated", "observation_start", "observation_end", "notes",
)


def cache_path(provider: str, series_id: str):
    return HISTORY / f"{provider}__{series_id}.json"


def load_cache(provider: str, series_id: str) -> dict:
    return read_json(cache_path(provider, series_id), default={}) or {}


def save_cache(provider: str, series_id: str, payload: dict) -> None:
    write_json(cache_path(provider, series_id), payload, compact=True)


def fetch_fred(client: FredClient, series_id: str, frequency: str, cache: dict) -> dict:
    meta_full = client.series_meta(series_id)
    meta = {k: meta_full.get(k) for k in META_KEYS}
    if meta.get("notes") and len(meta["notes"]) > 1500:
        meta["notes"] = meta["notes"][:1500]
    obs = client.observations(series_id, OBS_START[frequency])
    if not obs:
        raise RuntimeError(f"{series_id}: no observations returned")

    # Release (cached for a week)
    release = cache.get("release")
    checked = release and release.get("checked")
    if not release or not checked or (utc_now().date() - parse_date(checked)).days > RELEASE_META_MAX_AGE_DAYS:
        release = client.series_release(series_id)
        release["checked"] = utc_now().date().isoformat()

    # Publication / vintage information for the latest observation (not for daily
    # market series, where the market date is the reference date).
    pub_raw = None
    if frequency != "daily":
        latest_date = obs[-1][0]
        prev = cache.get("pub_raw") or {}
        if prev.get("obs_date") == latest_date and prev.get("last_updated") == meta.get("last_updated"):
            pub_raw = prev
        else:
            vint = client.observation_vintages(series_id, latest_date)
            starts = sorted(v["realtime_start"] for v in vint)
            vdates = client.vintage_dates(series_id, starts[0]) if starts else []
            pub_raw = {
                "obs_date": latest_date,
                "last_updated": meta.get("last_updated"),
                "obs_vintages": vint,
                "vintage_dates": vdates,
            }

    return {
        "provider": "fred",
        "series_id": series_id,
        "frequency": frequency,
        "meta": meta,
        "release": release,
        "observations": obs,
        "pub_raw": pub_raw,
        "retrieved_at": utc_now().isoformat(),
    }


def fetch_treasury(series_id: str, frequency: str) -> dict:
    obs = treasury.observations(series_id, OBS_START[frequency])
    return {
        "provider": "treasury_fiscal",
        "series_id": series_id,
        "frequency": frequency,
        "meta": {"title": "Debt to the Penny: Total Public Debt Outstanding", "units": "Dollars"},
        "release": None,
        "observations": obs,
        "pub_raw": None,
        "retrieved_at": utc_now().isoformat(),
    }


def detect_raw_revisions(old_obs: list, new_obs: list, max_items: int = 200) -> list[dict]:
    """Compare overlapping observations of the source series."""
    old = {d: v for d, v in (old_obs or [])}
    out = []
    for d, v in new_obs:
        if d in old and abs(old[d] - v) > 1e-9:
            out.append({"date": d, "old": old[d], "new": v})
    return out[-max_items:]


def fetch_release_dates(client: FredClient, release_ids: set[int], today: dt.date, previous: dict) -> tuple[dict, list[str]]:
    since = (today - dt.timedelta(days=800)).isoformat()
    out, errors = {}, []
    for rid in sorted(release_ids):
        try:
            out[str(rid)] = {"dates": client.release_dates(rid, since), "retrieved_at": utc_now().isoformat()}
        except Exception as exc:  # keep the previous calendar if this call fails
            errors.append(f"release {rid}: {exc}")
            if str(rid) in previous:
                out[str(rid)] = dict(previous[str(rid)], stale=True)
    return out, errors
