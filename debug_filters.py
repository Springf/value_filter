from filters import screen_stock, check_pe, check_cashflow, check_revenue_growth
import yfinance as yf

tickers = ["0005.HK", "0700.HK", "D05.SI", "Z74.SI"]

for t in tickers:
    print(f"\n--- Debugging {t} ---")
    stock = yf.Ticker(t)
    info = stock.info
    if not info:
        print("  FAIL: No info returned (likely 401 or delisted)")
        continue
    
    pe_pass = check_pe(info)
    print(f"  P/E: {info.get('trailingPE')} (Pass: {pe_pass})")
    
    cf_pass = check_cashflow(stock)
    print(f"  Cash Flow Pass: {cf_pass}")
    if not cf_pass:
        cf = stock.cashflow
        if cf is not None and not cf.empty:
            print(f"    Available rows: {cf.index.tolist()[:10]}")
    
    rev_pass = check_revenue_growth(stock)
    print(f"  Revenue Growth Pass: {rev_pass}")
    if not rev_pass:
        inc = stock.income_stmt
        if inc is not None and not inc.empty:
            print(f"    Available rows: {inc.index.tolist()[:10]}")
            for label in ["Total Revenue", "Revenue", "Total Revenue And Other Income"]:
                if label in inc.index:
                    print(f"    {label}: {inc.loc[label].tolist()}")
