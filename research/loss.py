import pickle
import numpy as np, pandas as pd
from collections import Counter
SP = "research/_veri"
D = pickle.load(open(f"{SP}/ch_data.pkl", "rb"))
G = pd.read_pickle(f"{SP}/gaps.pkl")
TR = pickle.load(open(f"{SP}/alltr_def3.pkl", "rb"))
NEW = ("sqzbrk", "sma200rt", "vwaprc", "msbrk")
nz = lambda x: pd.Timestamp(x).tz_localize(None) if pd.Timestamp(x).tz else pd.Timestamp(x)
idx = {s: (df.index.tz_localize(None) if df.index.tz is not None else df.index) for s, df in D["prices"].items()}
pos = {}
for k, L in TR.items():
    for x in L:
        pos.setdefault(x["sym"], []).append(dict(x, k=k, d0=nz(x["d0"]), d1=nz(x["d1"])))
rows = []
for _, g in G.iterrows():
    ix = idx[g.sym]; i = ix.get_loc(g.d); df = D["prices"][g.sym]
    c = df["Close"].to_numpy(); h = df["High"].to_numpy()
    pk = i + 1 + int(np.argmax(c[i + 1:i + 21]))
    for x in pos.get(g.sym, []):
        if x["k"] not in NEW: continue
        if not (x["d0"] <= ix[min(i + 5, len(ix) - 1)] and x["d1"] >= ix[min(i + 1, len(ix) - 1)]): continue
        j0, j1 = ix.get_loc(x["d0"]), ix.get_loc(x["d1"])
        e = c[j0]
        after = c[j1 + 1:min(len(c), j1 + 21)]
        rows.append({"k": x["k"], "st": x["st"], "pct": x["pct"], "r": x["r"], "rp": x["rp"], "gain": g.gain,
                     "entry_vs_start": j0 - i, "exit_vs_peak": j1 - pk, "exit_vs_start": j1 - i,
                     "back_above": bool(len(after) and after.max() > e), "after_max": (after.max() / c[j1] - 1) if len(after) else np.nan,
                     "entry_vs_rallybase": e / c[i] - 1})
R = pd.DataFrame(rows)
L = R[R.pct < 0]
print(f"Yeni stratejilerin ralliyle çakışan işlemleri: {len(R)} · zararla kapanan {len(L)} (%{len(L)/len(R)*100:.0f})")
print("Zararlıların çıkış nedeni:", dict(Counter(L.st)))
print("Zararlıların stratejisi:", dict(Counter(L.k)))
print(f"Giriş, ralli başlangıcına göre (işlem günü, medyan): {L.entry_vs_start.median():.0f} · girişte fiyat ralli tabanının medyan %{L.entry_vs_rallybase.median()*100:+.0f} üstünde")
print(f"Ralli başlamadan önce girilen (giriş < başlangıç): %{(L.entry_vs_start < 0).mean()*100:.0f}")
print(f"Çıkış ralli başlangıcından sonra medyan {L.exit_vs_start.median():.0f} gün; zirveden önce çıkılan %{(L.exit_vs_peak < 0).mean()*100:.0f}")
print(f"Çıkıştan sonraki 20 günde fiyat giriş seviyesinin üstüne yeniden çıktı: %{L.back_above.mean()*100:.0f} · çıkıştan sonra medyan en yüksek +%{L.after_max.median()*100:.0f}")
print(f"Zararlılarda stop mesafesi medyan %{L.rp.median()*100:.1f} · kârlılarda %{R[R.pct>=0].rp.median()*100:.1f}")
S = L[L.st == "stop"]
print(f"Stop olanlar ({len(S)}): giriş ralli tabanının medyan %{S.entry_vs_rallybase.median()*100:+.0f} üstünde · stop sonra fiyat girişin üstüne döndü %{S.back_above.mean()*100:.0f} · ralli başlamadan önce stop olan %{(S.exit_vs_start <= 0).mean()*100:.0f}")
