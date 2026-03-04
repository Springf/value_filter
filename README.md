# Value Stock Filter

A high-performance Python CLI tool designed to screen stocks across the **US**, **Hong Kong (HK)**, and **Singapore (SG)** markets using strict value-investing fundamental criteria.

## 🎯 Filtering Criteria

A stock is included in the final results only if it meets **all** of the following:
1.  **P/E Ratio**: Trailing P/E must be between 0 and 20.
2.  **Cash Flow**: Positive Operating Cash Flow for the two most recent annual fiscal years.
3.  **Revenue Growth**: Positive Year-over-Year (YoY) revenue growth for the three most recent consecutive years (requires 4 years of data).
    *   *Note*: Growth check includes bank-specific labels like "Total Interest Income" to better support financial institutions.

## 🛠️ Technical Architecture

*   **Data Source**: Powered by `yfinance` with `curl_cffi` for robust session handling.
*   **Concurrency**: Uses `ThreadPoolExecutor` for parallel screening (default: 4 workers).
*   **Ticker Sourcing**:
    *   **US**: Scraped from NASDAQ Trader FTP (6,000+ tickers).
    *   **HK**: Generated range-based (0001-3999, 8000-8999) to bypass brittle web scraping.
    *   **SG**: Fetched via SGX Stock Screener JSON API (~1,200 tickers).
*   **Caching**: Ticker lists are cached locally in `data/*.json` to minimize network overhead.
*   **Rate Limiting Mitigation**: Includes a mandatory 100ms pause per ticker and support for adjustable worker counts.

## 📂 Project Structure

*   [`main.py`](main.py): CLI entry point. Handles arguments, progress display, and CSV/stdout output.
*   [`tickers.py`](tickers.py): Logic for fetching and caching comprehensive ticker lists for different exchanges.
*   [`filters.py`](filters.py): Fundamental analysis engine. Performs P/E, Cash Flow, and Revenue checks.
*   [`requirements.txt`](requirements.txt): Project dependencies.

## 🚀 Usage

### Installation
```bash
pip install -r requirements.txt
```

### Basic Run (All Markets)
```bash
python main.py
```

### Targeted Market Screen
```bash
# Screen only Singapore and Hong Kong with 2 threads (safety against rate limits)
python main.py --markets sg,hk --workers 2
```

### Refresh Ticker Lists
```bash
python main.py --refresh-tickers
```

### Full US Screen
```bash
python main.py --markets us --workers 8 --output us_value_stocks.csv
```

## ⚠️ Important Notes

*   **Rate Limiting**: Large-scale screens (especially HK/SG) can trigger `YFRateLimitError` from Yahoo Finance. If this happens, wait a few minutes and try running with fewer `--workers`.
*   **Financials**: The tool attempts to handle "Financial" sector stocks by looking for interest-based income labels if standard revenue labels are missing.
*   **Results**: Pass results are saved by default to a timestamped CSV file (e.g., `results_20260304_201330.csv`).
