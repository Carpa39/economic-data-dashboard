"""US Treasury Fiscal Data API (no key required).

Docs: https://fiscaldata.treasury.gov/api-documentation/
"""
from __future__ import annotations

import requests

BASE = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"

DATASETS = {
    # series_id used in the registry -> (endpoint, value field)
    "debt_to_penny": ("v2/accounting/od/debt_to_penny", "tot_pub_debt_out_amt"),
}


class TreasuryError(RuntimeError):
    pass


def observations(series_id: str, start: str, session: requests.Session | None = None) -> list[tuple[str, float]]:
    if series_id not in DATASETS:
        raise TreasuryError(f"unknown Treasury dataset {series_id}")
    endpoint, field = DATASETS[series_id]
    s = session or requests.Session()
    out: dict[str, float] = {}
    page = 1
    while True:
        params = {
            "fields": f"record_date,{field}",
            "filter": f"record_date:gte:{start}",
            "sort": "record_date",
            "page[size]": 5000,
            "page[number]": page,
        }
        try:
            r = s.get(BASE + endpoint, params=params, timeout=60)
        except requests.RequestException as exc:
            raise TreasuryError(str(exc)) from exc
        if r.status_code != 200:
            raise TreasuryError(f"HTTP {r.status_code}")
        payload = r.json()
        rows = payload.get("data", [])
        for row in rows:
            v = row.get(field)
            if v in (None, "", "null"):
                continue
            try:
                out[row["record_date"]] = float(v)
            except (ValueError, KeyError) as exc:
                raise TreasuryError(f"unexpected row {row}") from exc
        total_pages = (payload.get("meta") or {}).get("total-pages", 1)
        if page >= total_pages or not rows:
            break
        page += 1
    if not out:
        raise TreasuryError("no observations returned")
    return sorted(out.items())
