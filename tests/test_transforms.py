"""Unit tests for calculations, comparisons, publication logic and metadata checks."""
import datetime as dt
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from common import round_half_up, shift_months  # noqa: E402
from transforms import (  # noqa: E402
    check_metadata,
    comparisons,
    publication_info,
    source_delay_note,
    transform,
    validate_series,
)


def monthly(start_year, start_month, values):
    out = []
    y, m = start_year, start_month
    for v in values:
        out.append((f"{y:04d}-{m:02d}-01", v))
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


# --------------------------------------------------------------- transforms
def test_cpi_yoy_matches_bls_published_rate():
    # CPI-U all items NSA: Sep 2023 = 307.789, Sep 2024 = 315.301 (BLS). BLS published 2.4%.
    s = [("2023-09-01", 307.789), ("2024-09-01", 315.301)]
    assert transform(s, "monthly", "pct_yoy") == [("2024-09-01", 2.4)]


def test_yoy_requires_exact_period_and_never_shifts():
    s = monthly(2024, 1, [100 + i for i in range(13)])
    del s[0]  # Jan 2024 missing -> Jan 2025 YoY cannot be calculated
    out = dict(transform(s, "monthly", "pct_yoy"))
    assert "2025-01-01" not in out
    assert out == {}


def test_mom_and_diff_and_rounding():
    s = monthly(2025, 1, [200.0, 200.5, 199.9])
    assert transform(s, "monthly", "pct_mom") == [("2025-02-01", 0.3), ("2025-03-01", -0.3)]
    p = monthly(2025, 1, [159000, 159150, 159105])
    assert transform(p, "monthly", "diff", decimals=0) == [("2025-02-01", 150.0), ("2025-03-01", -45.0)]


def test_round_half_up_not_bankers():
    assert round_half_up(0.25, 1) == 0.3
    assert round_half_up(-0.25, 1) == -0.3
    assert round_half_up(2.45, 1) == 2.5


def test_scale_to_basis_points():
    s = [("2026-11-20", 0.53)]
    assert transform(s, "daily", "level", scale=100, decimals=0) == [("2026-11-20", 53.0)]


def test_sum_12m_requires_all_months():
    s = monthly(2025, 1, [-100.0] * 12)
    assert transform(s, "monthly", "sum_12m", decimals=0) == [("2025-12-01", -1200.0)]
    s2 = s[:5] + s[6:]
    assert transform(s2, "monthly", "sum_12m") == []


def test_quarterly_qoq_and_yoy():
    s = [("2025-01-01", 100.0), ("2025-04-01", 101.0), ("2025-07-01", 102.0), ("2025-10-01", 103.0), ("2026-01-01", 104.0)]
    assert transform(s, "quarterly", "pct_qoq")[0] == ("2025-04-01", 1.0)
    assert transform(s, "quarterly", "pct_yoy") == [("2026-01-01", 4.0)]


def test_growth_transform_rejected_for_wrong_frequency():
    with pytest.raises(ValueError):
        transform([("2026-01-01", 1.0)], "daily", "pct_yoy")


# -------------------------------------------------------------- comparisons
def test_monthly_comparisons_relative_to_latest_observation():
    s = monthly(2024, 9, [float(i) for i in range(13)])  # Sep 2024 .. Sep 2025
    c = comparisons(s, "monthly")
    assert c["latest"] == {"date": "2025-09-01", "value": 12.0}
    got = {x["key"]: (x["date"], x["value"]) for x in c["comparisons"]}
    assert got == {
        "-1M": ("2025-08-01", 11.0),
        "-2M": ("2025-07-01", 10.0),
        "-3M": ("2025-06-01", 9.0),
        "-12M": ("2024-09-01", 0.0),
    }


def test_missing_month_shown_as_none_not_shifted():
    s = monthly(2025, 1, [1.0, 2.0, 3.0, 4.0])
    del s[1]  # Feb missing
    got = {x["key"]: x for x in comparisons(s, "monthly")["comparisons"]}
    assert got["-2M"]["value"] is None and got["-2M"]["date"] == "2025-02-01"
    assert got["-1M"]["value"] == 3.0


def test_quarterly_comparisons():
    s = [("2025-07-01", 1.0), ("2025-10-01", 2.0), ("2026-01-01", 3.0), ("2026-04-01", 4.0)]
    got = {x["key"]: x["date"] for x in comparisons(s, "quarterly")["comparisons"]}
    assert got == {"-1Q": "2026-01-01", "-2Q": "2025-10-01", "-3Q": "2025-07-01"}


def test_daily_weekend_and_holiday_handling():
    # Business days only; latest Monday 2026-11-23. -1M target 2026-10-23 (Fri) exists.
    # Remove 2026-08-21 (Fri) to simulate a holiday: -3M target 2026-08-23 (Sun) -> nearest earlier = 2026-08-20.
    d = dt.date(2025, 11, 1)
    s = []
    while d <= dt.date(2026, 11, 23):
        if d.weekday() < 5 and d != dt.date(2026, 8, 21):
            s.append((d.isoformat(), float(d.toordinal() % 100)))
        d += dt.timedelta(days=1)
    got = {x["key"]: x for x in comparisons(s, "daily")["comparisons"]}
    assert got["Prev."]["date"] == "2026-11-20"  # previous trading day (Friday)
    assert got["-1M"]["date"] == "2026-10-23"
    assert got["-3M"]["target"] == "2026-08-23" and got["-3M"]["date"] == "2026-08-20"
    assert got["-1Y"]["target"] == "2025-11-23" and got["-1Y"]["date"] == "2025-11-21"


