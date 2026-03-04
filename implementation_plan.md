# Value Stock Filter — US / HK / SG Markets

Build a Python CLI tool that screens **all listed stocks** across three markets using fundamental value-investing criteria, powered by `yfinance`.

## Filtering Criteria

| # | Criterion | Logic |
|---|-----------|-------|
| 1 | **P/E < 20** | Trailing P/E ratio from `info['trailingPE']` must be > 0 and < 20 |
| 2 | **Positive cash flow for last 2 years** | Annual operating cash flow (`cashflow` sheet, row `Operating Cash Flow`) must be > 0 for each of the two most recent fiscal years |
| 3 | **Positive YoY revenue growth for last 3 years** | Annual revenue (`income_stmt`, row `Total Revenue`) must show positive YoY growth for each of the 3 most recent consecutive year pairs (4 years of revenue data needed) |

## Proposed Changes

### Ticker Lists Module (fetch once, cache locally)

#### [NEW] [tickers.py](file:///f:/code/value_filter/tickers.py)

Ticker lists are fetched from free public sources and saved to a local `data/` directory as JSON. On subsequent runs, the cached files are used unless the user passes `--refresh-tickers`.

| Market | Source | Method |
|--------|--------|--------|
| **US** | NASDAQ Trader FTP (`ftp.nasdaqtrader.com`) | Download `nasdaqlisted.txt` + `otherlisted.txt` (pipe-delimited). Parse to get all NYSE/NASDAQ/AMEX common stock tickers. Filter out test tickers and non-common-stock entries. |
| **HK** | HKEX website JSON endpoint | Fetch the securities list from HKEX's publicly available JSON API (`www.hkex.com.hk/eng/services/trading/securities/securitieslists/ListOfSecurities.xlsx` or the JSON equivalent). Parse to extract equity ticker codes and format as `XXXX.HK`. |
| **SG** | SGX Stock Screener API | Hit the underlying JSON API at `https://api.sgx.com/securities/v1.1` (used by the screener page). Paginate through results and extract all equity tickers, formatted as `XXX.SI`. |

- Function `fetch_us_tickers() -> list[str]`: FTP download + parse.
- Function `fetch_hk_tickers() -> list[str]`: HKEX HTTP request + parse.
- Function `fetch_sg_tickers() -> list[str]`: SGX API paginated fetch + parse.
- Function `get_tickers(markets, refresh=False) -> list[str]`: Load from `data/{market}_tickers.json` cache if present, else fetch and save. If `refresh=True`, re-fetch regardless.

> [!NOTE]
> The full US market is ~5,000+ tickers, HK ~2,500, SG ~600. Total universe: **~8,000** stocks. Screening all of them will take significant time (potentially hours). The tool will display a live progress count and allow filtering by a single market at a time.

---

### Filter Engine Module

#### [NEW] [filters.py](file:///f:/code/value_filter/filters.py)
- Function `check_pe(info: dict) -> bool`: Check trailing P/E > 0 and < 20.
- Function `check_cashflow(stock) -> bool`: Fetch `stock.cashflow`, verify `Operating Cash Flow` > 0 for 2 most recent annual columns.
- Function `check_revenue_growth(stock) -> bool`: Fetch `stock.income_stmt`, pull `Total Revenue` for 4 most recent years, verify YoY growth is positive for 3 consecutive pairs.
- Function `screen_stock(ticker: str) -> dict | None`: Create `yfinance.Ticker`, run P/E check first (fast, uses cached `info`), then cash flow and revenue checks only if P/E passes. Return a result dict or `None`. Gracefully handles missing data / API errors.

---

### Main Entry Point

#### [NEW] [main.py](file:///f:/code/value_filter/main.py)
- CLI arguments via `argparse`:
  - `--markets`: Comma-separated (default: `us,hk,sg`)
  - `--output`: Optional CSV path
  - `--workers`: Thread pool size (default: `4`)
  - `--refresh-tickers`: Force re-fetch of ticker lists
- Fetch ticker lists → run `screen_stock` in parallel via `ThreadPoolExecutor` → sort results by P/E → print table → optionally write CSV.
- Live progress shown as `[123/5000] Processing AAPL...`

---

### Dependencies

#### [MODIFY] [requirements.txt](file:///f:/code/value_filter/requirements.txt)
- Add `lxml` (for parsing), `openpyxl` (for HKEX xlsx if needed), `requests` (for HTTP).

## Verification Plan

### Automated Test
Run a small-scope filter on SG market only (~600 tickers, fastest):

```bash
cd f:\code\value_filter
python main.py --markets sg --workers 4
```

### Spot-Check
Pick 2 passing stocks from output and verify P/E, cash flow, and revenue growth against Yahoo Finance website data.
