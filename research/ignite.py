import pickle
import numpy as np, pandas as pd
SP = "research/_veri"
D = pickle.load(open(f"{SP}/ch_data.pkl", "rb")); P, T = D["prices"], D["tier"]
G = pd.read_pickle(f"{SP}/gaps.pkl")
TR = pickle.load(open(f"{SP}/alltr_def4.pkl", "rb"))
nz = lambda x: pd.Timestamp(x).tz_localize(None) if pd.Timestamp(x).tz else pd.Timestamp(x)
pos = {}
for k, L in TR.items():
    for x in L:
        pos.setdefault(x["sym"], []).append((nz(x["d0"]), nz(x["d1"])))
cache = {}
def arr(sym):
    if sym not in cache:
        df = P[sym].dropna()
        ix = df.index.tz_localize(None) if df.index.tz is not None else df.index
        o, h, l, c, v = (df[k].to_numpy(float) for k in ("Open", "High", "Low", "Close", "Volume"))
        v20 = pd.Series(v).shift(1).rolling(20).mean().to_numpy()
        cache[sym] = (ix, o, h, l, c, v, v20)
    return cache[sym]
rows = []
for _, g in G.iterrows():
    ix, o, h, l, c, v, v20 = arr(g.sym)
    i = ix.get_loc(g.d)
    hit = any(d0 <= ix[min(i + 5, len(ix) - 1)] and d1 >= ix[min(i + 1, len(ix) - 1)] for d0, d1 in pos.get(g.sym, []))
    pk = i + 1 + int(np.argmax(c[i + 1:i + 21]))
    ign = None
    for j in range(i + 1, min(i + 6, len(c))):
        r = c[j] / c[j - 1] - 1
        if r >= 0.05 and v[j] >= 2 * v20[j]:
            ign = j; break
    rows.append({"hit": hit, "ign": ign is not None, "ign_day": (ign - i) if ign else None,
                 "left": (c[pk] / c[ign] - 1) if ign else None, "gain": g.gain,
                 "d1": c[i + 1] / c[i] - 1, "v1": v[i + 1] / v20[i + 1] if v20[i + 1] > 0 else np.nan,
                 "gap1": o[i + 1] / c[i] - 1, "A": not g.above200})
R = pd.DataFrame(rows)
M = R[~R.hit]
print(f"Kaçırılan ralli: {len(M)}")
print(f"İlk 5 günde ateşleme günü (≥%5 yükseliş, ≥2x hacim) olan: %{M.ign.mean()*100:.0f} · yakalananlarda %{R[R.hit].ign.mean()*100:.0f}")
print("Ateşleme günü dağılımı (başlangıçtan sonra kaçıncı gün):", M.ign_day.value_counts().sort_index().to_dict())
print(f"Ateşleme kapanışından zirveye kalan: medyan %{M.left.median()*100:.0f} · ortalama %{M.left.mean()*100:.0f} · ≥%10 kalan oranı %{(M.left>=0.10).mean()*100:.0f}")
print(f"İlk günün getirisi medyan %{M.d1.median()*100:.1f} · ilk gün hacmi medyan {M.v1.median():.1f}x · ilk gün açılış boşluğu medyan %{M.gap1.median()*100:.1f}")
print(f"A bölgesinde (SMA200 altı) ateşleme oranı %{M[M.A].ign.mean()*100:.0f} · diğerlerinde %{M[~M.A].ign.mean()*100:.0f}")

# Rallinin gidişatı: başlangıçtan k gün sonra kümülatif getiri ve zirveye kalan
path = {k: [] for k in (2, 5, 8, 10, 15, 20)}
brk = []
for (_, g), hit in zip(G.iterrows(), R.hit):
    if hit: continue
    ix, o, h, l, c, v, v20 = arr(g.sym)
    i = ix.get_loc(g.d)
    seg = c[i:i + 21] / c[i] - 1
    pk = int(np.argmax(seg[1:])) + 1
    for k in path:
        if k < len(seg):
            path[k].append((seg[k], seg[pk] - seg[k] if pk > k else 0.0, pk > k))
    # ilk 10 günde 20 günlük zirvenin kapanışla kırılması
    hi20 = pd.Series(h).shift(1).rolling(20).max().to_numpy()
    s200 = pd.Series(c).rolling(200).mean().to_numpy()
    s50 = pd.Series(c).rolling(50).mean().to_numpy()
    jb = next((j for j in range(i + 1, min(i + 11, len(c))) if c[j] > hi20[j] and c[j - 1] <= hi20[j - 1]), None)
    brk.append({"brk": jb is not None, "day": (jb - i) if jb else None,
                "left": (c[i + pk] / c[jb] - 1) if jb and i + pk > jb else (0.0 if jb else None),
                "trend": bool(jb and c[jb] > s200[jb] and s50[jb] > s200[jb])})
print("\nKaçırılan rallilerin gidişatı (medyan): gün → başlangıçtan getiri · zirveye kalan · zirve henüz gelmemiş oranı")
for k, L in path.items():
    a = np.array(L)
    print(f"  {k:2}. gün: %{np.median(a[:,0])*100:+5.1f} · kalan %{np.median(a[:,1])*100:4.1f} · zirve sonra %{a[:,2].mean()*100:.0f}")
B = pd.DataFrame(brk)
print(f"\nİlk 10 günde 20 günlük zirve kapanışla kırıldı: %{B.brk.mean()*100:.0f} · medyan {B.day.median():.0f}. gün · kırılım kapanışından zirveye kalan medyan %{B.left.median()*100:.0f}")
print(f"  Bu kırılımların Donchian trend şartını sağlayanı: %{B[B.brk].trend.mean()*100:.0f} (geri kalanı trend şartı yüzünden elenmiş)")
