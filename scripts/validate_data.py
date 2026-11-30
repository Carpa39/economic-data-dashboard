"""Final quality gate, run after build_data.py and before anything is committed or
published. Exit code 1 blocks the commit and the deployment; the previously
published data stay live.

Usage:  python scripts/validate_data.py [--data-dir data]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import DATA, load_registry, parse_date, period_index  # noqa: E402
from transforms import COMPARISON_SPECS, TOLERANCE_DAYS  # noqa: E402

ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validate(data_dir: Path) -> list[str]:
    errs: list[str] = []
    reg = {i["id"]: i for i in load_registry()["indicators"]}
    try:
        obs = json.loads((data_dir / "observations.json").read_text(encoding="utf-8"))
        status = json.loads((data_dir / "update-status.json").read_text(encoding="utf-8"))
        json.loads((data_dir / "indicators.json").read_text(encoding="utf-8"))
    except Exception as exc:
        return [f"cannot read data files: {exc}"]

    run_date = status.get("us_date_used_for_calendars")
    for iid, e in obs.get("indicators", {}).items():
        ind = reg.get(iid)
        p = f"{iid}:"
        if not ind:
            errs.append(f"{p} not in registry")
            continue
        if ind["status"] != "implemented":
            errs.append(f"{p} displayed but registry status is {ind['status']}")
        freq = ind["frequency"]
        latest = e.get("latest") or {}
        if not is_num(latest.get("value")):
            errs.append(f"{p} latest value is not a finite number")
        ld = latest.get("date")
        if not (isinstance(ld, str) and ISO.match(ld)):
            errs.append(f"{p} latest date invalid: {ld}")
            continue
        latest_d = parse_date(ld)

        specs = dict(COMPARISON_SPECS[freq])
        for c in e.get("comparisons", []):
            if c.get("value") is not None and not is_num(c["value"]):
                errs.append(f"{p} comparison {c.get('key')} not numeric")
            if c["key"] not in specs:
                errs.append(f"{p} unexpected comparison {c['key']}")
                continue
            k = specs[c["key"]]
            if freq in ("monthly", "quarterly"):
                if period_index(parse_date(c["date"]), freq) != period_index(latest_d, freq) - k:
                    errs.append(f"{p} {c['key']} period {c['date']} is not {k} periods before {ld}")
            elif c.get("date"):
                cd = parse_date(c["date"])
                if cd >= latest_d:
                    errs.append(f"{p} {c['key']} date {c['date']} not before latest {ld}")
                if c.get("target"):
                    td = parse_date(c["target"])
                    if not (td - dt.timedelta(days=TOLERANCE_DAYS[freq]) <= cd <= td):
                        errs.append(f"{p} {c['key']} date {c['date']} outside tolerance of target {c['target']}")
            if c.get("value") is not None and not c.get("date"):
                errs.append(f"{p} {c['key']} has a value without an observation date")

        pub = e.get("publication") or {}
        po, nr = pub.get("published_on"), pub.get("next_release")
        if po:
            if not ISO.match(po):
                errs.append(f"{p} published_on invalid")
            elif po < ld:
                errs.append(f"{p} published_on {po} precedes the reference period {ld}")
            elif run_date and po > run_date:
                errs.append(f"{p} published_on {po} is after the run date {run_date}")
        if nr:
            if not ISO.match(nr):
                errs.append(f"{p} next_release invalid")
            elif run_date and nr < run_date and e.get("status") != "stale":
                errs.append(f"{p} next_release {nr} is in the past")
        if freq == "daily" and (po or nr):
            errs.append(f"{p} daily series should not carry publication dates")
    return errs


def scan_for_secrets(root: Path) -> list[str]:
    errs = []
    key = os.environ.get("FRED_API_KEY", "").strip()
    pattern = re.compile(r"api_key=[0-9a-z]{32}")
    for path in list(root.rglob("*")):
        if path.is_dir() or ".git" in path.parts or path.suffix in (".xlsx", ".png"):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if key and key in text:
            errs.append(f"API key found in {path}")
        if pattern.search(text):
            errs.append(f"api_key parameter found in {path}")
    return errs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=str(DATA))
    ap.add_argument("--repo-root", default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args()
    errs = validate(Path(args.data_dir))
    errs += scan_for_secrets(Path(args.repo_root))
    if errs:
        print("VALIDATION FAILED:")
        for e in errs:
            print("  -", e)
        return 1
    print("Validation passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
