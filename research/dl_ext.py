import json, pickle, sys
import pandas as pd, yfinance as yf
d = sys.argv[1]
idx = json.load(open(f"{d}/idx.json"))
CRYPTO = ["BTC", "ETH", "BNB", "SOL", "XRP", "ADA", "DOGE", "TRX", "AVAX", "LINK", "DOT", "SHIB", "LTC", "BCH", "UNI", "NEAR", "XLM",
          "ATOM", "ETC", "FIL", "ICP", "HBAR", "VET", "INJ", "AAVE", "ALGO", "GRT", "SAND", "MANA", "AXS", "EGLD", "THETA", "XTZ",
          "EOS", "FLOW", "CHZ", "CRV", "KAVA", "ZEC", "DASH", "NEO", "QNT", "XMR", "SNX", "COMP", "1INCH", "ENJ", "BAT", "ZIL", "KSM",
          "IOTA", "WAVES", "LRC", "CELO", "ANKR", "RVN", "STX", "MINA", "GALA", "IMX"]
def grab(tickers):
    out = {}
    for i in range(0, len(tickers), 100):
        part = tickers[i:i + 100]
        df = yf.download(part, period="5y", interval="1d", auto_adjust=True, group_by="ticker", progress=False, threads=True)
        for t in part:
            try:
                x = df[t].dropna(how="all")
            except KeyError:
                continue
            if len(x) > 300 and x["Close"].notna().sum() > 300:
                out[t] = x[["Open", "High", "Low", "Close", "Volume"]].dropna()
    return out
us = grab(idx["sp500"])
cr = grab([c + "-USD" for c in CRYPTO])
pickle.dump({"us": us, "crypto": cr, "sp100": idx["sp100"]}, open(f"{d}/ext_data.pkl", "wb"))
print("ABD:", len(us), "hisse · kripto:", len(cr), "coin")
k = next(iter(us)); print(k, us[k].index[0], us[k].index[-1])
