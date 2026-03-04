import io
import requests
import openpyxl

url = "https://www.hkex.com.hk/eng/services/trading/securities/securitieslists/ListOfSecurities.xlsx"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
}

resp = requests.get(url, headers=headers, timeout=60)
wb = openpyxl.load_workbook(io.BytesIO(resp.content), read_only=True)
ws = wb.active
rows = list(ws.iter_rows(values_only=True))

print(f"Total rows: {len(rows)}")
for i in range(20):
    print(f"Row {i}: {rows[i]}")
