"""Main pipeline: retrieve, validate, compute and write the dashboard data files.

Usage (GitHub Actions or locally):
    FRED_API_KEY=... python scripts/build_data.py

Outputs (written only after per-indicator validation):
    data/indicators.json     registry for the dashboard (all indicators, incl. not integrated)
    data/observations.json   latest values, comparisons, publication dates, recent history
    data/update-status.json  run log and per-indicator retrieval status
    data/series/<id>.csv     full transformed history per indicator
    data/history/*.json      cached source series and metadata (used for revisions)
    data/economic-data.xlsx  Excel workbook, one worksheet per category
    data/economic-data.csv   all indicators, latest snapshot
"""
from __future__ import annotations

import csv
import datetime as dt
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import (  # noqa: E402
    DATA,
    SERIES_CSV,
    load_registry,
    parse_date,
    read_json,
    today_us,
    utc_now,
    write_json,
)
from fetch_data import (  # noqa: E402
    detect_raw_revisions,
    fetch_fred,
    fetch_release_dates,
    fetch_treasury,
    load_cache,
    save_cache,
)
from transforms import (  # noqa: E402
    check_metadata,
    comparisons,
    is_discontinued,
    publication_info,
    source_delay_note,
    transform,
    validate_series,
)

RECENT_POINTS = {"daily": 260, "weekly": 104, "monthly": 60, "quarterly": 40}
REVISION_MEMORY_DAYS = 14


def fred_series_url(series_id: str) -> str:
    return f"https://fred.stlouisfed.org/series/{series_id}"


def registry_for_frontend(reg: dict) -> dict:
    out = []
    for ind in reg["indicators"]:
        item = {k: ind.get(k) for k in (
            "id", "name", "category", "country", "frequency", "status", "priority", "source",
            "source_url", "provider", "series_id", "transform", "scale", "decimals", "unit",
            "seasonal_adjustment", "definition", "method", "notes", "stages", "nowcast",
            "next_release_caveat", "fred_delayed",
        )}
        if ind.get("provider") == "fred" and ind.get("series_id"):
            item["series_url"] = fred_series_url(ind["series_id"])
        elif ind.get("provider") == "treasury_fiscal":
            item["series_url"] = ind.get("source_url")
        item["publication_date_method"] = (
            ind.get("publication_date_method") if ind.get("provider") == "fred" and ind["frequency"] != "daily"
            else ("Market or record date (no separate publication event)" if ind["frequency"] == "daily" else None)
        )
        item["calendar_method"] = ind.get("calendar_method") if ind.get("provider") == "fred" and ind["frequency"] != "daily" else None
        out.append(item)
    return {"categories": reg["categories"], "indicators": out}


def merge_revisions(prev_entry: dict | None, new_cells: dict[str, float], now_iso: str) -> list[dict]:
    """Track revisions to displayed values (same period, different value)."""
    kept = []
    cutoff = (utc_now() - dt.timedelta(days=REVISION_MEMORY_DAYS)).isoformat()
    old_cells: dict[str, float] = {}
    if prev_entry:
        for r in prev_entry.get("revisions", []):
            if r.get("detected", "") >= cutoff:
                kept.append(r)
        for d, v in prev_entry.get("recent", []):
            old_cells[d] = v
    for d, v in new_cells.items():
        if d in old_cells and old_cells[d] is not None and v is not None and abs(old_cells[d] - v) > 1e-9:
            kept = [r for r in kept if r["date"] != d]
            kept.append({"date": d, "old": old_cells[d], "new": v, "detected": now_iso})
    # Drop memory of revisions that were later reversed
    return [r for r in kept if new_cells.get(r["date"]) == r["new"]]


