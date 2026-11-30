"""Excel workbook and CSV exports (built in GitHub Actions, served by GitHub Pages).

Numbers stay numeric: no % signs or thousands separators in values. Units are in
their own column."""
from __future__ import annotations

import csv
import datetime as dt

from common import DATA, parse_date

FREQ_ORDER = ["daily", "weekly", "monthly", "quarterly"]
FREQ_LABEL = {"daily": "Daily", "weekly": "Weekly", "monthly": "Monthly", "quarterly": "Quarterly"}
REF_LABEL = {"daily": "Market date", "weekly": "Week ending", "monthly": "Reference month", "quarterly": "Reference quarter"}
COMP_KEYS = {
    "daily": ["Prev.", "-1M", "-3M", "-1Y"],
    "weekly": ["-1W", "-2W", "-3W", "-52W"],
    "monthly": ["-1M", "-2M", "-3M", "-12M"],
    "quarterly": ["-1Q", "-2Q", "-3Q"],
}
STATUS_LABEL = {
    "current": "Current", "stale": "Stale (last verified value)", "outstanding": "Release outstanding",
    "delayed_source": "Delayed on FRED", "discontinued": "Discontinued",
}


def period_label(iso: str | None, freq: str) -> str:
    if not iso:
        return ""
    d = parse_date(iso)
    if freq == "monthly":
        return d.strftime("%b %Y")
    if freq == "quarterly":
        return f"Q{(d.month - 1) // 3 + 1} {d.year}"
    return d.strftime("%d %b %Y")


def uk_date(iso: str | None) -> str:
    return parse_date(iso).strftime("%d %b %Y") if iso else ""


def rows_for(ind: dict, e: dict) -> dict:
    freq = ind["frequency"]
    pub = e.get("publication") or {}
    row = {
        "Indicator": ind["name"],
        "Frequency": FREQ_LABEL[freq],
        "Latest": e["latest"]["value"],
        "Reference period": period_label(e["latest"]["date"], freq),
        "Published on": pub.get("published_on"),
        "Release stage": pub.get("stage") or "",
        "Next release": pub.get("next_release"),
    }
    cells = {c["key"]: c for c in e.get("comparisons", [])}
    for i, key in enumerate(COMP_KEYS[freq], start=1):
        c = cells.get(key, {})
        row[f"Comparison {i}"] = key
        row[f"Comparison {i} value"] = c.get("value")
        row[f"Comparison {i} period"] = period_label(c.get("date"), freq)
    row.update({
        "Unit": ind.get("unit"),
        "Seasonal adjustment": ind.get("seasonal_adjustment") or "",
        "Source": ind.get("source"),
        "Series ID": ind.get("series_id") or "",
        "Series URL": ind.get("series_url") or "",
        "Status": STATUS_LABEL.get(e.get("status"), e.get("status")),
        "Last retrieved (UTC)": (e.get("last_retrieved") or "").replace("T", " ")[:16],
    })
    row["_decimals"] = int(ind.get("decimals", 1))
    return row


def write_exports(reg: dict, obs_doc: dict) -> None:
    entries = obs_doc["indicators"]
    from build_data import registry_for_frontend  # local import avoids a cycle at load

    inds = registry_for_frontend(reg)["indicators"]
    cats = reg["categories"]
    all_rows = []
    for cat in cats:
        for freq in FREQ_ORDER:
            for ind in inds:
                if ind["category"] == cat["id"] and ind["frequency"] == freq and ind["id"] in entries:
                    r = rows_for(ind, entries[ind["id"]])
                    all_rows.append((cat["name"], r))

    # ------------------------------------------------------------------ CSV
    if all_rows:
        fields = ["Category"] + [k for k in all_rows[0][1].keys() if not k.startswith("_")]
        with open(DATA / "economic-data.csv", "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            for cat_name, r in all_rows:
                out = {k: v for k, v in r.items() if not k.startswith("_")}
                out["Published on"] = uk_date(r["Published on"])
                out["Next release"] = uk_date(r["Next release"])
                w.writerow({"Category": cat_name, **out})

    # ----------------------------------------------------------------- XLSX
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError:
        return
    wb = Workbook()
    info = wb.active
    info.title = "Read me"
    gen = obs_doc["meta"]["generated_at"]
    info.append(["US Macroeconomic Data Dashboard: export"])
    info.append(["Generated (UTC)", gen.replace("T", " ")[:16]])
    info.append(["Values", "Numeric. Units are given in the Unit column; no % signs are embedded in values."])
    info.append(["Published on", "Official release date of the displayed value, matched to the FRED release calendar. Blank = not available."])
    info.append(["Next release", "Next officially scheduled release date. Blank = not scheduled."])
    info.append(["Comparisons", "Relative to each series' own latest observation; the period of each comparison is given alongside."])
    info["A1"].font = Font(bold=True, size=12)
    info.column_dimensions["A"].width = 18
    info.column_dimensions["B"].width = 110

    head_fill = PatternFill("solid", fgColor="F2F2F2")
    for cat in cats:
        ws = wb.create_sheet(title=cat["name"][:31].replace("/", "-"))
        r_i = 1
        for freq in FREQ_ORDER:
            rows = [r for c, r in all_rows if c == cat["name"] and r["Frequency"] == FREQ_LABEL[freq]]
            if not rows:
                continue
            ws.cell(row=r_i, column=1, value=f"{FREQ_LABEL[freq]} indicators").font = Font(bold=True)
            r_i += 1
            headers = ["Indicator", "Latest", REF_LABEL[freq], "Published on", "Release stage", "Next release"]
            for k in COMP_KEYS[freq]:
                headers += [k, f"{k} period"]
            headers += ["Unit", "Seasonal adjustment", "Source", "Series ID", "Status", "Last retrieved (UTC)", "Series URL"]
            for c_i, h in enumerate(headers, start=1):
                cell = ws.cell(row=r_i, column=c_i, value=h)
                cell.font = Font(bold=True)
                cell.fill = head_fill
                cell.alignment = Alignment(wrap_text=True, vertical="top")
            r_i += 1
            for r in rows:
                vals = [r["Indicator"], r["Latest"], r["Reference period"],
                        dt.date.fromisoformat(r["Published on"]) if r["Published on"] else None,
                        r["Release stage"],
                        dt.date.fromisoformat(r["Next release"]) if r["Next release"] else None]
                for i in range(1, len(COMP_KEYS[freq]) + 1):
                    vals += [r[f"Comparison {i} value"], r[f"Comparison {i} period"]]
                vals += [r["Unit"], r["Seasonal adjustment"], r["Source"], r["Series ID"], r["Status"],
                         r["Last retrieved (UTC)"], r["Series URL"]]
                num_fmt = "#,##0" + ("." + "0" * r["_decimals"] if r["_decimals"] > 0 else "")
                num_fmt = f"{num_fmt};-{num_fmt}"
                value_cols = {2} | {7 + 2 * i for i in range(len(COMP_KEYS[freq]))}
                for c_i, v in enumerate(vals, start=1):
                    cell = ws.cell(row=r_i, column=c_i, value=v)
                    if isinstance(v, dt.date):
                        cell.number_format = "dd mmm yyyy"
                    elif c_i in value_cols and isinstance(v, (int, float)):
                        cell.number_format = num_fmt
                r_i += 1
            r_i += 1
        ws.column_dimensions["A"].width = 52
        for c in range(2, 30):
            ws.column_dimensions[get_column_letter(c)].width = 13
        ws.freeze_panes = "B1"
    wb.save(DATA / "economic-data.xlsx")
