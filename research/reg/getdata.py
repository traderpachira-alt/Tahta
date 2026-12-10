import sys, pickle
from pathlib import Path
sys.path.insert(0, "scripts")
import fetch_data as fd, corpact
cache = Path(".cache"); cache.mkdir(exist_ok=True)
tickers, tier, *_ = fd.load_universe(cache)
prices = fd.download_prices(tickers + [fd.INDEX])
P = {k: v for k, v in prices.items() if k != fd.INDEX}
corpact.adjust_all(P)
P[fd.INDEX] = prices[fd.INDEX]
pickle.dump({"prices": P, "tier": tier}, open(sys.argv[1], "wb"))
print(len(P), P[fd.INDEX].index[-1])
