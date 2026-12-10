import sys, pickle
import numpy as np, pandas as pd
sys.path.insert(0, "research/_veri")
import lab, exp6
from exp1 import ZA, ALL
SP = "research/_veri"
# şu an kaçırılan ralliler (7 strateji, varsayılan çıkış)
G = pd.read_pickle(f"{SP}/gaps.pkl")
TR = pickle.load(open(f"{SP}/alltr_def4.pkl", "rb"))
nz = lambda x: pd.Timestamp(x).tz_localize(None) if pd.Timestamp(x).tz else pd.Timestamp(x)
pos = {}
for k, L in TR.items():
    for x in L:
        pos.setdefault(x["sym"], []).append((nz(x["d0"]), nz(x["d1"])))
miss = []
for _, g in G.iterrows():
    if not any(d0 <= g.d + pd.Timedelta(days=7) and d1 >= g.d + pd.Timedelta(days=1) for d0, d1 in pos.get(g.sym, [])):
        miss.append((g.sym, g.d))
print("şu an kaçırılan:", len(miss))

def stair(F, zone="weak", er=0.6, rlo=0.05, rhi=0.15, quiet=0.04, need_a20=True):
    """Düzgün (sessiz) yükseliş: ER10 ≥ er, 10 günlük getiri rlo…rhi, 7 günde en büyük günlük hareket ≤ quiet; koşulun ilk sağlandığı gün.
    zone: weak = SMA200 altı ya da SMA50 < SMA200 (düşüş / trend kuruluyor) · below = yalnızca SMA200 altı.
    Stop: son 10 günün en düşüğü − 0,2 ATR (en fazla 3 ATR)."""
    c, l = F["c"], F["l"]
    key = "_st"
    if key not in F:
        cs = pd.Series(c); d = cs.diff()
        F[key] = ((cs - cs.shift(10)) / d.abs().rolling(10).sum()).to_numpy(), (cs / cs.shift(10) - 1).to_numpy(), cs.pct_change().abs().rolling(7).max().to_numpy()
    E, R10, MX = F[key]
    ok = (E >= er) & (R10 >= rlo) & (R10 <= rhi) & (MX <= quiet)
    if zone == "below":
        ok &= c < F["s200"]
    else:
        ok &= (c < F["s200"]) | (F["s50"] < F["s200"])
    if need_a20:
        ok &= c > F["s20"]
    out = []
    for t in range(F["start"], len(c)):
        if ok[t] and not ok[t - 1]:
            a = F["atr"][t]
            out.append((t, max(np.min(l[t - 10:t + 1]) - 0.2 * a, c[t] - 3 * a)))
    return out

def fast(F, thr=0.20, zone="up"):
    """Hızlı yükseliş devamı: 10 günlük getiri ≥ thr (ilk gün); zone up = SMA200 üstü. Stop 2,5 ATR."""
    c = F["c"]
    r10 = np.r_[np.full(10, np.nan), c[10:] / c[:-10] - 1]
    ok = (r10 >= thr) & (c > F["s200"])
    return [(t, c[t] - 2.5 * F["atr"][t]) for t in range(F["start"], len(c)) if ok[t] and not ok[t - 1]]

def cover(name, rule):
    lab.RULES[name] = (rule, ALL)
    from multiprocessing import Pool
    with Pool(4) as Pp:
        sigs = [x for o, _ in Pp.map(lab._run_sym, [(s, name, None) for s in lab.SYMS], chunksize=8) for x in o]
    by = {}
    for x in sigs:
        by.setdefault(x["sym"], []).append(x["d0"])
    caught = sum(any(d - pd.Timedelta(days=5) <= z <= d + pd.Timedelta(days=12) for z in by.get(s, [])) for s, d in miss)
    print(f"  → kaçırılan {len(miss)} ralliden yakalanan {caught} (%{caught/len(miss)*100:.1f})")

ZW = lambda F: (F["c"] < F["s200"]) | (F["s50"] < F["s200"])
ZUP = lambda F: F["c"] > F["s200"]
lab.prep()
for nm, fn, z in [
    ("Sessiz toparlanma: zayıf bölge, ER≥0,6, +%5–15, sessiz ≤%4", lambda F: stair(F), ZW),
    ("Sessiz toparlanma: yalnızca SMA200 altı", lambda F: stair(F, zone="below"), ZA),
    ("Sessiz toparlanma: ER≥0,7", lambda F: stair(F, er=0.7), ZW),
    ("Sessiz toparlanma: +%3–12", lambda F: stair(F, rlo=0.03, rhi=0.12), ZW),
    ("Sessiz toparlanma: sessizlik ≤%5", lambda F: stair(F, quiet=0.05), ZW),
    ("Hızlı yükseliş devamı: 10g ≥ +%20, SMA200 üstü", lambda F: fast(F), ZUP),
    ("Hızlı yükseliş devamı: 10g ≥ +%15", lambda F: fast(F, 0.15), ZUP),
]:
    exp6.run(nm, fn, z); cover(nm, fn)
