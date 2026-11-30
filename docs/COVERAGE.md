# Data coverage report

Generated from `config/indicators.yaml` and the latest run (`data/update-status.json`).

| Integration status | Count |
|---|---|
| Implemented | 92 |
| Awaiting integration | 10 |
| Requires licence | 19 |
| Unavailable | 1 |
| **Total catalogue** | **122** |

Latest run, implemented indicators: config_error: 3, current: 88, delayed_source: 1.

## Interest Rates and Treasury Markets

| Indicator | Freq. | Status | Last run | Source | Series ID | Transform | Notes |
|---|---|---|---|---|---|---|---|
| US 2-year Treasury yield | daily | Implemented | current | Federal Reserve Board (H.15) | DGS2 | level |  |
| US 5-year Treasury yield | daily | Implemented | current | Federal Reserve Board (H.15) | DGS5 | level |  |
| US 10-year Treasury yield (core) | daily | Implemented | current | Federal Reserve Board (H.15) | DGS10 | level |  |
| US 30-year Treasury yield | daily | Implemented | current | Federal Reserve Board (H.15) | DGS30 | level |  |
| 10-year minus 2-year Treasury spread | daily | Implemented | current | Federal Reserve Bank of St. Louis (from H.15) | T10Y2Y | level |  |
| 10-year minus 3-month Treasury spread | daily | Implemented | current | Federal Reserve Bank of St. Louis (from H.15) | T10Y3M | level |  |
| 5-year real Treasury yield (TIPS) | daily | Implemented | current | Federal Reserve Board (H.15) | DFII5 | level |  |
| 10-year real Treasury yield (TIPS) | daily | Implemented | current | Federal Reserve Board (H.15) | DFII10 | level |  |
| Effective Federal Funds Rate | daily | Implemented | current | Federal Reserve Bank of New York | EFFR | level |  |
| Federal Funds target range, upper limit | daily | Implemented | current | Federal Reserve Board (FOMC) | DFEDTARU | level |  |
| Federal Funds target range, lower limit | daily | Implemented | current | Federal Reserve Board (FOMC) | DFEDTARL | level |  |
| 10-year Treasury term premium (Kim-Wright) | daily | Implemented | current | Federal Reserve Board (Kim-Wright three-factor model) | THREEFYTP10 | level | The New York Fed ACM term premium is a different model and is not on FRED. |
| 5-year breakeven inflation | daily | Implemented | current | Federal Reserve Bank of St. Louis (from H.15) | T5YIE | level |  |
| 10-year breakeven inflation | daily | Implemented | current | Federal Reserve Bank of St. Louis (from H.15) | T10YIE | level |  |
| 5-year, 5-year forward inflation compensation | daily | Implemented | current | Federal Reserve Bank of St. Louis (from H.15) | T5YIFR | level |  |

## Inflation and Inflation Expectations

