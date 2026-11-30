"""SYNTHETIC test doubles for the FRED and Treasury APIs.

Every value produced here is artificial and exists only to exercise the pipeline
and the dashboard. None of it is ever written to the repository's data/ folder:
tests run with DASHBOARD_DATA_DIR pointing at a temporary directory, and the
fixture output is flagged so the dashboard shows a TEST DATA banner."""
from __future__ import annotations

import datetime as dt
import math
import os
import zlib

DELAY_NOTE = "At the request of the source, the data is delayed by 1 month."


class FakeFredError(RuntimeError):
    pass


def _bdays(start: dt.date, end: dt.date):
    d = start
    while d <= end:
        if d.weekday() < 5:
            yield d
        d += dt.timedelta(days=1)


def _add_months(d: dt.date, n: int) -> dt.date:
    i = d.year * 12 + d.month - 1 + n
    return dt.date(i // 12, i % 12 + 1, min(d.day, 28))


class FakeFred:
    def __init__(self, registry: dict, today: dt.date):
        self.today = today
        self.calls = 0
        self.fail = set(filter(None, os.environ.get("FAKE_FAIL_SERIES", "").split(",")))
        self.revise = set(filter(None, os.environ.get("FAKE_REVISE", "").split(",")))
        self.bad_meta = set(filter(None, os.environ.get("FAKE_BAD_META", "").split(",")))
        self.series = {}
        for ind in registry["indicators"]:
            if ind["status"] == "implemented" and ind["provider"] == "fred":
                self.series.setdefault(ind["series_id"], ind)
        self.releases = {}

    # ------------------------------------------------------------- helpers
    def _ind(self, sid):
        self.calls += 1
        if sid in self.fail:
            raise FakeFredError(f"{sid}: simulated outage")
        return self.series[sid]

    def _release_schedule(self, freq: str) -> list[dt.date]:
        t = self.today
        if freq == "monthly":
            return [_add_months(dt.date(t.year, t.month, 12), k) for k in range(-30, 4)]
        if freq == "weekly":
            # Thursdays
            last_thu = t - dt.timedelta(days=(t.weekday() - 3) % 7)
            return [last_thu + dt.timedelta(days=7 * k) for k in range(-120, 4)]
        if freq == "quarterly":
            out = []
            for y in range(t.year - 3, t.year + 2):
                for m in (1, 4, 7, 10):
                    base = dt.date(y, m, 28)
                    out += [base, base + dt.timedelta(days=30), base + dt.timedelta(days=60)]
            return sorted(out)
        return []

    def _obs_dates(self, freq: str):
        t = self.today
        if freq == "daily":
            return list(_bdays(dt.date(2023, 1, 2), t - dt.timedelta(days=1)))
        if freq == "weekly":
            last_sat = t - dt.timedelta(days=(t.weekday() - 5) % 7 + 7)
            return [last_sat - dt.timedelta(days=7 * k) for k in range(300)][::-1]
        if freq == "monthly":
            # month m is released on the 12th of month m+1
            latest = _add_months(dt.date(t.year, t.month, 1), -1 if t.day > 12 else -2)
            return [_add_months(latest, -k).replace(day=1) for k in range(150)][::-1]
        if freq == "quarterly":
            q_start = dt.date(t.year, (t.month - 1) // 3 * 3 + 1, 1)
            prev_q = _add_months(q_start, -3)
            adv = dt.date(q_start.year, q_start.month, 28)
            latest = prev_q if t >= adv else _add_months(prev_q, -3)
            return [_add_months(latest, -3 * k).replace(day=1) for k in range(60)][::-1]
        raise ValueError(freq)

    def _value(self, sid: str, ind: dict, i: int, n: int) -> float:
        units = " ".join(ind.get("check", {}).get("units", [])).lower()
        seed = zlib.crc32(sid.encode()) % 97
        if "index" in units or "chained" in units or "dollars" in units or "billions" in units or "millions" in units:
            if "dollars per barrel" in units:
                return round(60 + 10 * math.sin((i + seed) / 30), 2)
            return round((100 + seed) * (1.0025 ** i), 3)
        if "number" in units:
            return float(200000 + 1000 * ((i * 7 + seed) % 40))
        if "thousands" in units:
            return float(150000 + 120 * i)
        return round(2 + 1.5 * math.sin((i + seed) / 15), 2)

    # ------------------------------------------------------------ endpoints
    def series_meta(self, sid):
        ind = self._ind(sid)
        chk = ind.get("check", {})
        title = " ".join(k.split("|")[0] for k in chk.get("title", [])) + " (synthetic test series)"
        if sid in self.bad_meta:
            title = "Something Else Entirely"
        sa = chk.get("sa") or "NSA"
        return {
            "id": sid,
            "title": title,
            "units": " ".join(k.split("|")[0] for k in chk.get("units", [])) or "Index",
            "frequency": ind["frequency"].title(),
            "frequency_short": {"daily": "D", "weekly": "W", "monthly": "M", "quarterly": "Q"}[ind["frequency"]],
            "seasonal_adjustment": sa,
            "seasonal_adjustment_short": sa,
            "last_updated": self.today.isoformat() + (" 09:00:00-05" if sid not in self.revise else " 10:00:00-05"),
            "notes": DELAY_NOTE if sid in ("MICH", "UMCSENT") else "Synthetic.",
        }

    def observations(self, sid, start):
        ind = self._ind(sid)
        dates = self._obs_dates(ind["frequency"])
        out = [(d.isoformat(), self._value(sid, ind, i, len(dates))) for i, d in enumerate(dates)]
        if sid in self.revise and len(out) > 2:
            d, v = out[-2]
            out[-2] = (d, round(v * 1.01, 3))
        return [(d, v) for d, v in out if d >= start]

    def _first_release(self, ind, obs_date: dt.date) -> dt.date:
        freq = ind["frequency"]
        sched = self._release_schedule(freq)
        lag = {"quarterly": dt.timedelta(days=88), "monthly": dt.timedelta(days=31)}.get(freq, dt.timedelta(0))
        later = [d for d in sched if d > obs_date + lag]
        return later[0]

    def observation_vintages(self, sid, obs_date):
        ind = self._ind(sid)
        first = self._first_release(ind, dt.date.fromisoformat(obs_date))
        return [{"realtime_start": first.isoformat(), "realtime_end": "9999-12-31", "value": "1"}]

    def vintage_dates(self, sid, since):
        ind = self._ind(sid)
        sched = self._release_schedule(ind["frequency"])
        return [d.isoformat() for d in sched if since <= d.isoformat() <= self.today.isoformat()][:3]

    def series_release(self, sid):
        ind = self._ind(sid)
        rid = {"daily": 18, "weekly": 180, "monthly": 10, "quarterly": 53}[ind["frequency"]]
        self.releases[rid] = ind["frequency"]
        return {"id": rid, "name": f"Synthetic {ind['frequency']} release", "link": "https://example.invalid/"}

    def release_dates(self, rid, since):
        self.calls += 1
        freq = {18: "daily", 180: "weekly", 10: "monthly", 53: "quarterly"}[rid]
        return [d.isoformat() for d in self._release_schedule(freq) if d.isoformat() >= since]


def fake_treasury_observations(series_id, start, session=None):
    if "treasury" in os.environ.get("FAKE_FAIL_SERIES", ""):
        raise RuntimeError("simulated Treasury outage")
    t = dt.date.today()
    return [(d.isoformat(), 36e12 + 1e9 * i) for i, d in enumerate(_bdays(dt.date(2023, 1, 2), t - dt.timedelta(days=1)))]
