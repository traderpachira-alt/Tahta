"""Arşivdeki saatlik çubuklar → 4 saatlik mumlar (sitedeki intraday.to_h4 ile aynı). Günlük fiyat: kurumsal işlem düzeltmeli,
hacim nominal (sitedeki gibi)."""
import sys, pickle
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, "scripts")
import archive, intraday
SP = "research/_veri"
D = pickle.load(open(f"{SP}/mum/data.pkl", "rb"))
fx = D["fx"]; now = float(fx.iloc[-1])
H = archive.load_prices(Path(f"{SP}/veri"), "saatlik")
out = {}
for s, h in H.items():
    d = D["P"].get(s)
    if d is None:
        continue
    d = d.copy(); d["Volume"] = d["Volume"] / (now / fx.reindex(d.index, method="ffill").bfill()).to_numpy()   # nominal hacim
    h = h.copy(); h.index = pd.DatetimeIndex(h.index).tz_localize("Europe/Istanbul")
    g = intraday.to_h4(h, d)
    if g is not None:
        out[s] = g
first = min(g.index[0] for g in out.values()); print("hisse", len(out), "· ilk mum", first, "· son", max(g.index[-1] for g in out.values()),
      "· ortalama mum", int(np.mean([len(g) for g in out.values()])))
pickle.dump(out, open(f"{SP}/mum/h4.pkl", "wb"))