def build_entry(ind: dict, raw: dict | None, err: str | None, prev: dict | None,
                rel_dates: dict, today: dt.date, now_iso: str) -> tuple[dict | None, str, str]:
    """Return (entry, status, message). entry None means nothing is displayed."""
    freq = ind["frequency"]

    def keep_previous(reason: str):
        if prev and prev.get("latest"):
            e = dict(prev)
            e["status"] = "stale"
            e["status_detail"] = reason
            return e, "stale", reason
        return None, "no_data", reason

    if raw is None:
        return keep_previous(err or "retrieval failed")

    meta = raw.get("meta") or {}
    if raw["provider"] == "fred":
        problems = check_metadata(meta, ind.get("check"), freq)
        if problems:
            msg = "Withheld: series metadata does not match the registry (" + "; ".join(problems) + ")"
            return None, "config_error", msg

    notes_l = (meta.get("notes") or "").lower()
    copyrighted = raw["provider"] == "fred" and ("copyright" in notes_l or "\u00a9" in notes_l)
    if copyrighted and not ind.get("publish_copyrighted_series", True):
        return None, "withheld_copyright", ("Withheld: FRED marks this series as copyrighted and "
                                            "publish_copyrighted_series is false in config/indicators.yaml.")

    vprobs = validate_series(raw["observations"], freq, today)
    if vprobs:
        return keep_previous("validation failed: " + "; ".join(vprobs[:3]))

    try:
        derived = transform(raw["observations"], freq, ind["transform"], float(ind.get("scale", 1)), int(ind.get("decimals", 1)))
    except ValueError as exc:
        return None, "config_error", f"transform error: {exc}"
    comp = comparisons(derived, freq)
    if not comp:
        return keep_previous("no observations after transformation")

    # ----------------------------------------------------------- publication
    publication = {"published_on": None, "first_published": None, "value_since": None, "stage": None,
                   "next_release": None, "verified": False, "release_count": 0}
    release = raw.get("release") or {}
    delay_note = source_delay_note(meta) if raw["provider"] == "fred" else None
    if not delay_note and ind.get("fred_delayed"):
        delay_note = "This series is carried on FRED with a delay at the publisher's request."
    notes = []
    if raw["provider"] == "fred" and freq != "daily" and raw.get("pub_raw"):
        pr = raw["pub_raw"]
        cal = (rel_dates.get(str(release.get("id"))) or {}).get("dates", [])
        if delay_note:
            notes.append("FRED: " + delay_note + " Published On and Next Release are withheld because "
                         "FRED's posting dates are not the official release dates.")
        elif pr.get("obs_date") != comp["latest"]["date"]:
            # e.g. a 12-month change cannot be calculated for the newest month because the
            # same month a year earlier is missing at source. Show the latest calculable
            # period; keep the next release date, withhold the publication date.
            info = publication_info(
                obs_vintages=pr.get("obs_vintages", []),
                vintage_dates=pr.get("vintage_dates", []),
                release_dates=cal,
                today=today,
                stages=None,
            )
            publication["next_release"] = info["next_release"]
            notes.append(
                f"The source has published {pr.get('obs_date', '')[:7]}, but this measure cannot be calculated "
                "for that period because the comparison period is missing at source (no estimate is made). "
                "The latest calculable period is shown; its publication date is not shown."
            )
        else:
            publication = publication_info(
                obs_vintages=pr.get("obs_vintages", []),
                vintage_dates=pr.get("vintage_dates", []),
                release_dates=cal,
                today=today,
                stages=ind.get("stages"),
            )
            if not publication["verified"]:
                notes.append("Publication date could not be matched to the release calendar.")
    if ind.get("nowcast"):
        publication["stage"] = "Nowcast"

    # ------------------------------------------------------------- revisions
    recent = derived[-RECENT_POINTS[freq]:]
    revisions = merge_revisions(prev, dict(recent), now_iso)

    # ------------------------------------------------------------ change log
    prev_latest = (prev or {}).get("latest") or {}
    changed = (
        prev_latest.get("date") != comp["latest"]["date"]
        or prev_latest.get("value") != comp["latest"]["value"]
        or (prev or {}).get("publication", {}).get("published_on") != publication.get("published_on")
        or any(r["detected"] == now_iso for r in revisions)
    )
    last_changed = now_iso if changed or not prev else prev.get("last_changed", now_iso)

    status, detail = "current", ""
    if raw["provider"] == "fred" and is_discontinued(meta):
        status, detail = "discontinued", "FRED marks this series as discontinued."
    elif delay_note:
        status, detail = "delayed_source", "Shown on FRED with a publisher-requested delay."
    else:
        expected = ((prev or {}).get("publication") or {}).get("next_release")
        pub_on = publication.get("published_on") or ""
        if expected and expected < today.isoformat() and pub_on < expected and not ind.get("next_release_caveat"):
            status = "outstanding"
            detail = f"Release scheduled for {expected} not yet reflected on FRED."

    entry = {
        "id": ind["id"],
        "status": status,
        "status_detail": detail,
        "latest": comp["latest"],
        "comparisons": comp["comparisons"],
        "publication": publication,
        "release": {"id": release.get("id"), "name": release.get("name"), "link": release.get("link")} if release else None,
        "source_meta": {
            "title": meta.get("title"),
            "units": meta.get("units"),
            "seasonal_adjustment": meta.get("seasonal_adjustment"),
            "frequency": meta.get("frequency"),
            "last_updated": meta.get("last_updated"),
        },
        "notes": notes,
        "copyright_notice": copyrighted,
        "revisions": revisions,
        "last_retrieved": raw["retrieved_at"],
        "last_changed": last_changed,
        "recent": recent,
    }
    return entry, status, detail


