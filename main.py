"""
Value Stock Filter – CLI entry point.

Screens stocks across US, HK, and SG markets using value investing criteria
and outputs results to CSV.

Usage:
    python main.py                          # Screen all markets, output to results.csv
    python main.py --markets hk,sg          # Screen only HK and SG
    python main.py --output my_picks.csv    # Custom output filename
    python main.py --refresh-tickers        # Force re-download ticker lists
    python main.py --workers 8              # Use 8 threads
"""

import argparse
import csv
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from tickers import get_tickers
from filters import screen_stock


def format_market_cap(val) -> str:
    """Format market cap to human-readable string."""
    if val is None:
        return "N/A"
    try:
        val = float(val)
    except (ValueError, TypeError):
        return "N/A"
    if val >= 1e12:
        return f"{val / 1e12:.1f}T"
    if val >= 1e9:
        return f"{val / 1e9:.1f}B"
    if val >= 1e6:
        return f"{val / 1e6:.0f}M"
    return f"{val:,.0f}"


def run_screen(markets: list[str], workers: int, refresh: bool) -> list[dict]:
    """Run the stock screener and return passing stocks."""
    tickers = get_tickers(markets, refresh=refresh)
    total = len(tickers)
    print(f"\n{'=' * 60}")
    print(f"  Screening {total} stocks across {', '.join(m.upper() for m in markets)}")
    print(f"  Criteria: P/E < 20 | Cash Flow +2yr | Revenue Growth +3yr")
    print(f"  Workers: {workers}")
    print(f"{'=' * 60}\n")

    results = []
    completed = 0
    start_time = time.time()

    with ThreadPoolExecutor(max_workers=workers) as executor:
        future_to_ticker = {
            executor.submit(screen_stock, ticker): ticker
            for ticker in tickers
        }

        for future in as_completed(future_to_ticker):
            completed += 1
            ticker = future_to_ticker[future]

            # Progress display
            elapsed = time.time() - start_time
            rate = completed / elapsed if elapsed > 0 else 0
            eta = (total - completed) / rate if rate > 0 else 0
            print(
                f"\r  [{completed}/{total}] {ticker:<12s} "
                f"| Found: {len(results)} "
                f"| ETA: {eta / 60:.0f}min  ",
                end="",
                flush=True,
            )

            try:
                result = future.result()
                if result is not None:
                    results.append(result)
            except Exception:
                pass

    print(f"\n\n  Done! Found {len(results)} stocks in {time.time() - start_time:.0f}s.\n")

    # Sort by P/E ascending
    results.sort(key=lambda x: x.get("pe") or 999)
    return results


def write_csv(results: list[dict], output_path: str):
    """Write results to CSV file."""
    fieldnames = [
        "ticker", "name", "pe", "price", "currency",
        "market_cap", "rev_growth_yr1", "rev_growth_yr2", "rev_growth_yr3",
    ]

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for r in results:
            growths = r.get("rev_growth_pct", [])
            row = {
                "ticker": r["ticker"],
                "name": r["name"],
                "pe": r["pe"],
                "price": r.get("price", ""),
                "currency": r.get("currency", ""),
                "market_cap": r.get("market_cap", ""),
                "rev_growth_yr1": f"{growths[0]}%" if len(growths) > 0 else "",
                "rev_growth_yr2": f"{growths[1]}%" if len(growths) > 1 else "",
                "rev_growth_yr3": f"{growths[2]}%" if len(growths) > 2 else "",
            }
            writer.writerow(row)

    print(f"  Results saved to: {output_path}")


def print_table(results: list[dict]):
    """Print a summary table to stdout."""
    if not results:
        print("  No stocks passed all filters.")
        return

    header = f"  {'Ticker':<12s} {'Name':<30s} {'P/E':>6s} {'Mkt Cap':>10s} {'Rev Growth (3yr)':>20s}"
    print(header)
    print("  " + "-" * (len(header) - 2))

    for r in results:
        growths = r.get("rev_growth_pct", [])
        growth_str = ", ".join(f"{g:+.1f}%" for g in growths) if growths else "N/A"
        mc = format_market_cap(r.get("market_cap"))
        pe = f"{r['pe']:.1f}" if r.get("pe") else "N/A"
        print(f"  {r['ticker']:<12s} {r['name']:<30s} {pe:>6s} {mc:>10s} {growth_str:>20s}")

    print()


def main():
    parser = argparse.ArgumentParser(
        description="Value Stock Filter – screen US/HK/SG markets for value stocks."
    )
    parser.add_argument(
        "--markets",
        type=str,
        default="us,hk,sg",
        help="Comma-separated markets to screen (default: us,hk,sg)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="CSV output path (default: results_YYYYMMDD_HHMMSS.csv)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Number of concurrent threads (default: 4)",
    )
    parser.add_argument(
        "--refresh-tickers",
        action="store_true",
        help="Force re-download of ticker lists",
    )

    args = parser.parse_args()
    markets = [m.strip() for m in args.markets.split(",") if m.strip()]

    if not markets:
        print("Error: No markets specified.")
        sys.exit(1)

    results = run_screen(markets, args.workers, args.refresh_tickers)

    # Print summary table
    print_table(results)

    # Write CSV
    if args.output:
        output_path = args.output
    else:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = f"results_{timestamp}.csv"

    write_csv(results, output_path)


if __name__ == "__main__":
    main()
