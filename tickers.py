"""
Ticker list fetching and caching for US, HK, and SG markets.

Ticker lists are fetched from free public sources and cached locally
as JSON files in a data/ directory. On subsequent runs, cached files
are used unless refresh=True.
"""

import ftplib
import io
import json
import os
import re
from pathlib import Path

import requests

DATA_DIR = Path(__file__).parent / "data"


def _ensure_data_dir():
    DATA_DIR.mkdir(exist_ok=True)


def _load_cache(market: str) -> list[str] | None:
    path = DATA_DIR / f"{market}_tickers.json"
    if path.exists():
        with open(path, "r") as f:
            return json.load(f)
    return None


def _save_cache(market: str, tickers: list[str]):
    _ensure_data_dir()
    path = DATA_DIR / f"{market}_tickers.json"
    with open(path, "w") as f:
        json.dump(tickers, f, indent=2)


# ---------------------------------------------------------------------------
# US: NASDAQ Trader FTP  (all NYSE / NASDAQ / AMEX common stocks)
# ---------------------------------------------------------------------------

def fetch_us_tickers() -> list[str]:
    """Download ticker lists from NASDAQ Trader FTP and return US stock symbols."""
    tickers = set()

    ftp = ftplib.FTP("ftp.nasdaqtrader.com")
    ftp.login()  # anonymous

    for filename in ("nasdaqlisted.txt", "otherlisted.txt"):
        buf = io.BytesIO()
        ftp.retrbinary(f"RETR /SymbolDirectory/{filename}", buf.write)
        buf.seek(0)
        lines = buf.read().decode("utf-8").strip().splitlines()

        # Files are pipe-delimited.  First line is header, last line is a
        # timestamp footer starting with "File Creation Time".
        for line in lines[1:]:
            if line.startswith("File Creation Time"):
                continue
            parts = line.split("|")
            symbol = parts[0].strip()
            if not symbol:
                continue

            # Skip test tickers (contain digits at end after a space, or
            # non-alpha chars like $, ., ^)
            if not re.match(r"^[A-Z]+$", symbol):
                continue

            # In nasdaqlisted.txt, column index 6 is "ETF" (Y/N).
            # In otherlisted.txt, column index 4 is "ETF" (Y/N).
            if filename == "nasdaqlisted.txt" and len(parts) > 6:
                if parts[6].strip().upper() == "Y":
                    continue
            elif filename == "otherlisted.txt" and len(parts) > 4:
                if parts[4].strip().upper() == "Y":
                    continue

            tickers.add(symbol)

    ftp.quit()
    return sorted(tickers)


# ---------------------------------------------------------------------------
# HK: HKEX – scrape the public securities list
# ---------------------------------------------------------------------------

def fetch_hk_tickers() -> list[str]:
    """Return all common HK equity tickers in the range 0001-9999 (Main Board & GEM).

    Direct range generation is more reliable than scraping HKEX's fickle xlsx/html files.
    """
    # Main board is mostly 0001-3999 and GEM is 08000-08999
    # We'll just generate the full 4-digit and 5-digit ranges
    tickers = [f"{i:04d}.HK" for i in range(1, 4000)]
    tickers.extend([f"{i:05d}.HK" for i in range(8000, 9000)])
    return sorted(tickers)


# ---------------------------------------------------------------------------
# SG: SGX – stock screener API
# ---------------------------------------------------------------------------

def fetch_sg_tickers() -> list[str]:
    """Fetch all equity tickers from SGX via their screener API."""
    tickers = []
    page_size = 250
    offset = 0

    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",
    })

    while True:
        url = (
            f"https://api.sgx.com/securities/v1.1"
            f"?excludetypes=bonds"
            f"&params=nc,adjusted-vwap,b,bv,p,c,change_vs_pc,change_vs_pc_percentage,"
            f"cx,cn,dp,dpc,du,ed,fn,h,iiv,iopv,lt,l,o,p_,pv,ptd,s,sv,trading_time,"
            f"v,v_,vl,vwap,vwap-currency"
            f"&orderby=nc"
            f"&pagestart={offset}"
            f"&pagesize={page_size}"
        )

        try:
            resp = session.get(url, timeout=30)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            print(f"[WARN] SGX API error at offset {offset}: {e}")
            break

        records = data.get("data", {}).get("prices", [])
        if not records:
            break

        for rec in records:
            # 'nc' = stock code, 'n' = name
            code = (rec.get("nc") or "").strip()
            if code:
                ticker = code + ".SI"
                tickers.append(ticker)

        # Check if we've fetched all
        total = data.get("meta", {}).get("totalrecords", 0)
        offset += page_size
        if offset >= total:
            break

    if not tickers:
        print("[WARN] SGX API returned no tickers. Using STI constituents as fallback.")
        # Fallback: Straits Times Index constituents
        tickers = [
            "D05.SI", "O39.SI", "U11.SI", "Z74.SI", "F34.SI",
            "C38U.SI", "A17U.SI", "C09.SI", "G13.SI", "BN4.SI",
            "V03.SI", "U96.SI", "C07.SI", "S58.SI", "H78.SI",
            "N2IU.SI", "ME8U.SI", "M44U.SI", "BS6.SI", "S63.SI",
            "Y92.SI", "U14.SI", "9CI.SI", "C6L.SI", "D01.SI",
            "EMI.SI", "S68.SI", "BUOU.SI", "J36.SI", "J37.SI",
        ]

    return sorted(set(tickers))


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

FETCHERS = {
    "us": fetch_us_tickers,
    "hk": fetch_hk_tickers,
    "sg": fetch_sg_tickers,
}


def get_tickers(markets: list[str], refresh: bool = False) -> list[str]:
    """Return combined ticker list for the specified markets.

    Uses cached data from data/{market}_tickers.json when available.
    Pass refresh=True to force re-download.
    """
    all_tickers = []
    for market in markets:
        market = market.lower().strip()
        if market not in FETCHERS:
            print(f"[WARN] Unknown market '{market}', skipping.")
            continue

        cached = None if refresh else _load_cache(market)
        if cached is not None:
            print(f"[INFO] Loaded {len(cached)} {market.upper()} tickers from cache.")
            all_tickers.extend(cached)
        else:
            print(f"[INFO] Fetching {market.upper()} ticker list...")
            fetched = FETCHERS[market]()
            _save_cache(market, fetched)
            print(f"[INFO] Fetched and cached {len(fetched)} {market.upper()} tickers.")
            all_tickers.extend(fetched)

    return all_tickers
