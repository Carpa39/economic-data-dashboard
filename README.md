# Macroeconomic Data Monitor (US)

A table-based dashboard of US macroeconomic indicators. Data are collected automatically by GitHub Actions from FRED (Federal Reserve Bank of St. Louis) and the US Treasury Fiscal Data API, validated, and published with GitHub Pages.

For each indicator the dashboard shows the latest value, the period it measures, the official date it was published, the next scheduled release, recent comparisons, the unit and the source. It contains no commentary, forecasts or recommendations.

---

## Contents

1. [Current status](#1-current-status)
2. [Deploy the dashboard (step by step)](#2-deploy-the-dashboard-step-by-step)
3. [Run the data collection now](#3-run-the-data-collection-now)
4. [Check the first run](#4-check-the-first-run)
5. [Troubleshooting](#5-troubleshooting)
6. [GitHub limits, costs and licensing](#6-github-limits-costs-and-licensing)
7. [Maintenance: add, change or remove indicators](#7-maintenance-add-change-or-remove-indicators)
8. [How the data are produced](#8-how-the-data-are-produced)
9. [Project structure](#9-project-structure)

---

## 1. Current status

| Item | Status |
|---|---|
| Dashboard (tables, search, sort, categories, copy, CSV, Excel, details panel, coverage view) | Built and tested in a browser against synthetic test data |
| Data pipeline (retrieval, transformations, comparisons, publication dates, stale handling, revisions, validation) | Built and tested against synthetic API responses |
| Live FRED retrieval | **Not yet run.** It needs your `FRED_API_KEY` secret. The first workflow run is the first live test. |
| Indicator catalogue | 122 indicators: 92 implemented, 10 awaiting integration, 19 require a licence, 1 unavailable. See `docs/COVERAGE.md`. |

**Safety net for the first live run.** Every implemented series is checked against FRED's own metadata (title, units, frequency, seasonal adjustment) on every run. If a series identifier is wrong, or FRED changes a series, the indicator is **withheld** and listed with the reason, rather than displayed with wrong data.

---

## 2. Deploy the dashboard (step by step)

You need a GitHub account and a free FRED API key (https://fred.stlouisfed.org/docs/api/api_key.html).

### Step 1. Create the repository

1. Sign in to GitHub. Click **+** (top right) > **New repository**.
2. Repository name: `economic-data-dashboard`.
3. Visibility: **Public** (GitHub Pages on a free account requires a public repository; see section 6).
4. Leave "Add a README" unticked. Click **Create repository**.

### Step 2. Upload the project files

1. Unzip the project on your computer.
2. On the new repository page, click **uploading an existing file**.
3. Open the unzipped `economic-data-dashboard` folder, select **everything inside it** and drag it into the browser window. Folders upload with their contents.
4. Click **Commit changes**.
5. **Check that the hidden `.github` folder arrived.** On the repository's main page you should see a `.github` folder. macOS and Windows hide folders that start with a dot, so they are often skipped.
   - If it is missing: click **Add file > Create new file**. In the name box type `.github/workflows/update-data.yml` (the slashes create the folders). Open `update-data.yml` from the unzipped project in a text editor, copy all of it, paste it in, and click **Commit changes**.
   - Alternative: GitHub Desktop (https://desktop.github.com) uploads hidden folders automatically.

### Step 3. Add the FRED API key as a secret

1. In the repository, open **Settings > Secrets and variables > Actions**.
2. Click **New repository secret**.
3. Name: `FRED_API_KEY` (exactly this).
4. Secret: paste your 32-character FRED key. Click **Add secret**.

The key is used only inside GitHub Actions. It is never written to the website, the data files or the code, and GitHub masks it in logs. The validation step also scans every file for the key and blocks publication if it appears.

### Step 4. Allow the workflow to write data

1. **Settings > Actions > General**.
2. Under **Workflow permissions**, select **Read and write permissions**. Click **Save**.

(The workflow also requests these permissions itself; some accounts require this setting as well.)

### Step 5. Turn on GitHub Pages

1. **Settings > Pages**.
2. Under **Build and deployment > Source**, choose **GitHub Actions**.

No branch needs to be selected. The workflow publishes the site.

### Step 6. Enable and run the workflow

1. Open the **Actions** tab. If GitHub asks, click **I understand my workflows, go ahead and enable them**.
2. Follow section 3 to run the first data collection.

### Step 7. Open the dashboard

After the run succeeds, the address is:

`https://YOUR-USERNAME.github.io/economic-data-dashboard/`

It is also shown in **Settings > Pages** and at the end of the "deploy" job in the Actions run. Bookmark it.

### Step 8. Scheduled updates

Nothing further is needed. The workflow runs at these UTC times (UK time is the same in winter, one hour later in summer):

| Time (UTC) | Days | Purpose |
|---|---|---|
| 06:23 | Every day | Overnight FRED updates, daily market series |
| 13:47 | Mon to Fri | After 08:30 US Eastern releases (CPI, payrolls, GDP, claims, PCE) |
| 15:37 | Mon to Fri | After 10:00 US Eastern releases (JOLTS, new home sales, UMich) |
| 21:41 | Mon to Fri | Afternoon releases (H.4.1, H.8, G.19) and FRED evening updates |

GitHub can start scheduled runs late (sometimes by 30 minutes or more). The dashboard shows the actual time of the last successful collection.

---

## 3. Run the data collection now

1. Open the **Actions** tab.
2. Click **Update data** in the left-hand list.
3. Click **Run workflow** (right-hand side) > **Run workflow**.
4. Wait for both jobs ("update" and "deploy") to show a green tick, usually 4 to 8 minutes. The first run takes longest because it downloads full histories.
5. Open the dashboard and click **Reload data**.

The dashboard's **Reload data** button only re-reads the files already published. It does not collect new data. Only the workflow does that.

---

## 4. Check the first run

### 4.1 In GitHub

Open the finished run > **update** job > **Collect and build data**. The last lines read, for example:

```
Done: 90/92 indicators current; 0 stale; 2 withheld (metadata mismatch); 0 without data; 431 FRED calls.
  [config_error] some_indicator: Withheld: series metadata does not match the registry (title lacks '...')
```

Any line marked `[config_error]` names the indicator and the exact mismatch. These indicators are not displayed. Section 7 explains how to correct them.

### 4.2 On the dashboard

- The header shows "Last successful data collection" in UK time.
- The **Coverage** tab lists every indicator with its integration and run status.

### 4.3 Cross-check against publishers

Before relying on the figures, compare these ten against the original releases once. Click the indicator name to see the source link, series identifier and publication date.

| Indicator | Where to compare |
|---|---|
| US 10-year Treasury yield | Federal Reserve H.15 release |
| Headline CPI, year-on-year | BLS CPI news release, table A (12-month, not seasonally adjusted) |
| Core CPI, year-on-year | BLS CPI news release, table A |
| Core PCE, year-on-year | BEA Personal Income and Outlays release |
| Nonfarm payrolls, monthly change | BLS Employment Situation, table B-1 |
| Unemployment rate | BLS Employment Situation, table A-1 |
| Real GDP growth (annualised) | BEA GDP release, table 1 |
| Initial jobless claims | Department of Labor weekly claims report |
| High-yield OAS | FRED series BAMLH0A0HYM2 (ICE data; no free primary source) |
| UMich 1-year inflation expectations | University of Michigan Surveys of Consumers (see note below) |

Known, documented differences:

- **PCE year-on-year and month-on-month** are calculated from the index published to three decimals. BEA calculates from unrounded data, so a 0.1 difference is possible in rare cases.
- **University of Michigan series.** FRED carries these with a delay at the publisher's request (FRED's series notes state this). The dashboard detects the note, shows the status "Delayed (FRED)", and withholds Published On and Next Release, because FRED's posting date is not the official release date. Preliminary mid-month readings are not on FRED.

---

## 5. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Run fails at "Check that the FRED API key secret exists" | The secret is missing or misnamed. It must be called `FRED_API_KEY` exactly (step 3). |
| Run fails with `HTTP 400 ... api_key` | The key is wrong. Copy it again from your FRED account and update the secret (Settings > Secrets > `FRED_API_KEY` > Update). |
| Run fails at "Commit data files" with a permission error | Set **Read and write permissions** (step 4). |
| "deploy" job fails with a Pages error | Set Pages source to **GitHub Actions** (step 5). |
| Some indicators show **Stale** | FRED or the Treasury did not respond for that series at the last run. The last verified value stays visible. It normally clears at the next run. |
| An indicator shows **Withheld** | Its FRED metadata does not match the registry. See section 7.3. |
| An indicator shows **Outstanding** | A scheduled release date has passed and FRED has not yet posted the data (or the release was postponed). It clears when the data arrive. |
| Yellow banner: "last successful data collection was ..." | Scheduled runs have stopped. Open Actions; if GitHub shows "This scheduled workflow is disabled", click **Enable workflow**. |
| Run fails at "Validate data" | A built-in consistency check failed (the log lists the reason). Nothing is published, so the dashboard keeps the last good data. If it persists, the log text identifies the indicator. |
| Run fails at "Run unit tests" | A code change broke a calculation. Revert the last change to the `scripts/` folder. |
| Dashboard opened from your computer shows "Could not load the data files" | Browsers block local file reads. Use the GitHub Pages address. |

---

## 6. GitHub limits, costs and licensing

**Costs.** FRED, the Treasury Fiscal Data API, GitHub Actions on public repositories and GitHub Pages are free. No paid service is used.

**Public visibility.** A GitHub Pages site on a free account is publicly accessible to anyone with the address, and the repository must be public. The page asks search engines not to index it, but that is not access control. The API key stays private.

**Copyrighted series (decision for you).** FRED marks some series as copyrighted by their publishers (for example ICE BofA spreads, S&P Case-Shiller, Cboe VIX, University of Michigan). FRED's terms ask users to obtain the copyright holder's permission for uses beyond personal use. Republishing those series on a public page may need permission. The dashboard detects the copyright note and shows it in each indicator's details. To keep such series off the public site, open `config/indicators.yaml` and change

```yaml
  publish_copyrighted_series: true
```

to `false`. They will then be listed as "Withheld (copyright)". Please check this with your compliance team; this is not legal advice.

**Scheduled-run pauses.** GitHub disables scheduled workflows in public repositories after 60 days without repository activity. The data commits made by the workflow are repository activity, so this should not normally occur, but if it does GitHub emails you and the dashboard shows a warning (see Troubleshooting).

**Timing.** Scheduled runs can be delayed at busy times. GitHub's Node.js and action versions are updated periodically; if GitHub shows a deprecation warning in the run log, update the version numbers in `.github/workflows/update-data.yml` (for example `actions/checkout@v5` to a newer major version).

**FRED limits.** FRED rate-limits requests. The client spaces calls and retries on rate-limit responses. A typical run makes about 250 calls (430 on the first run).

---

## 7. Maintenance: add, change or remove indicators

All indicators are defined in **`config/indicators.yaml`**. You can edit it directly on GitHub (open the file > pencil icon > edit > **Commit changes**). Committing starts a run automatically.

### 7.1 Add a FRED indicator

1. Find the series on https://fred.stlouisfed.org and note its identifier (shown in brackets after the title, e.g. `UNRATE`), units, frequency and seasonal adjustment.
2. Copy an existing block of the same frequency and edit it. Example (illustrative):

```yaml
- id: unrate_16_19           # unique, lower case, no spaces
  name: Unemployment rate, 16-19 years
  category: labour            # rates, inflation, labour, growth, consumer, housing, credit, markets, fiscal
  frequency: monthly          # daily, weekly, monthly, quarterly
  status: implemented
  source: BLS
  source_url: https://www.bls.gov/cps/
  series_id: LNS14000012
  transform: level            # level, pct_mom, pct_qoq, pct_yoy, diff, sum_12m
  decimals: 1
  unit: "%"
  seasonal_adjustment: SA
  definition: Unemployment rate for persons aged 16 to 19.
  check: {title: ["Unemployment Rate", "16-19"], units: ["percent"], frequency: M, sa: SA}
```

3. The `check` keywords must appear in FRED's title and units. Use words you can see on the FRED series page. This check protects you from a mistyped identifier.
4. Commit. The next run picks it up.

Rules the pipeline enforces:

- Do not apply `pct_yoy` or `pct_mom` to a series that is already a rate of change (for example `A191RL1Q225SBEA`); use `level`.
- Use `scale: 0.001` to show `$ millions` as `$ billions`, `scale: 100` to show percentage points as basis points.
- Use `stages` only where successive releases have names (e.g. GDP advance, second, third estimate).

### 7.2 Remove or pause an indicator

Change `status: implemented` to `status: awaiting` and add a `notes:` line explaining why. Deleting the block also works. Historical files for it remain in `data/` and can be deleted manually.

### 7.3 Fix a withheld indicator

The run log and the Coverage tab show the reason, for example `units lack 'billions' (FRED units: Millions of Dollars)`. Open the FRED series page and either correct the `series_id`, or update the `check` keywords and, if units changed, the `scale` and `unit`.

### 7.4 Integrate an "awaiting" indicator from another source

Add a provider module in `scripts/providers/` (see `treasury.py` as a pattern: a function returning `[(date, value), ...]`), register it in `scripts/fetch_data.py` and `scripts/build_data.py` (the `provider == ...` branch), then set `provider:` and `series_id:` in the registry entry.

### 7.5 Add another country later

Add entries with `country: UK` (or `EA`, `CN`). The country selector appears automatically. For UK and euro-area series, providers for the ONS, Bank of England and ECB APIs would be added as in 7.4; many are also on FRED.

### 7.6 Run the tests locally (optional)

```bash
pip install -r requirements.txt
python -m pytest -q tests
```

---

## 8. How the data are produced

**Retrieval.** `scripts/build_data.py` fetches each source series once per run, with full history, plus FRED metadata. A failure for one series never stops the others.

**Validation per series.** FRED metadata must match the registry; dates must be valid and increasing; values must be finite numbers. FRED's missing-value marker (`.`) is treated as missing, never as zero. Failures keep the last verified value, marked **Stale**.

**Transformations.** Growth rates are calculated only between exactly matching periods (e.g. October against October a year earlier). Gaps are never filled. Rounding is half-up to the decimals stated in the registry. CPI 12-month changes use the not seasonally adjusted index and monthly changes the seasonally adjusted index, following BLS convention.

**Comparisons.** Relative to each series' own latest observation. Monthly: -1, -2, -3 and -12 months. Quarterly: -1, -2, -3 quarters. Weekly: -1, -2, -3 weeks and 52 weeks (364 days). Daily: previous trading day, -1 month, -3 months, -1 year, using the nearest earlier observation (within 7 days) when the target date is a weekend or holiday; the actual date is shown.

**Published on.** For the latest observation, the pipeline reads its vintage history from ALFRED (FRED's archive of past releases) and the series' vintage dates. A date is shown only if it also appears in FRED's release calendar for that release. The displayed date is the latest release that included the observation; the first publication date and the release stage (e.g. "Second estimate") are recorded. API retrieval dates are never used as publication dates. Otherwise the field reads "Not available".

**Next release.** The earliest future date in the FRED release calendar (which FRED compiles from publisher schedules) after the latest publication. Dates that have passed are never shown. If the calendar has no future date, "Not scheduled". Two quarterly series (GDI, corporate profits) carry a † because the next GDP release may not include them.

**Daily market series** use the market date as the reference date; there is no separate publication event.

**Revisions.** The latest values from the source are always used. When a displayed value changes for a period already shown, the change is recorded for 14 days and marked with a small "r" (hover for the previous value).

**Final gate.** `scripts/validate_data.py` re-checks every displayed figure (comparison periods, publication dates not after the run date, next release not in the past, no secrets in any file). If it fails, nothing is committed or published and the previous dataset stays live.

---

## 9. Project structure

```text
economic-data-dashboard/
├── index.html                  Dashboard page
├── css/styles.css              Styling
├── js/dashboard.js             Tables, search, sort, copy, exports, details panel
├── config/indicators.yaml      Indicator registry (edit this to maintain the dashboard)
├── data/                       Written by the workflow
│   ├── indicators.json         Registry as read by the dashboard
│   ├── observations.json       Latest values, comparisons, dates, recent history
│   ├── update-status.json      Run log and per-indicator status
│   ├── economic-data.xlsx      Excel workbook, one worksheet per category
│   ├── economic-data.csv       All indicators, latest snapshot
│   ├── series/<id>.csv         Full transformed history for each indicator
│   └── history/                Cached source data and release calendars (not published)
├── scripts/
│   ├── build_data.py           Main pipeline
│   ├── fetch_data.py           Retrieval and caching
│   ├── transforms.py           Calculations, comparisons, publication-date logic
│   ├── validate_data.py        Final quality gate
│   ├── export_files.py         Excel and CSV exports
│   ├── coverage_report.py      Writes docs/COVERAGE.md
│   ├── common.py               Shared helpers
│   └── providers/              fred.py, treasury.py
├── tests/                      Unit, pipeline and browser tests (synthetic data only)
├── docs/COVERAGE.md            Data coverage report
├── docs/TESTING.md             Testing report
├── .github/workflows/update-data.yml
└── requirements.txt
```
