"""Write docs/COVERAGE.md from the registry and the latest run status.

Usage: python scripts/coverage_report.py"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import DATA, ROOT, load_registry, read_json  # noqa: E402

LABEL = {"implemented": "Implemented", "awaiting": "Awaiting integration", "licensed": "Requires licence",
         "unavailable": "Unavailable", "discontinued": "Discontinued"}


def main() -> None:
    reg = load_registry()
    status = (read_json(DATA / "update-status.json", default={}) or {}).get("indicators", {})
    cats = {c["id"]: c["name"] for c in reg["categories"]}
    inds = reg["indicators"]
    lines = ["# Data coverage report", "",
             "Generated from `config/indicators.yaml` and the latest run (`data/update-status.json`).", ""]
    counts = {}
    for i in inds:
        counts[i["status"]] = counts.get(i["status"], 0) + 1
    lines.append("| Integration status | Count |")
    lines.append("|---|---|")
    for k in ("implemented", "awaiting", "licensed", "unavailable", "discontinued"):
        if counts.get(k):
            lines.append(f"| {LABEL[k]} | {counts[k]} |")
    lines.append(f"| **Total catalogue** | **{len(inds)}** |")
    lines.append("")
    if status:
        rt = {}
        for v in status.values():
            rt[v["status"]] = rt.get(v["status"], 0) + 1
        lines.append("Latest run, implemented indicators: " + ", ".join(f"{k}: {v}" for k, v in sorted(rt.items())) + ".")
        lines.append("")
    for cid, cname in cats.items():
        lines += [f"## {cname}", "", "| Indicator | Freq. | Status | Last run | Source | Series ID | Transform | Notes |",
                  "|---|---|---|---|---|---|---|---|"]
        for i in inds:
            if i["category"] != cid:
                continue
            run = (status.get(i["id"]) or {}).get("status", "") if i["status"] == "implemented" else ""
            notes = " ".join(filter(None, [i.get("notes"), (status.get(i["id"]) or {}).get("message")])).replace("|", "/").replace("\n", " ")
            core = " (core)" if i.get("priority") == "core" else ""
            lines.append(f"| {i['name']}{core} | {i['frequency']} | {LABEL[i['status']]} | {run} | {i.get('source', '')} | "
                         f"{i.get('series_id') or ''} | {i.get('transform') or ''} | {notes} |")
        lines.append("")
    out = ROOT / "docs" / "COVERAGE.md"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