def test_shift_months_clamps_month_end():
    assert shift_months(dt.date(2026, 3, 31), -1) == dt.date(2026, 2, 28)


def test_weekly_52w_nearest_earlier():
    s = [((dt.date(2025, 1, 4) + dt.timedelta(days=7 * i)).isoformat(), float(i)) for i in range(60)]
    c = comparisons(s, "weekly")
    got = {x["key"]: x for x in c["comparisons"]}
    latest = dt.date.fromisoformat(c["latest"]["date"])
    assert got["-1W"]["date"] == (latest - dt.timedelta(days=7)).isoformat()
    assert got["-52W"]["date"] == (latest - dt.timedelta(days=364)).isoformat()


# ---------------------------------------------------------- publication dates
CAL = ["2026-07-30", "2026-08-28", "2026-09-25", "2026-10-29", "2026-11-26", "2026-12-23", "2027-01-29"]


def test_gdp_stages_and_dates():
    # Q3 2026 advance 29 Oct, second 26 Nov. Today 1 Dec.
    info = publication_info(
        obs_vintages=[{"realtime_start": "2026-10-29", "realtime_end": "2026-11-25", "value": "2.8"},
                      {"realtime_start": "2026-11-26", "realtime_end": "9999-12-31", "value": "2.9"}],
        vintage_dates=["2026-10-29", "2026-11-26"],
        release_dates=CAL,
        today=dt.date(2026, 12, 1),
        stages=["Advance estimate", "Second estimate", "Third estimate"],
    )
    assert info["published_on"] == "2026-11-26"
    assert info["first_published"] == "2026-10-29"
    assert info["stage"] == "Second estimate"
    assert info["next_release"] == "2026-12-23"


def test_release_day_before_data_posted_shows_today_as_next():
    info = publication_info(
        obs_vintages=[{"realtime_start": "2026-10-29", "realtime_end": "9999-12-31", "value": "2.8"}],
        vintage_dates=["2026-10-29"], release_dates=CAL, today=dt.date(2026, 11, 26),
    )
    assert info["next_release"] == "2026-11-26"


def test_past_dates_never_returned_as_next_release():
    info = publication_info(
        obs_vintages=[{"realtime_start": "2026-10-29", "realtime_end": "9999-12-31", "value": "1"}],
        vintage_dates=["2026-10-29"], release_dates=["2026-10-29", "2026-11-05"], today=dt.date(2026, 11, 23),
    )
    assert info["next_release"] is None  # 5 Nov has passed; nothing scheduled -> "Not scheduled"


def test_unverified_publication_date_is_not_shown():
    # FRED posted the value on a date that is not in the release calendar
    info = publication_info(
        obs_vintages=[{"realtime_start": "2026-10-30", "realtime_end": "9999-12-31", "value": "1"}],
        vintage_dates=["2026-10-30"], release_dates=CAL, today=dt.date(2026, 11, 2),
    )
    assert info["published_on"] is None and info["verified"] is False


def test_missing_values_in_vintages_ignored():
    info = publication_info(
        obs_vintages=[{"realtime_start": "2026-09-25", "realtime_end": "2026-10-28", "value": "."},
                      {"realtime_start": "2026-10-29", "realtime_end": "9999-12-31", "value": "1.2"}],
        vintage_dates=["2026-09-25", "2026-10-29"], release_dates=CAL, today=dt.date(2026, 11, 2),
    )
    assert info["first_published"] == "2026-10-29"


# ------------------------------------------------------------- metadata
def test_metadata_check_accepts_and_rejects():
    meta = {"title": "Real Gross Domestic Product", "units": "Percent Change from Preceding Period, Seasonally Adjusted Annual Rate",
            "frequency_short": "Q", "seasonal_adjustment_short": "SAAR"}
    chk = {"title": ["Real Gross Domestic Product"], "units": ["percent change", "annual rate"], "frequency": "Q", "sa": "SA"}
    assert check_metadata(meta, chk, "quarterly") == []
    assert check_metadata(dict(meta, units="Billions of Chained 2017 Dollars"), chk, "quarterly")
    assert check_metadata(dict(meta, frequency_short="A"), chk, "quarterly")
    assert check_metadata(dict(meta, seasonal_adjustment_short="NSA"), chk, "quarterly")


def test_alternative_keywords():
    assert check_metadata({"title": "Quits: Total Nonfarm", "units": "Rate", "frequency_short": "M",
                           "seasonal_adjustment_short": "SA"},
                          {"title": ["Quits"], "units": ["rate|percent"], "sa": "SA"}, "monthly") == []


def test_delay_note_detected():
    assert source_delay_note({"notes": "Copyright. At the request of the source, the data is delayed by 1 month. More."})
    assert source_delay_note({"notes": "Nothing to see."}) is None


def test_validate_series_rejects_bad_data():
    today = dt.date(2026, 11, 23)
    assert validate_series([("2026-11-20", 1.0), ("2026-11-19", 2.0)], "daily", today)
    assert validate_series([("2026-12-20", 1.0)], "daily", today)
    assert validate_series([("2026-10-15", 1.0)], "monthly", today)
    assert validate_series([("2026-10-01", float("nan"))], "monthly", today)
    assert validate_series([("2026-10-01", 1.0)], "monthly", today) == []