| Indicator | Freq. | Status | Last run | Source | Series ID | Transform | Notes |
|---|---|---|---|---|---|---|---|
| Headline CPI, year-on-year (core) | monthly | Implemented | current | BLS | CPIAUCNS | pct_yoy |  |
| Headline CPI, month-on-month | monthly | Implemented | current | BLS | CPIAUCSL | pct_mom |  |
| Core CPI, year-on-year (core) | monthly | Implemented | current | BLS | CPILFENS | pct_yoy |  |
| Core CPI, month-on-month | monthly | Implemented | current | BLS | CPILFESL | pct_mom |  |
| Headline PCE inflation, year-on-year | monthly | Implemented | current | BEA | PCEPI | pct_yoy |  |
| Core PCE inflation, year-on-year (core) | monthly | Implemented | current | BEA | PCEPILFE | pct_yoy |  |
| Core PCE inflation, month-on-month | monthly | Implemented | current | BEA | PCEPILFE | pct_mom |  |
| Producer Price Index, final demand, month-on-month | monthly | Implemented | current | BLS | PPIFIS | pct_mom | PPI final demand 12-month change (BLS uses the not seasonally adjusted index) awaits verification of the NSA series identifier. |
| Employment Cost Index, total compensation, quarter-on-quarter | quarterly | Implemented | current | BLS | ECIALLCIV | pct_qoq |  |
| University of Michigan 1-year inflation expectations (core) | monthly | Implemented | current | University of Michigan, Surveys of Consumers | MICH | level | FRED states when a source requires a publication delay. If the FRED series notes report a delay, the dashboard withholds the Published On and Next Release fields for this series (they would reflect FRED's posting date, not the official release), and shows the delay in the status column. Preliminary mid-month readings are not carried by FRED. |
| University of Michigan 5-10-year inflation expectations | monthly | Awaiting integration |  | University of Michigan, Surveys of Consumers |  |  | Not on FRED. Published on the Surveys of Consumers website; terms of reuse and the stability of the download files need to be confirmed before automated retrieval. |
| New York Fed 1-year inflation expectations (SCE) | monthly | Awaiting integration |  | Federal Reserve Bank of New York, Survey of Consumer Expectations |  |  | Not on FRED. Published as an Excel workbook on the New York Fed website; a parser is required and must be tested against the workbook layout. |
| New York Fed 3-year inflation expectations (SCE) | monthly | Awaiting integration |  | Federal Reserve Bank of New York, Survey of Consumer Expectations |  |  | As for SCE 1-year. |
| New York Fed 5-year inflation expectations (SCE) | monthly | Awaiting integration |  | Federal Reserve Bank of New York, Survey of Consumer Expectations |  |  | As for SCE 1-year. |
| Trimmed-mean PCE inflation, 12-month (Dallas Fed) | monthly | Implemented | current | Federal Reserve Bank of Dallas | PCETRIM12M159SFRBDAL | level | The request listed "Cleveland Fed trimmed-mean PCE". The Cleveland Fed publishes trimmed-mean and median CPI; the trimmed-mean PCE measure is published by the Dallas Fed. Both are listed under their correct names rather than substituted. |
| Trimmed-mean CPI, monthly annualised (Cleveland Fed) | monthly | Implemented | current | Federal Reserve Bank of Cleveland | TRMMEANCPIM158SFRBCLE | level |  |
| Cleveland Fed inflation nowcast | daily | Awaiting integration |  | Federal Reserve Bank of Cleveland |  |  | Not on FRED. No documented public API identified; would require retrieval from the Cleveland Fed website. |

## Employment and Labour Markets

| Indicator | Freq. | Status | Last run | Source | Series ID | Transform | Notes |
|---|---|---|---|---|---|---|---|
| Nonfarm payroll employment, monthly change (core) | monthly | Implemented | current | BLS | PAYEMS | diff |  |
| Unemployment rate (U-3) (core) | monthly | Implemented | current | BLS | UNRATE | level |  |
| Underemployment rate (U-6) | monthly | Implemented | current | BLS | U6RATE | level |  |
| Initial jobless claims (core) | weekly | Implemented | current | US Department of Labor | ICSA | level |  |
| Continuing jobless claims | weekly | Implemented | current | US Department of Labor | CCSA | level |  |
| JOLTS job openings | monthly | Implemented | current | BLS | JTSJOL | level |  |
| JOLTS quits rate | monthly | Implemented | current | BLS | JTSQUR | level |  |
| JOLTS hiring rate | monthly | Implemented | current | BLS | JTSHIR | level |  |
| JOLTS layoffs and discharges rate | monthly | Implemented | current | BLS | JTSLDR | level |  |
| Average hourly earnings, year-on-year | monthly | Implemented | current | BLS | CES0500000003 | pct_yoy |  |
| Average hourly earnings, month-on-month | monthly | Implemented | current | BLS | CES0500000003 | pct_mom |  |
| Labour force participation rate | monthly | Implemented | current | BLS | CIVPART | level |  |
| Employment-to-population ratio | monthly | Implemented | current | BLS | EMRATIO | level |  |
| Average weekly hours, all employees, total private | monthly | Implemented | current | BLS | AWHAETP | level |  |
| Sahm Rule recession indicator (real-time) | monthly | Implemented | current | Federal Reserve Bank of St. Louis (Claudia Sahm method, BLS data) | SAHMREALTIME | level |  |

## Economic Growth and Business Activity

| Indicator | Freq. | Status | Last run | Source | Series ID | Transform | Notes |
|---|---|---|---|---|---|---|---|
| Real GDP growth, quarter-on-quarter annualised (core) | quarterly | Implemented | config_error | BEA | A191RL1Q225SBEA | level | Withheld: series metadata does not match the registry (units lack 'annual rate' (FRED units: Percent Change from Preceding Period)) |
| Real GDP growth, year-on-year | quarterly | Implemented | current | BEA | GDPC1 | pct_yoy |  |
| Real final sales to private domestic purchasers | quarterly | Awaiting integration |  | BEA |  |  | Published by BEA in the GDP release. The FRED series identifier has not yet been verified, so it is not connected. |
| Real Gross Domestic Income growth, annualised | quarterly | Implemented | current | BEA | A261RL1Q225SBEA | level |  |
| Atlanta Fed GDPNow (nowcast) | quarterly | Implemented | current | Federal Reserve Bank of Atlanta | GDPNOW | level |  |
| Industrial production, month-on-month | monthly | Implemented | current | Federal Reserve Board (G.17) | INDPRO | pct_mom |  |
| Capacity utilisation, manufacturing | monthly | Implemented | current | Federal Reserve Board (G.17) | MCUMFN | level |  |
| ISM Manufacturing PMI | monthly | Requires licence |  | Institute for Supply Management |  |  | ISM data were withdrawn from FRED in 2016. Redistribution requires an ISM licence; headline figures are free to view on the ISM website but not via an API. |
| ISM Manufacturing New Orders | monthly | Requires licence |  | Institute for Supply Management |  |  | As for ISM Manufacturing PMI. |
| ISM Manufacturing Prices Paid | monthly | Requires licence |  | Institute for Supply Management |  |  | As for ISM Manufacturing PMI. |
| ISM Services PMI | monthly | Requires licence |  | Institute for Supply Management |  |  | As for ISM Manufacturing PMI. |
| ISM Services New Orders | monthly | Requires licence |  | Institute for Supply Management |  |  | As for ISM Manufacturing PMI. |
| ISM Services Prices Paid | monthly | Requires licence |  | Institute for Supply Management |  |  | As for ISM Manufacturing PMI. |
| Durable goods orders, month-on-month | monthly | Implemented | current | US Census Bureau (M3 survey) | DGORDER | pct_mom |  |
| Core capital goods orders, month-on-month | monthly | Implemented | current | US Census Bureau (M3 survey) | NEWORDER | pct_mom |  |
| Chicago Fed National Activity Index | monthly | Implemented | current | Federal Reserve Bank of Chicago | CFNAI | level |  |
| Conference Board Leading Economic Index | monthly | Requires licence |  | The Conference Board |  |  | Proprietary; data require a Conference Board subscription. Not on FRED. |
| NFIB Small Business Optimism Index | monthly | Unavailable |  | National Federation of Independent Business |  |  | Published as a PDF report. No official machine-readable feed or API identified. |

## Consumer Spending and Sentiment

| Indicator | Freq. | Status | Last run | Source | Series ID | Transform | Notes |
|---|---|---|---|---|---|---|---|
| Retail sales, month-on-month | monthly | Implemented | current | US Census Bureau | RSAFS | pct_mom |  |
| Retail sales control group | monthly | Awaiting integration |  | US Census Bureau |  |  | Requires derivation from four Census component series. Not connected until the component identifiers and the derivation are verified against the published release. |
| Real personal consumption expenditure, month-on-month | monthly | Implemented | current | BEA | PCEC96 | pct_mom |  |
| Real disposable personal income, month-on-month | monthly | Implemented | current | BEA | DSPIC96 | pct_mom |  |
| Personal saving rate | monthly | Implemented | current | BEA | PSAVERT | level |  |
| University of Michigan Consumer Sentiment Index | monthly | Implemented | delayed_source | University of Michigan, Surveys of Consumers | UMCSENT | level | See the note on University of Michigan 1-year inflation expectations regarding FRED publication delays and preliminary readings. Shown on FRED with a publisher-requested delay. |
| University of Michigan Current Economic Conditions Index | monthly | Awaiting integration |  | University of Michigan, Surveys of Consumers |  |  | Not on FRED. As for 5-10-year inflation expectations. |
| University of Michigan Consumer Expectations Index | monthly | Awaiting integration |  | University of Michigan, Surveys of Consumers |  |  | Not on FRED. As for 5-10-year inflation expectations. |
| Conference Board Consumer Confidence Index | monthly | Requires licence |  | The Conference Board |  |  | Proprietary; requires a Conference Board subscription. |
| Conference Board Consumer Expectations Index | monthly | Requires licence |  | The Conference Board |  |  | Proprietary; requires a Conference Board subscription. |
| Consumer credit, monthly change | monthly | Implemented | config_error | Federal Reserve Board (G.19) | TOTALSL | diff | Withheld: series metadata does not match the registry (units lack 'billions' (FRED units: Millions of U.S. Dollars)) |
| Household debt service ratio | quarterly | Implemented | current | Federal Reserve Board | TDSP | level |  |

## Housing and Property

| Indicator | Freq. | Status | Last run | Source | Series ID | Transform | Notes |
|---|---|---|---|---|---|---|---|
| Housing starts | monthly | Implemented | current | US Census Bureau | HOUST | level |  |
| Building permits | monthly | Implemented | current | US Census Bureau | PERMIT | level |  |
| New home sales | monthly | Implemented | current | US Census Bureau | HSN1F | level |  |
| Existing home sales | monthly | Requires licence |  | National Association of Realtors |  |  | NAR data are proprietary; FRED carries only a limited window under licence terms. Requires NAR data access. |
| Pending home sales | monthly | Requires licence |  | National Association of Realtors |  |  | Proprietary NAR data; not on FRED. |
| Case-Shiller US National Home Price Index, year-on-year | monthly | Implemented | current | S&P Dow Jones Indices | CSUSHPINSA | pct_yoy |  |
| FHFA House Price Index (purchase-only), month-on-month | monthly | Implemented | current | Federal Housing Finance Agency | HPIPONM226S | pct_mom |  |
| NAHB/Wells Fargo Housing Market Index | monthly | Awaiting integration |  | National Association of Home Builders |  |  | Not on FRED. Published on the NAHB website; terms of reuse and a stable machine-readable file need to be confirmed. |
| 30-year fixed mortgage rate (Freddie Mac PMMS) | weekly | Implemented | current | Freddie Mac | MORTGAGE30US | level |  |
| MBA mortgage purchase applications | weekly | Requires licence |  | Mortgage Bankers Association |  |  | Proprietary; requires an MBA subscription. |
| Months' supply of new houses for sale | monthly | Implemented | current | US Census Bureau | MSACSR | level |  |
| Housing Affordability Index | monthly | Requires licence |  | National Association of Realtors |  |  | Proprietary NAR data. |

## Credit and Financial Conditions

| Indicator | Freq. | Status | Last run | Source | Series ID | Transform | Notes |
|---|---|---|---|---|---|---|---|
| US High Yield option-adjusted spread (core) | daily | Implemented | current | ICE Data Indices (via FRED) | BAMLH0A0HYM2 | level | ICE licence terms limit the history FRED displays. Sufficient for the 1-year comparison. |
| US Investment Grade corporate option-adjusted spread | daily | Implemented | current | ICE Data Indices (via FRED) | BAMLC0A0CM | level |  |
| SLOOS, C&I lending standards (large and middle-market firms) | quarterly | Implemented | current | Federal Reserve Board (Senior Loan Officer Opinion Survey) | DRTSCILM | level |  |
| SLOOS, credit card lending standards | quarterly | Implemented | current | Federal Reserve Board (Senior Loan Officer Opinion Survey) | DRTSCLCC | level |  |
| SLOOS, C&I loan demand (large and middle-market firms) | quarterly | Implemented | current | Federal Reserve Board (Senior Loan Officer Opinion Survey) | DRSDCILM | level |  |
| Chicago Fed National Financial Conditions Index | weekly | Implemented | current | Federal Reserve Bank of Chicago | NFCI | level |  |
| Chicago Fed Adjusted National Financial Conditions Index | weekly | Implemented | current | Federal Reserve Bank of Chicago | ANFCI | level |  |
| Commercial and industrial bank loans, year-on-year | monthly | Implemented | current | Federal Reserve Board (H.8) | BUSLOANS | pct_yoy |  |
| Credit card delinquency rate (commercial banks) | quarterly | Implemented | current | Federal Reserve Board | DRCCLACBS | level |  |
| Single-family mortgage delinquency rate (commercial banks) | quarterly | Implemented | current | Federal Reserve Board | DRSFRMACBS | level |  |
| Federal Reserve total assets | weekly | Implemented | current | Federal Reserve Board (H.4.1) | WALCL | level |  |
| US M2 money supply, year-on-year | monthly | Implemented | current | Federal Reserve Board (H.6) | M2SL | pct_yoy |  |
| Bank reserve balances with Federal Reserve Banks | weekly | Implemented | config_error | Federal Reserve Board (H.4.1) | WRESBAL | level | Withheld: series metadata does not match the registry (units lack 'billions' (FRED units: Millions of U.S. Dollars)) |
| Overnight reverse repo facility balances | daily | Implemented | current | Federal Reserve Bank of New York | RRPONTSYD | level |  |

## Corporate Earnings and Financial Markets

| Indicator | Freq. | Status | Last run | Source | Series ID | Transform | Notes |
|---|---|---|---|---|---|---|---|
| Corporate profits (with IVA and CCAdj), quarter-on-quarter | quarterly | Implemented | current | BEA | CPROFIT | pct_qoq |  |
| S&P 500 forward earnings estimates | weekly | Requires licence |  | LSEG I/B/E/S, FactSet or S&P Global |  |  | Consensus estimates are proprietary. |
| S&P 500 forward P/E | daily | Requires licence |  | LSEG I/B/E/S, FactSet or S&P Global |  |  | Requires licensed consensus estimates. |
| S&P 500 earnings yield | daily | Requires licence |  | S&P Dow Jones Indices |  |  | Requires licensed index earnings data. |
| VIX volatility index | daily | Implemented | current | Cboe Global Markets (via FRED) | VIXCLS | level |  |
| ICE BofA MOVE Index | daily | Requires licence |  | ICE Data Indices |  |  | Proprietary ICE index; not on FRED. |
| S&P 500 equal-weight versus cap-weight performance | daily | Requires licence |  | S&P Dow Jones Indices |  |  | Index levels require an S&P DJI licence for redistribution. |
| Corporate default rates | monthly | Requires licence |  | Moody's or S&P Global Ratings |  |  | Rating-agency data are proprietary. |

## Fiscal Policy, Currencies and Commodities

| Indicator | Freq. | Status | Last run | Source | Series ID | Transform | Notes |
|---|---|---|---|---|---|---|---|
| Federal budget surplus or deficit, monthly | monthly | Implemented | current | US Treasury (Monthly Treasury Statement) | MTSDS133FMS | level |  |
| Federal budget surplus or deficit, rolling 12 months | monthly | Implemented | current | US Treasury (Monthly Treasury Statement) | MTSDS133FMS | sum_12m |  |
| Total public debt outstanding | daily | Implemented | current | US Treasury (Debt to the Penny) | debt_to_penny | level | Retrieved from the Treasury Fiscal Data API (no key required). The record date is the date the figure measures; Treasury publishes it the following business day. |
| Federal government interest payments (NIPA) | quarterly | Implemented | current | BEA | A091RC1Q027SBEA | level |  |
| Trade-weighted US dollar index, broad | daily | Implemented | current | Federal Reserve Board (H.10) | DTWEXBGS | level |  |
| WTI crude oil price | daily | Implemented | current | US Energy Information Administration | DCOILWTICO | level |  |
| Brent crude oil price | daily | Implemented | current | US Energy Information Administration | DCOILBRENTEU | level |  |
| Copper price (IMF, monthly average) | monthly | Implemented | current | International Monetary Fund (Primary Commodity Prices) | PCOPPUSDM | level | A monthly benchmark. Daily exchange prices (LME, COMEX) are licensed. |
| US trade balance, goods and services | monthly | Implemented | current | US Census Bureau and BEA | BOPGSTB | level |  |
| Federal government receipts, monthly | monthly | Implemented | current | US Treasury (Monthly Treasury Statement) | MTSR133FMS | level |  |
| Federal government outlays, monthly | monthly | Implemented | current | US Treasury (Monthly Treasury Statement) | MTSO133FMS | level |  |
