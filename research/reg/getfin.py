import sys
from pathlib import Path
sys.path.insert(0, "scripts")
import fetch_data as fd, isyatirim
cache = Path(sys.argv[1]); cache.mkdir(parents=True, exist_ok=True)
tickers, tier, *_ = fd.load_universe(cache)
summ, fin = isyatirim.load(tickers, cache / "isyatirim.json", 3, 2000, log=lambda s: print(s, flush=True))
print("özet", len(summ), "mali tablo", len(fin))
