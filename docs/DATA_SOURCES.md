# Financial Data Sources Documentation (`DLprojet`)

## Project Context

This document catalogs and evaluates candidate financial data sources for **DLprojet**:

> **Financial Extreme Risk Analysis using Deep Learning (LSTM) and Extreme Value Theory (EVT – POT/GPD)**

The project aims to:
1. Analyze long-horizon historical financial market data and daily asset/index returns.
2. Model temporal volatility dynamics and return sequences using **Long Short-Term Memory (LSTM)** networks.
3. Model extreme left-tail losses using **Extreme Value Theory (EVT)**—specifically **Peaks Over Threshold (POT)** and the **Generalized Pareto Distribution (GPD)**.
4. Estimate dynamic tail risk metrics—**Value-at-Risk (VaR)** and **Expected Shortfall (ES)**—and build a risk monitoring dashboard.

---

## Verification & Governance Rules

- **Verification date**: 2026-12-04 (automated HTTP checks, Hugging Face Dataset API inspection, and public documentation searches).
- **Strict non-fabrication**: Only confirmed date ranges, file sizes, schemas, and licenses are reported. Unconfirmed attributes are explicitly marked **`Not verified`**.
- **Source classification**:
  - **Official Provider**: Exchange, central bank, international institution, or commercial market-data vendor.
  - **Community Dataset**: User-uploaded dataset on Kaggle or Hugging Face (provenance, adjustments, and survivorship bias must be audited before modeling).
  - **Search-Result Page**: Discovery URL only — **not** a confirmed dataset.
- **Security & storage hygiene**:
  - Never commit API keys, tokens (`kaggle.json`, Hugging Face tokens, API keys), or passwords to the repository (use `.env`, which is ignored by `.gitignore`).
  - Do not download multi-gigabyte datasets into the repository prior to source validation.

---

## Master Comparison Table

