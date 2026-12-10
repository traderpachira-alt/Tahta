import json, os, sys, time, urllib.request
import pandas as pd
d = sys.argv[1]
WANT = ["BTC", "ETH", "SOL", "XRP", "DOGE", "ADA", "AVAX", "LINK", "DOT", "LTC", "BCH", "NEAR", "XLM", "ATOM", "ETC", "UNI", "HBAR", "ICP", "FIL", "AAVE"]
def get(url):
    for i in range(6):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "tahta-research"})
            return json.loads(urllib.request.urlopen(req, timeout=30).read())
        except Exception as e:
            time.sleep(1.5 * (i + 1))
    return None
prods = {p["id"] for p in get("https://api.exchange.coinbase.com/products") or []}
syms = [c for c in WANT if f"{c}-USD" in prods]
print("Coinbase'de olanlar:", syms, flush=True)
end = pd.Timestamp("2026-11-25T00:00:00Z")
start0 = pd.Timestamp("2018-01-01T00:00:00Z")
for c in syms:
    f = f"{d}/{c}_1h.pkl"
    if os.path.exists(f):
        continue
    rows, t, empty = [], start0, 0
    while t < end:
        t2 = min(end, t + pd.Timedelta(hours=300))
        js = get(f"https://api.exchange.coinbase.com/products/{c}-USD/candles?granularity=3600&start={t:%Y-%m-%dT%H:%M:%SZ}&end={t2:%Y-%m-%dT%H:%M:%SZ}")
        if js:
            rows += js; empty = 0
        else:
            empty += 1
        t = t2
        time.sleep(0.12)
    df = pd.DataFrame(rows, columns=["ts", "Low", "High", "Open", "Close", "Volume"]).drop_duplicates("ts")
    df.index = pd.to_datetime(df.ts, unit="s"); df = df.sort_index()[["Open", "High", "Low", "Close", "Volume"]].astype(float)
    df.to_pickle(f)
    print(c, len(df), df.index[0], df.index[-1], flush=True)
print("bitti")
