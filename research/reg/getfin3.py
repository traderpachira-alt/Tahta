import sys, json, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, "scripts")
import fetch_data as fd, isyatirim
cache_dir = Path(sys.argv[1]); cp = cache_dir / "isyatirim.json"
try: cache = json.loads(cp.read_text(encoding="utf-8"))
except Exception: cache = {}
for k in range(3):
    if (cache.get("summary") or {}).get("data"): break
    try: cache["summary"] = {"_ts": time.time(), "data": isyatirim.fetch_summary()}
    except Exception as e: print("özet alınamadı", e, flush=True); time.sleep(20)
fin = cache.setdefault("fin", {})
tickers, tier, *_ = fd.load_universe(cache_dir)
periods = isyatirim.recent_periods()
todo = [t for t in tickers if not (fin.get(t) or {}).get("periods")]
print("yapılacak", len(todo), flush=True)
def one(c):
    for k in range(3):
        try:
            g, d = isyatirim.fetch_financials(c, None, periods); return c, g, d
        except Exception as e:
            time.sleep(3 * (k + 1)); err = e
    return c, None, None
done = 0
with ThreadPoolExecutor(1) as ex:
    futs = [ex.submit(one, c) for c in todo]
    for f in as_completed(futs):
        c, g, d = f.result(); done += 1
        if d:
            now = time.time()
            fin[c] = {"_ts": now, "_full": now, "_chk": now, "v": isyatirim.SCHEMA, "group": g, "periods": d}
        if done % 15 == 0 or done == len(todo):
            cp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8"); print("kaydedildi", done, "/", len(todo), flush=True)
print("bitti", sum(1 for t in tickers if (fin.get(t) or {}).get("periods")), "/", len(tickers), flush=True)
