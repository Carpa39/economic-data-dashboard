# Testing report

Date of testing: 23 Nov 2026. Environment: Linux, Python 3.13, Chromium (Playwright).

## Important limitation

The build environment could not reach FRED, the Treasury API or the University of Michigan site (outbound access to those hosts was blocked), and no FRED API key was available (by design: the key must stay in your GitHub secret). Therefore:

- **No live data were retrieved during testing.** The first scheduled or manual GitHub Actions run is the first live test.
- **The workflow has not been run on GitHub.** Its syntax was checked with `actionlint`.
- All pipeline and browser tests used **synthetic** API responses (`tests/fake_sources.py`). Synthetic output is only ever written to a temporary folder and is flagged, so the dashboard shows a red "TEST DATA" banner if it is ever loaded.
- FRED series identifiers were written from knowledge of FRED and are verified automatically against FRED metadata on every run (title keywords, units, frequency, seasonal adjustment). One release page was checked directly during the build: the Kim-Wright term premium series `THREEFYTP10` (FRED release 354). The CPI release page confirmed `CPIAUCSL`, `CPIAUCNS`, `CPILFESL` and `CPILFENS` exist with October 2026 as the latest month.

## What was tested and passed

### Calculations and logic (`tests/test_transforms.py`, 23 tests)

| Area | Checks |
|---|---|
| CPI year-on-year | Reproduces BLS's published 2.4% for September 2024 from the published index values (307.789 and 315.301) |
| Period matching | Year-on-year and month-on-month only between exact periods; a missing month gives no value rather than a shifted one |
| Rounding | Half-up (0.25 to 0.3, -0.25 to -0.3), not banker's rounding |
| Units | Percentage points to basis points (x100); payroll changes in thousands; rolling 12-month sums require all 12 months |
| Frequency guard | Growth transforms refused for incompatible frequencies |
| Monthly comparisons | Relative to the series' latest month (e.g. Sep: Aug, Jul, Jun, Sep a year earlier) |
| Quarterly comparisons | -1Q, -2Q, -3Q |
| Weekly comparisons | -1W and -52W (364 days), nearest earlier within 6 days |
| Daily, non-trading days | Weekend and holiday targets use the nearest earlier observation and report its actual date; month-end clamping (31 Mar to 28 Feb) |
| Publication dates | GDP advance/second estimate staging; first publication kept separately; dates not in the release calendar shown as "Not available"; missing vintage values ignored |
| Next release | Never a past date; release-day handling (today shown until data arrive); "Not scheduled" when the calendar has no future date |
| Metadata check | Accepts matching series; rejects wrong units, frequency or seasonal adjustment |
| Delay notes | Detects FRED's "data is delayed" note |
| Data validation | Rejects non-increasing dates, future-dated daily data, non-standard monthly dates and NaN |

### Pipeline end to end (`tests/test_pipeline.py`, 7 tests, synthetic API)

| Check | Result |
|---|---|
| Full run writes valid JSON, CSV, per-indicator history and XLSX; passes the final validation gate | Pass |
| Source outage on a second run keeps the last verified value, marks it Stale, other indicators still update | Pass |
| Source outage on the first run displays nothing (no zero, no placeholder) | Pass |
| Metadata mismatch withholds the indicator | Pass |
| Revised source value is detected and recorded | Pass |
| Delayed source withholds Published On and Next Release | Pass |
| API key absent from every output file | Pass |

### Browser tests (`tests/frontend_test.js`, 20 checks, synthetic data)

Drawer hidden on load; test-data banner; UK date format (DD MMM YYYY); UK-time timestamp (GMT/BST); search; category tabs; sort by indicator name and next release; copy table as tab-separated text with numeric values; collapse/expand; category CSV (UTF-8 BOM for Excel, no % in values); details panel and Escape to close; licensed indicators shown on request; coverage view; sticky table header; fixed indicator column on horizontal scroll; reload; no console errors; 3440 px ultrawide render. All passed.

### Other checks

| Check | Result |
|---|---|
| Excel workbook: one worksheet per category, numeric cells with number formats, real Excel dates (dd mmm yyyy) | Pass (inspected with openpyxl) |
| Workflow YAML | `actionlint`: no errors |
| Empty state before the first run | Dashboard shows "No data collected yet" with instructions |
| Secret scan in `validate_data.py` | Detected a planted test key in a file during development (then excluded the test harness by design) |

## What remains to be verified after your first run

1. The run log reports how many series passed the metadata check. Any `[config_error]` lines identify identifiers or keywords to correct (README section 7.3).
2. Published On dates against the publishers' release dates for the ten indicators in README section 4.3.
3. Next Release dates against the BLS, BEA and Census release schedules for a few indicators.
4. Latest values against the original releases (README section 4.3).
5. That the Treasury Fiscal Data API returns the expected field (`tot_pub_debt_out_amt`).
6. Behaviour of University of Michigan series on FRED (delay note detected or not).