def write_series_csv(ind_id: str, derived: list) -> None:
    SERIES_CSV.mkdir(parents=True, exist_ok=True)
    with open(SERIES_CSV / f"{ind_id}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["date", "value"])
        w.writerows(derived)


def main() -> int:
    started = utc_now()
    now_iso = started.isoformat()
    today = today_us()
    reg = load_registry()
    prev_obs = read_json(DATA / "observations.json", default={}) or {}
    prev_entries = prev_obs.get("indicators", {})
    prev_status = read_json(DATA / "update-status.json", default={}) or {}
    prev_reldates = read_json(DATA / "history" / "_fred_release_dates.json", default={}) or {}

    implemented = [i for i in reg["indicators"] if i["status"] == "implemented"]
    provider_errors: list[str] = []

    client = None
    if any(i["provider"] == "fred" for i in implemented):
        if not os.environ.get("FRED_API_KEY", "").strip():
            print("ERROR: FRED_API_KEY is not set. Add it under Settings > Secrets and variables > Actions.",
                  file=sys.stderr)
            return 2
        from providers.fred import FredClient
        client = FredClient()

    # --------------------------------------------------- retrieve source series
    groups: dict[tuple[str, str], str] = {}
    for ind in implemented:
        groups.setdefault((ind["provider"], ind["series_id"]), ind["frequency"])

    raws: dict[tuple[str, str], dict] = {}
    errors: dict[tuple[str, str], str] = {}
    for (provider, sid), freq in sorted(groups.items()):
        cache = load_cache(provider, sid)
        try:
            if provider == "fred":
                raw = fetch_fred(client, sid, freq, cache)
            elif provider == "treasury_fiscal":
                raw = fetch_treasury(sid, freq)
            else:
                raise RuntimeError(f"unknown provider {provider}")
        except Exception as exc:  # one failure must not stop the others
            errors[(provider, sid)] = str(exc)[:300]
            print(f"  FAIL {provider}:{sid}: {str(exc)[:200]}", file=sys.stderr)
            continue
        raw["raw_revisions"] = (detect_raw_revisions(cache.get("observations"), raw["observations"])
                                + (cache.get("raw_revisions") or []))[-200:]
        raws[(provider, sid)] = raw
        print(f"  ok   {provider}:{sid} ({len(raw['observations'])} obs, latest {raw['observations'][-1][0]})")

    # -------------------------------------------------------- release calendars
    release_ids = {r["release"]["id"] for r in raws.values() if r.get("release") and r["provider"] == "fred"}
    release_ids |= {int(k) for k in prev_reldates}  # keep refreshing known calendars
    rel_dates, rel_errors = ({}, [])
    if client:
        rel_dates, rel_errors = fetch_release_dates(client, release_ids, today, prev_reldates)
    provider_errors.extend(rel_errors)

    # ------------------------------------------------------------ build entries
    entries, per_ind = {}, {}
    for ind in implemented:
        key = (ind["provider"], ind["series_id"])
        entry, status, msg = build_entry(ind, raws.get(key), errors.get(key), prev_entries.get(ind["id"]),
                                         rel_dates, today, now_iso)
        if entry:
            entries[ind["id"]] = entry
            if status != "stale" and key in raws:
                full = transform(raws[key]["observations"], ind["frequency"], ind["transform"],
                                 float(ind.get("scale", 1)), int(ind.get("decimals", 1)))
                write_series_csv(ind["id"], full)
        last_ok = now_iso if status not in ("stale", "no_data", "config_error", "withheld_copyright") else \
            ((prev_status.get("indicators") or {}).get(ind["id"]) or {}).get("last_success")
        per_ind[ind["id"]] = {"status": status, "message": msg, "last_success": last_ok}

    # -------------------------------------------- persist caches (successes only)
    for (provider, sid), raw in raws.items():
        save_cache(provider, sid, raw)
    if rel_dates:
        write_json(DATA / "history" / "_fred_release_dates.json", rel_dates, compact=True)

    ok = sum(1 for v in per_ind.values() if v["status"] in ("current", "outstanding", "delayed_source", "discontinued"))
    finished = utc_now()
    any_success = bool(raws)
    status_doc = {
        "run_started": now_iso,
        "run_finished": finished.isoformat(),
        "us_date_used_for_calendars": today.isoformat(),
        "last_successful_run": finished.isoformat() if any_success else prev_status.get("last_successful_run"),
        "summary": {
            "implemented": len(implemented),
            "retrieved_ok": ok,
            "stale": sum(1 for v in per_ind.values() if v["status"] == "stale"),
            "config_error": sum(1 for v in per_ind.values() if v["status"] == "config_error"),
            "no_data": sum(1 for v in per_ind.values() if v["status"] == "no_data"),
            "outstanding": sum(1 for v in per_ind.values() if v["status"] == "outstanding"),
        },
        "fred_api_calls": client.calls if client else 0,
        "source_errors": {f"{p}:{s}": e for (p, s), e in errors.items()},
        "provider_errors": provider_errors,
        "indicators": per_ind,
    }

    obs_doc = {
        "meta": {
            "generated_at": finished.isoformat(),
            "last_successful_run": status_doc["last_successful_run"],
            "country_default": "US",
        },
        "indicators": entries,
    }

    write_json(DATA / "observations.json", obs_doc, compact=True)
    write_json(DATA / "update-status.json", status_doc)
    write_json(DATA / "indicators.json", registry_for_frontend(reg))

    from export_files import write_exports
    write_exports(reg, obs_doc)

    s = status_doc["summary"]
    print(f"\nDone: {s['retrieved_ok']}/{s['implemented']} indicators current; "
          f"{s['stale']} stale; {s['config_error']} withheld (metadata mismatch); {s['no_data']} without data; "
          f"{status_doc['fred_api_calls']} FRED calls.")
    for iid, v in per_ind.items():
        if v["status"] in ("config_error", "stale", "no_data"):
            print(f"  [{v['status']}] {iid}: {v['message']}")
    return 0 if any_success or not implemented else 1


if __name__ == "__main__":
    sys.exit(main())