| # | Source Name | Category | Provenance Type | Frequency | Key Variables (Verified / Reported) | Coverage & Size | Access / Auth | License / Restrictions | Link Check Status | LSTM + EVT Relevance |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | [Nasdaq Data Link](#11-nasdaq-data-link) | Nasdaq | Official platform | Daily / varies by feed | Varies by dataset | Platform-wide (varies) | Mixed; API key required | Personal free tier; no redistribution | HTTP 200 | **Medium–High** (platform) |
| 2 | [Nasdaq Data Link API](#12-nasdaq-data-link-api) | Nasdaq | Official API docs | Time-series & tables | Varies by dataset | API access portal | Mixed; API key required | Rate-limited free tier | HTTP 200 | **Medium** (ingestion tool) |
| 3 | [Sharadar Equity Prices (`SHARADAR/SEP`)](#13-sharadar-equity-prices) | Nasdaq | Official commercial vendor | Daily (EOD) | OHLCV, unadj., split-adj., div+split-adj. | 1998–present (reported); >21,000 US equities | **Paid** + API key | Commercial / personal subscription | HTTP 200 (pricing gated) | **High** (if funded) |
| 4 | [S&P Index Prices (`BC/IP`)](#14-sp-index-prices) | Nasdaq | Official commercial vendor | Daily (EOD) | Ticker, Date, Open, High, Low, Close, Volume | >1,700 S&P indexes (date span not verified) | **Paid** + API key | Commercial / subscription | HTTP 200 (pricing gated) | **Medium–High** (if funded) |
| 5 | [Nasdaq Market Data](#15-nasdaq-market-data) | Nasdaq | Official exchange portal | Real-time & historical | Product-dependent | Product-dependent | **Paid** / Enterprise | Enterprise licensing | HTTP 200 | **Low** (for academic budget) |
| 6 | [S&P 500 Stocks (`andrewmvd`)](#21-sp-500-stocks-andrewmvdsp-500-stocks) | Kaggle | Community dataset | Daily | Date, Symbol, Open, High, Low, Close, Adj Close, Volume | Daily-updated; ~30–60+ MB (reported) | Free (Kaggle account / API key) | CC0 Public Domain (reported; verify on page) | HTTP 200 (JS-rendered) | **High** |
| 7 | [S&P 500 Daily Data (`myungchankim`)](#22-sp-500-daily-data-myungchankimsp-500-daily-data-19281230-to-20210919) | Kaggle | Community dataset | Daily | Date, Open, High, Low, Close, Volume (`Adj Close` not verified) | Title: 1927-12-30 to 2021-09-19 (slug says 19281230) | Free (Kaggle account / API key) | Not verified on page | HTTP 200 (JS-rendered) | **Medium–High** (stops in 2021) |
| 8–13 | [Kaggle Search Queries (6 links)](#23-kaggle-search-result-pages-not-confirmed-datasets) | Kaggle | Search-result pages | N/A | N/A | N/A | Free (Kaggle account) | Varies per dataset | HTTP 200 | **Discovery only** |
| 14 | [`NonCogito/S_and_P_500_dataset`](#31-noncogitos_and_p_500_dataset) | Hugging Face | Community dataset | Daily | `date`, `open`, `high`, `low`, `close`, `volume`, `change_percent`, `avg_vol_20d` + processed vol features | 1927-12-30 to 2024-04-15 (original); 1962-01-02+ (cleaned); size not verified | Free | **Not specified (`None`)** | HTTP 200 + API verified | **Very High** |
| 15 | [`helloadhavan/Stock-pile`](#32-helloadhavanstock-pile) | Hugging Face | Community dataset | Daily & weekly | `Date`, `Open`, `High`, `Low`, `Close`, `Volume`, `Dividends`, `Stock Splits`, `Ticker` | 750 companies (IPO–present); 5,385,871 rows; 101.3 MB Parquet | Free | **Apache-2.0** | HTTP 200 + API verified | **Very High** |
| 16 | [`syncster-data/historical-market-data`](#33-syncster-datahistorical-market-data) | Hugging Face | Community dataset | Intraday (1m, tick) & daily (macro/VIX/rates) | OHLCV / options / macro (varies by config) | Up to 2026-10-24; 6.08B rows; **66.90 GB** total (`sp500` 1m: 6.63 GB) | Free | `other` (research/education only, as-is) | HTTP 200 + API verified | **Medium** (too heavy for full download; useful for VIX/macro subsets) |
| 17 | [`paperswithbacktest/Stocks-Daily-Price`](#34-paperswithbackteststocks-daily-price) | Hugging Face | Commercial/research provider | Daily | `symbol`, `date`, `open`, `high`, `low`, `close`, `volume`, `adj_close`, `type` | 1962-01-02 to 2026-11-04 (reported); 41,555,822 rows | **Paid / Gated** (HF token + subscription) | `other` (paid subscription license) | HTTP 200 (README 401 gated) | **High** (if subscribed) |
| 18 | [`mospira/sp500-daily-candles-2025`](#35-mospirasp500-daily-candles-2025) | Hugging Face | Community dataset | Daily | `ticker`, `date`, `open`, `high`, `low`, `close`, `volume` | 2025-01-01 to 2025-10-04 (~9 months) | Free | **MIT** | HTTP 200 + API verified | **Low** (far too short for EVT) |
| 19 | [`jwigginton/timeseries-daily-sp500`](#36-jwiggintontimeseries-daily-sp500) | Hugging Face | Community dataset | Daily (inferred from name) | `symbol`, `date`, `open`, `high`, `low`, `close`, `adj_close`, `volume` | 4,026,556 rows; 153.0 MB Parquet; **date range not documented** | Free | **Not specified (`None`)** | HTTP 200 + API verified (empty README) | **Medium** (needs schema/date audit) |
| 20 | [`sogosonnet/SP500-Chart-Dataset`](#37-sogosonnetsp500-chart-dataset) | Hugging Face | Community dataset | 20-day chart windows (image modality) | `image` (PNG), `label`, `ticker`, `end_date`, `pct_return` | 2010-01 to 2025-03; 1,372,611 rows (API) / 1,374,694 images (README); **27.1 GB** | Free | **CC-BY-4.0** | HTTP 200 + API verified | **Low** (image dataset, not numerical OHLCV) |
| 21 | [CBOE](#41-cboe-cboe-global-markets) | Other | Official exchange | Daily & intraday | VIX index, options, volume/put-call stats | Product-dependent (multi-decade VIX history) | Mixed (basic CSVs free; DataShop/API paid) | Commercial terms; free CSVs for research | HTTP 200 | **High** (VIX volatility complement) |
| 22 | [FRED](#42-fred-federal-reserve-economic-data) | Other | Official central bank | Daily, weekly, monthly, quarterly | Macro series, yields, spreads, VIX, select indices (no stock OHLCV) | Multi-decade (varies by series) | Free (API key for API; direct CSV free) | Public domain mostly; third-party index limits | **Timed out** (needs browser check) | **High** (macro/rate & index complement) |
| 23 | [World Bank](#43-world-bank-open-data) | Other | Official institution | Mostly annual / quarterly | Macroeconomic & development indicators | Multi-decade | Free (no API key required) | CC-BY-4.0 (typical) | **HTTP 403** (needs browser check) | **Low** (frequency too low for daily VaR) |
| 24 | [Alpha Vantage](#44-alpha-vantage) | Other | Official API vendor | Daily, weekly, monthly, intraday (1m+) | OHLCV + Adjusted Close, FX, crypto, indicators | 20+ years (varies by ticker; exact span not verified) | Mixed (free key: 25 req/day; paid $49.99–$249.99/mo) | Restricted redistribution | HTTP 200 | **Low–Medium** (strict 25 req/day free limit) |
| 25 | [Stooq](#45-stooq) | Other | Official data portal | Daily (and select intraday) | OHLCV (global equities, indices, FX) | Long multi-decade history (series-dependent) | Free (no official API; CSV download) | Personal, non-commercial research only | **SSL cert expired error** (needs check) | **Medium** (subject to SSL/access check) |
| 26 | [Yahoo Finance](#46-yahoo-finance) | Other | Official portal / aggregator | Daily, weekly, monthly, limited intraday | Date, Open, High, Low, Close, Adj Close, Volume | Decades (e.g., `^GSPC` since 1927; ticker-dependent) | Mixed (web free; native CSV via Gold ~$479.40/yr; unofficial `yfinance`) | Personal/educational use; scraping violates ToS for commercial use | HTTP 200 (minimal static HTML) | **Medium–High** (research only, survivorship bias risk) |
| 27 | [Tiingo](#47-tiingo) | Other | Official API vendor | Daily (EOD) & intraday (IEX) | OHLCV, adjOpen/High/Low/Close/Volume, divCash, splitFactor | 30+ years EOD (reported) | Mixed (free API key: 500 req/hr, 1k/day; paid $30–$50/mo) | Personal vs internal commercial tiers; no redistribution | HTTP 200 (browser headers) | **High** (best clean API option) |
| 28 | [Polygon.io (Massive)](#48-polygonio-now-massive) | Other | Official API vendor | Tick, second, minute, daily | OHLCV, trades, quotes, options, futures | Free: 2 yrs EOD; Paid: 20+ yrs | Mixed (API key; free 5 calls/min; paid $29–$199+/mo) | Individual vs business redistribution tiers | HTTP 200 (redirects to `massive.com`) | **Low on free tier** (2 yrs too short for EVT); **High if paid** |

---

## Detailed Source Evaluation

### 1. Nasdaq

#### 1.1 Nasdaq Data Link
- **Direct URL**: https://data.nasdaq.com/
- **Platform / Provider**: Nasdaq (Official financial, economic, and alternative data platform; formerly Quandl).
- **Type of financial data**: Equities, indices, macroeconomic series, fundamentals, and alternative data feeds across multiple third-party publishers.
- **Daily or intraday**: Primarily daily (EOD) and lower-frequency macroeconomic series; select datasets offer higher frequencies (dataset-dependent).
- **Available variables**: Varies by underlying database (often OHLCV, corporate actions, or macro indicators).
- **Historical coverage & size**: Platform-wide coverage varies per database (`Not verified` globally).
- **Access & cost**: **Mixed** — hosts both free open datasets and paid commercial databases; an **API key** (free registration) is required for standard usage (anonymous calls are severely throttled).
- **License / restrictions**: Governed by Nasdaq Data Link terms and individual publisher licenses; free tier is limited to personal, non-commercial use without redistribution.
- **Relevance to LSTM + EVT**: **Medium–High** as a centralized gateway if free macro/index series are used, though core institutional US equity feeds on the platform are paid.

#### 1.2 Nasdaq Data Link API
- **Direct URL**: https://www.nasdaq.com/products/data/data-link/api
- **Platform / Provider**: Nasdaq (Official API documentation and integration portal).
- **Type of financial data**: Programmatic access (REST, Python `nasdaq-data-link`, R, Excel) to Time Series and Tables databases hosted on Nasdaq Data Link.
- **Daily or intraday**: Supports whatever frequency the subscribed dataset provides (mostly daily/periodic).
- **Available variables**: Defined per dataset endpoint.
- **Historical coverage & size**: Dependent on subscribed dataset (`Not verified` independently).
- **Access & cost**: **Mixed** — requires an **API key**; free accounts are subject to rate limits (reported via search: up to 300 calls/10s, 2,000 calls/10min, 50,000 calls/day for free datasets, concurrency capped at 1).
- **License / restrictions**: Same as Nasdaq Data Link; API redistribution and public display require specific commercial licensing.
- **Relevance to LSTM + EVT**: **Medium** — useful ingestion infrastructure if a Nasdaq Data Link feed is selected, not a standalone dataset.

#### 1.3 Sharadar Equity Prices
- **Direct URL**: https://data.nasdaq.com/databases/SEP
- **Platform / Provider**: Sharadar via Nasdaq Data Link (Official commercial third-party vendor).
- **Type of financial data**: End-of-Day (EOD) US equity prices, corporate actions (splits, dividends, spinoffs, delistings), and reference metadata (includes delisted equities, reducing survivorship bias).
- **Daily or intraday**: **Daily** (EOD).
- **Available variables**: Reported via product references: `Open`, `High`, `Low`, `Close`, `Volume`, unadjusted, split-adjusted, and split-and-dividend-adjusted prices. Exact full column list requires Nasdaq Data Link login (`Partially verified`).
- **Historical coverage & size**: Reported via search: >21,000 active and delisted US public companies starting from **1998** (`Exact current row count/file size not verified without login`).
- **Access & cost**: **Paid** subscription + **API key** required (personal tiers historically reported ~$19–$69/month depending on history/bundle; commercial quotes required; exact current fee schedule gated behind login).
- **License / restrictions**: Personal vs Commercial subscription license; no public redistribution.
- **Relevance to LSTM + EVT**: **High** — survivorship-bias-free daily adjusted equity data back to 1998 captures the 2000 dot-com bust, 2008 GFC, 2020 COVID crash, and 2022 drawdown, making it strong for multi-stock LSTM and EVT tail calibration if budget permits.

#### 1.4 S&P Index Prices
- **Direct URL**: https://data.nasdaq.com/databases/BCIP
- **Platform / Provider**: Barchart via Nasdaq Data Link (Official commercial third-party vendor, table `BC/IP`).
- **Type of financial data**: End-of-Day pricing and volume for >1,700 S&P-linked indices.
- **Daily or intraday**: **Daily** (EOD).
- **Available variables**: Reported via product references: `Ticker`, `Date`, `Open`, `High`, `Low`, `Close`, `Volume` (`Exact full schema not verified without login`).
- **Historical coverage & size**: Coverage span and byte size **not verified** (product pricing and metadata details gated behind Nasdaq Data Link login).
- **Access & cost**: **Paid** subscription + **API key** required (exact fee schedule gated behind login).
- **License / restrictions**: Commercial/Barchart data feed license; redistribution restricted.
- **Relevance to LSTM + EVT**: **Medium–High** (if funded) — clean multi-index EOD data is valuable for index-level EVT VaR/ES, though free alternatives exist for S&P 500 index data.

#### 1.5 Nasdaq Market Data
- **Direct URL**: https://www.nasdaq.com/products/data
- **Platform / Provider**: Nasdaq (Official exchange institutional data products portal).
- **Type of financial data**: Institutional real-time, historical, analytics, and reference market data feeds across equities, options, and global markets.
- **Daily or intraday**: Both real-time/intraday and historical (varies by enterprise product).
- **Available variables**: Product-dependent (`Not verified`).
- **Historical coverage & size**: Product-dependent (`Not verified`).
- **Access & cost**: **Paid / Enterprise** (requires institutional/commercial inquiry).
- **License / restrictions**: Strict exchange/vendor licensing and display/non-display agreements.
- **Relevance to LSTM + EVT**: **Low** for an academic project due to enterprise pricing and procurement overhead.

---

### 2. Kaggle

> **Note on verification**: Automated HTTP requests to Kaggle returned HTTP 200 with HTML `<title>` and `<meta>` descriptions, while full file lists, byte sizes, and column previews render dynamically via client-side JavaScript or require authenticated Kaggle API calls. Unconfirmed details below are marked accordingly.

#### 2.1 S&P 500 Stocks (`andrewmvd/sp-500-stocks`)
- **Direct URL**: https://www.kaggle.com/datasets/andrewmvd/sp-500-stocks
- **Platform / Provider**: Kaggle — **Community-uploaded dataset** by `andrewmvd` (Andrada Olteanu).
- **Type of financial data**: Historical prices for S&P 500 constituent stocks (`sp500_stocks.csv`), S&P 500 index benchmark (`sp500_index.csv`), and company metadata (`sp500_companies.csv`).
- **Daily or intraday**: **Daily** (confirmed via page title *"S&P 500 Stocks (daily updated)"*).
- **Available variables**: Reported via web search: `Date`, `Symbol`, `Open`, `High`, `Low`, `Close`, `Adj Close`, `Volume` (`sp500_stocks.csv`) and `Date`, `S&P500` (`sp500_index.csv`). *Exact schema needs direct verification upon download.*
- **Historical coverage & size**: Exact start/end dates and current CSV byte sizes **not directly verified** (reported ~30–60+ MB for stocks CSV, updated daily).
- **Access & cost**: **Free** (requires Kaggle account / Kaggle API credentials `kaggle.json` for CLI download).
- **License / restrictions**: Reported via web search as **CC0: Public Domain** (*verify license tab on Kaggle page before publication*). Note: constituent list reflects current index membership (potential survivorship bias).
- **Relevance to LSTM + EVT**: **High** — provides both benchmark index series and individual constituent OHLCV + `Adj Close`, enabling single-index and cross-sectional LSTM + POT/GPD risk modeling.

#### 2.2 S&P 500 Daily Data (`myungchankim/sp-500-daily-data-19281230-to-20210919`)
- **Direct URL**: https://www.kaggle.com/datasets/myungchankim/sp-500-daily-data-19281230-to-20210919
- **Platform / Provider**: Kaggle — **Community-uploaded dataset** by `myungchankim` (sourced from Yahoo Finance).
- **Type of financial data**: Macro-level S&P 500 index historical prices.
- **Daily or intraday**: **Daily** (confirmed via page title).
- **Available variables**: Reported via web search: `Date`, `Open`, `High`, `Low`, `Close`, `Volume` (*presence of `Adj Close` and exact column casing not verified*).
- **Historical coverage & size**: Page `<title>` confirms **1927-12-30 to 2021-09-19** (note discrepancy with URL slug `19281230`); exact row count and file size **not verified**.
- **Access & cost**: **Free** (requires Kaggle account / API key).
- **License / restrictions**: **Not verified** on page (needs Kaggle page check; underlying data derived from Yahoo Finance).
- **Relevance to LSTM + EVT**: **Medium–High** — long ~94-year history is attractive for EVT extreme tail estimation, but the dataset is static and stops in September 2021 (missing the 2022–2026 regime).

#### 2.3 Kaggle Search-Result Pages (NOT Confirmed Datasets)

> **Important**: Per project verification rules, the 6 URLs below are **search-result pages**, not verified datasets. Any candidate dataset discovered through these searches must be individually audited for provenance, missing data, historical span, adjustments, and license.

| Search Topic | Direct URL | Link Check | Status & Notes |
|---|---|---|---|
| US Stock Market Data | https://www.kaggle.com/datasets?search=US+stock+market | HTTP 200 | Discovery query only — no specific dataset verified |
| Historical Stock Prices | https://www.kaggle.com/datasets?search=historical+stock+prices | HTTP 200 | Discovery query only — no specific dataset verified |
| Financial Time Series | https://www.kaggle.com/datasets?search=financial+time+series | HTTP 200 | Discovery query only — no specific dataset verified |
| Nasdaq Stock Market | https://www.kaggle.com/datasets?search=nasdaq+stock+market | HTTP 200 | Discovery query only — no specific dataset verified |
| S&P 500 Historical | https://www.kaggle.com/datasets?search=sp500+historical | HTTP 200 | Discovery query only — no specific dataset verified |
| Stock Market OHLCV | https://www.kaggle.com/datasets?search=stock+market+ohlcv | HTTP 200 | Discovery query only — no specific dataset verified |

---

### 3. Hugging Face

> **Note on verification**: All 7 Hugging Face repositories were checked directly against the Hugging Face Datasets REST API (`/api/datasets/<repo>`) and repository `README.md` files.

#### 3.1 `NonCogito/S_and_P_500_dataset`
- **Direct URL**: https://huggingface.co/datasets/NonCogito/S_and_P_500_dataset
- **Platform / Provider**: Hugging Face — **Community-uploaded dataset** (`NonCogito`).
- **Type of financial data**: Historical S&P 500 index daily market data and pre-engineered volatility forecasting features (`SP500_original.csv`, `sp500_cleaned.csv`, `SP500_processed.csv`).
- **Daily or intraday**: **Daily** (verified in README).
- **Available variables**: Verified in README: `date`, `open`, `high`, `low`, `close`, `volume`, `change_percent`, `avg_vol_20d` (original/cleaned); processed file adds daily log returns, absolute log returns, 5/21/63-day rolling volatilities, and 5-day forward realized variance target. No `adj_close` (index series).
- **Historical coverage & size**: Verified in README: Original **1927-12-30 to 2024-04-15**; Cleaned **1962-01-02 to 2024-04-15**; Processed **1962-01-02 onward**. Exact row count and byte size **not listed** in Hugging Face `cardData` (`Not verified`).
- **Access & cost**: **Free** (direct download / `datasets` library, no API key required).
- **License / restrictions**: **Not specified (`None`)** in Hugging Face metadata — verify provenance and permissible redistribution before external publication.
- **Relevance to LSTM + EVT**: **Very High** — nearly a century of daily S&P 500 data (or 62+ years post-1962) capturing major historical crashes (1929, 1987, 2008, 2020, 2022), plus ready-made log returns and realized volatility features for LSTM and POT/GPD tail analysis.

#### 3.2 `helloadhavan/Stock-pile`
- **Direct URL**: https://huggingface.co/datasets/helloadhavan/Stock-pile
- **Platform / Provider**: Hugging Face — **Community-uploaded dataset** (`helloadhavan`).
- **Type of financial data**: Multi-company equity market data covering 750 major global companies by market cap/wealth.
- **Daily or intraday**: **Daily** and **weekly** (per README; note `dataset_info` Parquet schema omits `frequency` column — verify when loading).
- **Available variables**: Verified via HF `dataset_info`: `Date` (`timestamp[ms]`), `Open`, `High`, `Low`, `Close`, `Volume`, `Dividends`, `Stock Splits`, `Ticker` (`No Adj Close column` in schema; corporate actions must be adjusted using `Dividends` and `Stock Splits`).
- **Historical coverage & size**: Verified via HF API: **5,385,871 rows**, **101.26 MB** download (`405.40 MB` uncompressed Parquet). Time horizon described in README as *"from founding/IPO date to present"* (exact min/max dates per ticker **not verified**).
- **Access & cost**: **Free** (no subscription or API key required).
- **License / restrictions**: **Apache-2.0** (verified in HF metadata).
- **Relevance to LSTM + EVT**: **Very High** — clean Parquet format, clear Apache-2.0 license, and 5.39M rows across 750 equities allow large-scale multi-stock LSTM training and cross-asset EVT tail-risk comparisons once prices are adjusted for splits/dividends.

#### 3.3 `syncster-data/historical-market-data`
- **Direct URL**: https://huggingface.co/datasets/syncster-data/historical-market-data
- **Platform / Provider**: Hugging Face — **Community-uploaded dataset** (`@Syncster_APP`).
- **Type of financial data**: Multi-asset market data: stocks/ETFs (1m bars), options (1m), futures (1m + tick), indices (1m), VIX, Fed funds rate, Treasury yields, and daily macro series.
- **Daily or intraday**: **Both** — predominantly **1-minute intraday** and tick data, plus **daily** macro, VIX, and rate series (`fed_rate`, `vix`, `macro`).
- **Available variables**: Varies across `37,586` Parquet files; stock/ETF 1m bars and daily macro/VIX series (`Exact column schema per config not fully verified`).
- **Historical coverage & size**: Verified in README: **6,083,105,065 rows**, **66.90 GB** (zstd Parquet, built `2026-10-30`). Subset examples: `sp500` 1m (`502` symbols, `2003-09-10 to 2026-10-23`, `6.63 GB`), `indices` 1m (`2016-01-04 to 2026-10-23`, `0.28 GB`), `fed_rate` daily.
- **Access & cost**: **Free** (public Hugging Face repo).
- **License / restrictions**: **`other`** — README explicitly states: *"For research and education only. Provided as-is, with no guarantee of accuracy or completeness."*
- **Relevance to LSTM + EVT**: **Medium** — the full **66.90 GB** intraday archive is far too large and unnecessary for daily POT/GPD modeling, **but** targeted daily subsets (VIX, Treasury yields, Fed funds rate) are useful as exogenous macro/volatility covariates for LSTM.

#### 3.4 `paperswithbacktest/Stocks-Daily-Price`
- **Direct URL**: https://huggingface.co/datasets/paperswithbacktest/Stocks-Daily-Price
- **Platform / Provider**: Hugging Face — **Commercial/research provider** (*Papers With Backtest*).
- **Type of financial data**: US equities historical daily pricing across thousands of stocks (monthly Parquet shards).
- **Daily or intraday**: **Daily** (verified in API schema and filenames `train-YYYY-MM.parquet`).
- **Available variables**: Verified via HF `dataset_info`: `symbol`, `date`, `open`, `high`, `low`, `close`, `volume`, `adj_close`, `type`.
- **Historical coverage & size**: HF API confirms **41,555,822 rows** across `781` files starting `1962-01`; web search reports **1962-01-02 to 2026-11-04** (`Exact byte size not in API cardData`).
- **Access & cost**: **Gated / Paid** — raw `README.md` returned **HTTP 401 Unauthorized**; previewable online, but full download requires a paid *Papers With Backtest* subscription and authenticated HF token.
- **License / restrictions**: **`other`** — commercial subscription license for personal backtesting/research; no redistribution.
- **Relevance to LSTM + EVT**: **High** technically (64+ years of split-adjusted daily US equities), **Low** practically unless the team holds a paid subscription.

#### 3.5 `mospira/sp500-daily-candles-2025`
- **Direct URL**: https://huggingface.co/datasets/mospira/sp500-daily-candles-2025
- **Platform / Provider**: Hugging Face — **Community-uploaded dataset** (`mospira`).
- **Type of financial data**: Daily candlestick OHLCV data for S&P 500 tickers (`sp500-daily-tickers-2025.csv`).
- **Daily or intraday**: **Daily** (verified in README).
- **Available variables**: Verified in README: `ticker`, `date`, `open`, `high`, `low`, `close`, `volume` (no `adj_close`).
- **Historical coverage & size**: Verified in README: **2025-01-01 to 2025-10-04** (~9 months). Size tag shows `10K<n<100K` / `100K<n<1M` (`Exact row count and byte size not in cardData`).
- **Access & cost**: **Free**.
- **License / restrictions**: **MIT** (verified in HF metadata).
- **Relevance to LSTM + EVT**: **Low** — a 9-month window has far too few daily observations per asset (~190 trading days) and misses historical crisis regimes required for reliable POT/GPD tail parameter estimation.

#### 3.6 `jwigginton/timeseries-daily-sp500`
- **Direct URL**: https://huggingface.co/datasets/jwigginton/timeseries-daily-sp500
- **Platform / Provider**: Hugging Face — **Community-uploaded dataset** (`jwigginton`).
- **Type of financial data**: Historical S&P 500 daily stock time series (Parquet).
- **Daily or intraday**: **Daily** (indicated by repository name and `date` field).
- **Available variables**: Verified via HF `dataset_info`: `symbol`, `date`, `open`, `high`, `low`, `close`, `adj_close`, `volume`.
- **Historical coverage & size**: Verified via HF API: **4,026,556 rows**, **152.99 MB** download (`278.23 MB` uncompressed). **Date range and provenance are not verified** because `README.md` is completely empty.
- **Access & cost**: **Free**.
- **License / restrictions**: **Not specified (`None`)** — requires manual inspection of date span, data quality, and provenance.
- **Relevance to LSTM + EVT**: **Medium** (contingent on auditing its undocumented date coverage and ticker list).

#### 3.7 `sogosonnet/SP500-Chart-Dataset`
- **Direct URL**: https://huggingface.co/datasets/sogosonnet/SP500-Chart-Dataset
- **Platform / Provider**: Hugging Face — **Community-uploaded dataset** (`sogosonnet`).
- **Type of financial data**: Financial candlestick **chart images** (480×480 px PNGs with MA5, MA60, MA120, and Bollinger Bands) for 501 S&P 500 stocks, labeled with 6-class 5-day forward returns.
- **Daily or intraday**: Derived from 20-trading-day daily OHLCV windows (image classification modality, not raw daily series).
- **Available variables**: Verified via HF `dataset_info`: `image`, `label` (`down_3plus` to `up_3plus`), `ticker`, `end_date`, `pct_return`.
- **Historical coverage & size**: Period **2010-01 to 2025-03** (README); **1,070,721 train + 301,890 test = 1,372,611 rows** in Parquet (`27.13 GB` download / `27.41 GB` dataset size).
- **Access & cost**: **Free**.
- **License / restrictions**: **CC-BY-4.0** (verified in HF metadata).
- **Relevance to LSTM + EVT**: **Low** — designed for CNN/vision classification rather than numerical LSTM return sequences or EVT POT/GPD tail estimation, and weighs >27 GB.

---

### 4. Other Financial Data Providers

#### 4.1 CBOE (Cboe Global Markets)
- **Direct URL**: https://www.cboe.com/
- **Platform / Provider**: Cboe Global Markets — **Official exchange / institutional provider**.
- **Type of financial data**: Volatility indices (notably **VIX**), US/global options, equities, and market statistics (put/call ratios, volume).
- **Daily or intraday**: **Both** — free website CSV downloads are mostly **daily/monthly** (e.g., VIX historical daily OHLC); intraday/options tick feeds are commercial.
- **Available variables**: Product-dependent (VIX historical CSVs typically include `DATE`, `OPEN`, `HIGH`, `LOW`, `CLOSE`; exact schemas depend on chosen Cboe file).
- **Historical coverage & size**: Multi-decade VIX history available via Cboe DataShop / historical pages (`Exact start date & file size depend on selected product — not verified for specific CSV`).
- **Access & cost**: **Mixed** — basic historical index/volume CSVs are **free** without API key; **Cboe DataShop / All Access API / LiveVol** historical options and tick feeds are **paid/commercial** with API keys.
- **License / restrictions**: Commercial/exchange data agreements; free historical CSVs intended for research/informational reference.
- **Relevance to LSTM + EVT**: **High** (as a complementary exogenous feature) — official VIX daily series is widely used to condition LSTM volatility/regime models and compare EVT tail-risk spikes during market stress.

#### 4.2 FRED (Federal Reserve Economic Data)
- **Direct URL**: https://fred.stlouisfed.org/
- **Platform / Provider**: Federal Reserve Bank of St. Louis — **Official central bank / institutional provider**.
- **Type of financial data**: Macroeconomic and financial time series (interest rates, Treasury yields, credit spreads, inflation, VIXCLS, and select market indices). Does **not** provide individual stock OHLCV panels.
- **Daily or intraday**: **Daily**, weekly, monthly, and quarterly depending on series.
- **Available variables**: Single value series (`DATE`, `VALUE`) per FRED series ID (no stock-level `Open`/`High`/`Low`/`Volume` OHLCV).
- **Historical coverage & size**: Multi-decade coverage depending on series (`Specific series span not verified; automated HTTP request timed out`).
- **Access & cost**: **Free** — direct CSV downloads require no key; programmatic **FRED API** requires a **free API key**.
- **License / restrictions**: Most U.S. government/Fed series are public domain; **important caveat**: third-party copyrighted series hosted on FRED (such as S&P/Dow Jones indices) carry external copyright/redistribution restrictions.
- **Verification note**: Automated check **timed out** (`TimeoutError`) — verify direct browser/API connectivity from your local network.
- **Relevance to LSTM + EVT**: **High** (as macro/volatility/index complement) — authoritative source for risk-free rates, yield spreads, and macro stress indicators feeding LSTM inputs and dashboard risk panels.

#### 4.3 World Bank Open Data
- **Direct URL**: https://data.worldbank.org/
- **Platform / Provider**: World Bank — **Official international institution**.
- **Type of financial data**: Global macroeconomic, sovereign, development, and financial inclusion indicators (World Development Indicators).
- **Daily or intraday**: **Neither** — predominantly **annual** (with some quarterly/monthly series), not daily market prices.
- **Available variables**: Country-year indicator values (`Not equity OHLCV`).
- **Historical coverage & size**: Multi-decade global country indicators (`Exact indicator span not verified`).
- **Access & cost**: **Free** — open Indicators API requires **no API key**.
- **License / restrictions**: Open terms (typically **CC-BY-4.0**).
- **Verification note**: Automated Python request returned **HTTP 403 Forbidden** (anti-bot/WAF filtering) — verify via browser or official `wbgapi`/API endpoint.
- **Relevance to LSTM + EVT**: **Low** — annual/quarterly macro indicators lack the daily resolution needed for market return LSTM or POT/GPD VaR/ES estimation.

#### 4.4 Alpha Vantage
- **Direct URL**: https://www.alphavantage.co/
- **Platform / Provider**: Alpha Vantage — **Official market-data API provider**.
- **Type of financial data**: Global equities, ETFs, FX, cryptocurrencies, commodities, fundamentals, and technical indicators.
- **Daily or intraday**: **Both** — daily, weekly, monthly, and intraday (1m, 5m, 15m, 30m, 60m).
- **Available variables**: OHLCV (`open`, `high`, `low`, `close`, `volume`) and `adjusted close` / dividend / split fields on adjusted endpoints (`Verify current free vs premium endpoint availability`).
- **Historical coverage & size**: Reported 20+ years for major equities (`Exact span per ticker not verified`).
- **Access & cost**: **Mixed (Freemium)** — **API key required**; free tier is strictly capped at **25 requests/day** (per web search); paid tiers start around **$49.99–$249.99/month**. Note: adjusted daily endpoints (`TIME_SERIES_DAILY_ADJUSTED`) have historically been restricted to premium plans — verify before relying on free tier.
- **License / restrictions**: Developer/internal use terms; public redistribution restricted.
- **Relevance to LSTM + EVT**: **Low–Medium** — useful for fetching small targeted tickers via API, but the 25 requests/day free cap makes multi-stock historical collection slow.

#### 4.5 Stooq
- **Direct URL**: https://stooq.com/
- **Platform / Provider**: Stooq — **Official financial data portal** (Polish/global market quotes & historical archives).
- **Type of financial data**: Global stocks, market indices (e.g., S&P 500, WIG, DAX), forex, bonds, and commodities.
- **Daily or intraday**: Primarily **daily** historical CSVs (plus select 5m/hourly archives).
- **Available variables**: Standard OHLCV (`Date`, `Open`, `High`, `Low`, `Close`, `Volume`; `No Adj Close` on standard index CSVs — verify per ticker).
- **Historical coverage & size**: Long multi-decade history on major global indices (`Exact start dates not verified due to SSL failure`).
- **Access & cost**: **Free** via direct CSV download URLs (**no official supported API**; automated bulk scraping is blocked/discouraged).
- **License / restrictions**: Strictly **personal, non-commercial research use**.
- **Verification note**: Automated HTTPS check failed with **`SSL: CERTIFICATE_VERIFY_FAILED` (expired certificate)** — verify site SSL status in a browser before depending on it in data pipelines.
- **Relevance to LSTM + EVT**: **Medium** — potentially valuable free daily historical index source if SSL/access is confirmed working, but unsuitable for automated commercial redistribution.

#### 4.6 Yahoo Finance
- **Direct URL**: https://finance.yahoo.com/
- **Platform / Provider**: Yahoo Finance — **Official financial portal / aggregator** (not a primary exchange).
- **Type of financial data**: Global stocks, indices (`^GSPC`, `^VIX`), ETFs, currencies, crypto, and mutual funds.
- **Daily or intraday**: **Daily**, weekly, monthly, and limited intraday (e.g., 1m/5m/1h restricted to recent days/months).
- **Available variables**: `Date`, `Open`, `High`, `Low`, `Close`, `Adj Close`, `Volume` (well-established via `yfinance`/Yahoo historical pages).
- **Historical coverage & size**: Decades of daily history (e.g., S&P 500 `^GSPC` spans back to 1927, individual stocks from IPO/listing dates; exact ticker span varies).
- **Access & cost**: **Mixed / Unofficial API** — web viewing is free, **no official public market-data API** exists; native historical CSV downloads on the website were moved behind **Yahoo Finance Gold** (~$479.40/year per search), while Python wrapper `yfinance` relies on undocumented internal endpoints that can break or rate-limit.
- **License / restrictions**: Strictly **personal, non-commercial education and research**; automated scraping or redistribution in public/commercial dashboards violates Yahoo Terms of Service. Also lacks delisted stocks (survivorship bias).
- **Relevance to LSTM + EVT**: **Medium–High** for academic prototyping (`^GSPC` + major stocks with `Adj Close`), provided limitations (unofficial endpoint fragility, ToS restrictions for public dashboards, survivorship bias) are documented.

#### 4.7 Tiingo
- **Direct URL**: https://www.tiingo.com/
- **Platform / Provider**: Tiingo — **Official commercial financial data API provider**.
- **Type of financial data**: Clean, corporate-action-adjusted End-of-Day global equities, ETFs, mutual funds, crypto, FX, and IEX intraday feeds.
- **Daily or intraday**: **Both** — EOD daily bars and intraday IEX/consolidated feeds.
- **Available variables**: Standard EOD schema includes `date`, `open`, `high`, `low`, `close`, `volume`, `adjOpen`, `adjHigh`, `adjLow`, `adjClose`, `adjVolume`, `divCash`, `splitFactor`.
- **Historical coverage & size**: Reported **30+ years** of EOD equity history (`Exact ticker-level start dates require API query`).
- **Access & cost**: **Mixed (Freemium)** — **API key required**; generous free tier (reported: 500 requests/hour, 1,000 requests/day, 500 unique symbols/month); Power (~$30/mo) and Commercial (~$50/mo) tiers available.
- **License / restrictions**: Clear separation between personal/academic use and internal commercial use; external redistribution requires separate licensing.
- **Verification note**: Initial bare HTTP request timed out, but request with standard browser headers returned **HTTP 200**.
- **Relevance to LSTM + EVT**: **High** — one of the cleanest official APIs for corporate-action-adjusted daily returns across 30+ years with a usable free tier.

#### 4.8 Polygon.io (now Massive)
- **Direct URL**: https://polygon.io/ (redirects to **https://massive.com/**)
- **Platform / Provider**: Massive (formerly Polygon.io) — **Official commercial market-data API provider**.
- **Type of financial data**: US equities, options, futures, forex, and crypto (REST APIs, WebSockets, S3 flat files).
- **Daily or intraday**: **Both** — tick-level, second, minute, and daily OHLCV aggregates.
- **Available variables**: Standard OHLCV (`o`, `h`, `l`, `c`, `v`), VWAP (`vw`), transaction count (`n`), and split-adjusted options.
- **Historical coverage & size**: **Free basic tier limited to 2 years of EOD history** (5 API calls/min); paid plans ($29–$199+/month) unlock **20+ years** of history and unlimited calls.
- **Access & cost**: **Mixed (Freemium)** — **API key required**; free tier is heavily constrained in historical depth.
- **License / restrictions**: Individual tiers prohibit external redistribution/display; business tiers required for public/commercial dashboards.
- **Verification note**: Confirmed redirect `https://polygon.io/` -> `https://massive.com/` (HTTP 200).
- **Relevance to LSTM + EVT**: **Low on the free tier** (2 years of EOD history is far too short for EVT extreme-loss modeling), **High if a paid tier** (20+ years) is acquired.

---

## Recommended Datasets for `DLprojet` (LSTM + EVT POT/GPD)

To calibrate **Extreme Value Theory (POT/GPD)** reliably and train **LSTM** sequence models for **VaR and Expected Shortfall**, a dataset must offer **multi-decade daily observations** spanning multiple market crashes (1987, 2000–2002, 2008–2009, 2020, 2022) so that enough extreme negative returns exceed the POT threshold $u$.

### Top 3 Most Promising Datasets

#### 1. `NonCogito/S_and_P_500_dataset` (Hugging Face) — *Best Primary Index Benchmark*
- **URL**: https://huggingface.co/datasets/NonCogito/S_and_P_500_dataset
- **Why it stands out**:
  - **Long historical coverage**: Original S&P 500 daily series spans **1927-12-30 to 2024-04-15** (~96 years), and the cleaned series spans **1962-01-02 to 2024-04-15** (~62 years).
  - **LSTM modeling**: Provides long, continuous daily sequences plus a pre-processed file with daily log returns, rolling volatility (5/21/63 days), and forward realized variance targets for baseline comparison.
  - **EVT (POT/GPD)**: Captures virtually every major modern equity crash (Black Monday 1987, 2008 Global Financial Crisis, 2020 COVID shock, plus Great Depression in the 1927+ split), yielding a statistically rich left tail for threshold selection and GPD shape ($\xi$) / scale ($\sigma$) estimation.
  - **VaR & Expected Shortfall**: Ideal univariate market benchmark to backtest LSTM-based dynamic volatility/quantile forecasts combined with EVT tail modeling (e.g., McNeil-Frey style conditional EVT VaR/ES).
- **Caveats to manage**: License is unspecified (`None`) in Hugging Face metadata, and coverage ends `2024-04-15` (cross-check values against an official source before final reporting).

#### 2. `helloadhavan/Stock-pile` (Hugging Face) — *Best Open-Licensed Multi-Asset Equities Dataset*
- **URL**: https://huggingface.co/datasets/helloadhavan/Stock-pile
- **Why it stands out**:
  - **Clear open license & clean format**: Verified **Apache-2.0** license, **5,385,871 rows** across 750 major global companies in a compact **101.26 MB** Parquet file.
  - **LSTM modeling**: Large cross-sectional panel enables training pooled or sector-aware LSTM models on daily returns across hundreds of tickers.
  - **EVT (POT/GPD)**: Enables cross-stock comparison of tail heaviness ($\xi$) across sectors and market regimes over multi-decade company histories.
  - **VaR & Expected Shortfall**: Supports multi-asset portfolio risk aggregation, stress testing, and interactive asset selection in the planned dashboard.
- **Caveats to manage**: The Parquet schema contains `Close`, `Dividends`, and `Stock Splits` but **no `Adj Close` column** — total/split-adjusted returns must be computed carefully during preprocessing, and individual ticker date spans should be audited for survivorship bias.

#### 3. `andrewmvd/sp-500-stocks` (Kaggle) — *Best Daily-Updated Index + Constituent Companion*
- **URL**: https://www.kaggle.com/datasets/andrewmvd/sp-500-stocks
- **Why it stands out**:
  - **Current coverage & `Adj Close`**: Daily-updated files pairing `sp500_index.csv` with constituent `sp500_stocks.csv` including `Adj Close`, and reported **CC0 Public Domain** license.
  - **LSTM modeling**: Bridges historical training windows up to current market conditions for rolling out-of-sample evaluation.
  - **EVT (POT/GPD) & VaR/ES**: Supports both S&P 500 index tail risk and individual constituent VaR/ES rankings (useful for portfolio risk views in the final dashboard).
- **Caveats to manage**: Requires Kaggle credentials (`kaggle.json`, never committed), current S&P 500 constituents introduce survivorship bias for long multi-stock backtests, and exact row counts/start dates must be verified upon download.

---

### Recommended Official Complements (API & Macro/Volatility Context)

1. **Tiingo EOD API** (`https://www.tiingo.com/`): Best **official API** option if the team wants verified, corporate-action-adjusted daily prices (`adjClose`, `divCash`, `splitFactor`) across 30+ years on a free personal/academic API key.
2. **FRED** (`https://fred.stlouisfed.org/`) & **CBOE** (`https://www.cboe.com/`): Recommended **official institutional sources** for **VIX**, Treasury yields, and credit spreads as exogenous macro-volatility features for the LSTM and regime visualizations in the risk dashboard (verify FRED browser/API connectivity locally since automated read timed out).

---

## Summary of Next Verification Actions (Before Modeling)

1. Manually check **FRED** (`https://fred.stlouisfed.org/`), **World Bank** (`https://data.worldbank.org/`), and **Stooq** (`https://stooq.com/` — expired SSL certificate observed) from a browser before writing automated downloaders.
2. Inspect exact date ranges, missing values, and license metadata inside **`NonCogito/S_and_P_500_dataset`**, **`helloadhavan/Stock-pile`**, and **`andrewmvd/sp-500-stocks`** via a local exploratory notebook in `notebooks/`.
3. Record selected datasets in [resources/data_sources/sources_de_donnees.md](../resources/data_sources/sources_de_donnees.md) with status `Validée` once audited.
