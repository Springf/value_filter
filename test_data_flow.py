from filters import check_pe
import yfinance as yf
import time

tickers = ["0005.HK", "D05.SI"]

for t in tickers:
    print(f"\n--- Testing {t} ---")
    try:
        stock = yf.Ticker(t)
        # Try a few times to get info
        info = None
        for i in range(3):
            try:
                info = stock.info
                if info: break
            except:
                pass
            time.sleep(2)
            
        if not info:
            print("  FAIL: Still no info (likely blocked)")
            continue
            
        print(f"  P/E: {info.get('trailingPE')}")
        print(f"  Name: {info.get('shortName')}")
    except Exception as e:
        print(f"  ERROR: {e}")
