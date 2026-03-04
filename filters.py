"""
Filter engine for value stock screening.

Applies three fundamental criteria:
1. P/E < 20 (and > 0)
2. Positive operating cash flow for the last 2 fiscal years
3. Positive YoY revenue growth for the last 3 consecutive years
"""

import traceback
import time
import requests
import yfinance as yf

# We let yfinance handle its own session for better reliability with curl_cffi


def check_pe(info: dict) -> bool:
    """Return True if trailing P/E is between 0 (exclusive) and 20."""
    pe = info.get("trailingPE")
    if pe is None:
        return False
    try:
        pe = float(pe)
    except (ValueError, TypeError):
        return False
    return 0 < pe < 20


def check_cashflow(stock: yf.Ticker) -> bool:
    """Return True if operating cash flow was positive for the last 2 fiscal years."""
    try:
        cf = stock.cashflow  # annual cash flow statement
        if cf is None or cf.empty:
            return False

        # Try common row labels for operating cash flow
        row_labels = ["Operating Cash Flow", "Total Cash From Operating Activities",
                       "Cash Flow From Continuing Operating Activities"]

        ocf_row = None
        for label in row_labels:
            if label in cf.index:
                ocf_row = cf.loc[label]
                break

        if ocf_row is None:
            return False

        # Need at least 2 years of data
        values = ocf_row.dropna()
        if len(values) < 2:
            return False

        # Check the 2 most recent years (columns are in reverse chronological order)
        for val in values.iloc[:2]:
            try:
                if float(val) <= 0:
                    return False
            except (ValueError, TypeError):
                return False

        return True

    except Exception:
        return False


def check_revenue_growth(stock: yf.Ticker) -> bool:
    """Return True if YoY revenue growth was positive for the last 3 consecutive years.

    Requires 4 years of revenue data to compute 3 YoY growth rates.
    """
    try:
        inc = stock.income_stmt  # annual income statement
        if inc is None or inc.empty:
            return False

        # Try common row labels
        row_labels = [
            "Total Revenue", "Revenue", "Total Revenue And Other Income",
            "Total Interest Income", "Net Interest Income", "Total Expenses"
        ]
        rev_row = None
        for label in row_labels:
            if label in inc.index:
                rev_row = inc.loc[label]
                break

        if rev_row is None:
            return False

        values = rev_row.dropna()
        if len(values) < 4:
            return False

        # Columns are in reverse chronological order (newest first)
        # So values.iloc[0] is the most recent year
        for i in range(3):
            try:
                newer = float(values.iloc[i])
                older = float(values.iloc[i + 1])
                if older <= 0:
                    return False
                if newer <= older:
                    return False
            except (ValueError, TypeError):
                return False

        return True

    except Exception:
        return False


def screen_stock(ticker: str) -> dict | None:
    """Screen a single stock against all value criteria.

    Returns a result dict if the stock passes all filters, or None otherwise.
    Errors are caught and logged silently (stock is skipped).
    """
    # Pause to avoid rate limiting
    time.sleep(0.1)
    try:
        stock = yf.Ticker(ticker)
        info = {}
        # Try fetching info, with a small retry logic if it fails
        for _ in range(2):
            info = stock.info or {}
            if info:
                break
            time.sleep(1)

        # Fast check first – P/E uses cached info dict
        if not check_pe(info):
            return None

        # Slower checks – require fetching financial statements
        if not check_cashflow(stock):
            return None

        if not check_revenue_growth(stock):
            return None

        # All filters passed – collect result data
        pe = info.get("trailingPE")
        name = info.get("shortName") or info.get("longName") or ""
        market_cap = info.get("marketCap")
        current_price = info.get("currentPrice") or info.get("regularMarketPrice")
        currency = info.get("currency", "")

        # Compute recent revenue growth % for display
        rev_growths = []
        try:
            inc = stock.income_stmt
            for label in ["Total Revenue", "Revenue"]:
                if label in inc.index:
                    rev = inc.loc[label].dropna()
                    for i in range(min(3, len(rev) - 1)):
                        newer = float(rev.iloc[i])
                        older = float(rev.iloc[i + 1])
                        if older > 0:
                            rev_growths.append(round((newer - older) / older * 100, 1))
                    break
        except Exception:
            pass

        return {
            "ticker": ticker,
            "name": name[:40],  # truncate for display
            "pe": round(float(pe), 2) if pe else None,
            "market_cap": market_cap,
            "price": current_price,
            "currency": currency,
            "rev_growth_pct": rev_growths,  # list of 3 YoY growth rates, newest first
        }

    except Exception as e:
        # Silently skip – network errors, delisted stocks, etc.
        return None
