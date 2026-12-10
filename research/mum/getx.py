import pickle, yfinance as yf, pandas as pd
OUT = "research/_veri/kripto/hourly.pkl"
CRYPTO = ["BTC", "ETH", "BNB", "SOL", "XRP", "ADA", "DOGE", "AVAX", "DOT", "LINK", "LTC", "BCH", "TRX", "ATOM", "XLM", "ETC", "NEAR",
          "UNI", "FIL", "APT", "ARB", "OP", "ICP", "HBAR", "TON11419", "SUI20947", "AAVE", "INJ", "RENDER", "ALGO", "VET", "SHIB"]
COMM = {"GC=F": "Altın", "SI=F": "Gümüş", "PL=F": "Platin", "PA=F": "Paladyum", "HG=F": "Bakır", "CL=F": "WTI petrol",
        "BZ=F": "Brent", "NG=F": "Doğalgaz", "RB=F": "Benzin", "HO=F": "Isıtma yağı", "ZC=F": "Mısır", "ZW=F": "Buğday",
        "ZS=F": "Soya", "KC=F": "Kahve", "SB=F": "Şeker", "CC=F": "Kakao", "CT=F": "Pamuk", "LE=F": "Canlı sığır", "HE=F": "Domuz"}
out = {"crypto": {}, "comm": {}, "names": COMM}
for grp, syms in (("crypto", [c + "-USD" for c in CRYPTO]), ("comm", list(COMM))):
    d = yf.download(syms, period="730d", interval="1h", auto_adjust=False, group_by="ticker", progress=False, threads=True)
    for s in syms:
        if s not in d.columns.get_level_values(0): continue
        x = d[s][["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
        if len(x) > 2000: out[grp][s] = x
    print(grp, len(out[grp]), {s: (len(x), str(x.index[0])[:10]) for s, x in list(out[grp].items())[:4]}, flush=True)
pickle.dump(out, open(OUT, "wb"))
