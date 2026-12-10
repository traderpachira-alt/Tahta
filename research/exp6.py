"""Piyasa yapısıyla sıkışma: salınım tepeleri/dipleri (HH, HL, LH, LL) ile kararsız (daralan) bölge ve kırılımı."""
import sys, pickle
from collections import Counter
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, "research/_veri")
import lab
from exp1 import ALL, ZA

TR = pickle.load(open("research/_veri/alltr_def4.pkl", "rb"))
OPEN = {}
for k, L in TR.items():
    for x in L:
        OPEN.setdefault(x["sym"], []).append((x["d0"], x["d1"], k))

ZUP = lambda F: (F["s50"] > F["s200"]) & (F["c"] > F["s200"])


def pivots(F, k):
    """Salınım noktaları: i'nin her iki yanında k mum boyunca en yüksek (tepe) / en düşük (dip). i+k'de kesinleşir.
    Ardışık aynı türden noktalarda daha uçta olan tutulur (tepe-dip sırası dönüşümlü)."""
    key = f"_pv{k}"
    if key in F:
        return F[key]
    h, l = F["h"], F["l"]
    n = len(h)
    raw = []
    for i in range(k, n - k):
        if h[i] == np.max(h[i - k:i + k + 1]):
            raw.append((i, "H", h[i]))
        if l[i] == np.min(l[i - k:i + k + 1]):
            raw.append((i, "L", l[i]))
    seq = []
    for p in raw:
        if seq and seq[-1][1] == p[1]:
            if (p[1] == "H" and p[2] >= seq[-1][2]) or (p[1] == "L" and p[2] <= seq[-1][2]):
                seq[-1] = p
            continue
        seq.append(p)
    F[key] = seq
    return seq


def MS(F, k=3, ctx="up", top="lh", maxwait=30, volx=1.5, strict=True, need_contract=True):
    """ctx: 'up'  = önce HH + HL (yükseliş), sonra LH + HL (daralma)
            'down'= önce LL + LH (düşüş), sonra HL + LH (daralma)
            'any' = yalnızca son tepe < önceki tepe ve son dip > önceki dip
       top: 'lh' bölge tepesi = son (alçalan) tepe · 'hh' = önceki (büyük) tepe, yani bölgenin tamamı
       Kırılım: kapanış bölge tepesinin üstünde (ilk kez), son nokta kesinleştikten sonra en fazla maxwait mum içinde;
       arada kapanış bölge dibinin altına inerse bölge geçersiz. Stop: bölge dibi − 0,2 ATR (en fazla 3 ATR)."""
    c, out = F["c"], []
    seq = pivots(F, k)
    conf = [p[0] + k for p in seq]          # kesinleşme mumu
    j = 0
    known = []
    zone = None                              # (dip, tepe, oluşma mumu)
    last = -10**9
    for t in range(k + 1, len(c)):
        new = False
        while j < len(seq) and conf[j] <= t:
            known.append(seq[j]); j += 1; new = True
        if new and len(known) >= 6:
            hs = [p for p in known[-6:] if p[1] == "H"]
            ls = [p for p in known[-6:] if p[1] == "L"]
            zone = None
            if len(hs) >= 3 and len(ls) >= 3:
                (h0, h1, h2), (l0, l1, l2) = [p[2] for p in hs[-3:]], [p[2] for p in ls[-3:]]
                contract = h2 < h1 and l2 > l1
                if ctx == "up":
                    okc = h1 > h0 and l1 > l0 and contract
                elif ctx == "down":
                    okc = h1 < h0 and l1 < l0 and contract
                else:
                    okc = contract
                if okc:
                    zt = h2 if top == "lh" else h1
                    zone = (l2, zt, t)
        if zone is None or t < F["start"]:
            continue
        zb, zt, t0 = zone
        if c[t] < zb or t - t0 > maxwait:
            zone = None
            continue
        if not (c[t] > zt and c[t - 1] <= zt):
            continue
        if strict and (F["clv"][t] < 0.7 or F["body"][t] < 0.5):
            continue
        if volx and not F["v"][t] >= volx * F["v20"][t]:
            continue
        if t <= last + 5:
            continue
        out.append((t, max(zb - 0.2 * F["atr"][t], c[t] - 3 * F["atr"][t]), (round(zb, 4), round(zt, 4))))
        last = t
        zone = None
    return out


def run(name, rule, zone):
    lab.RULES[name] = (rule, zone)
    with Pool(4) as P:
        sigs = [x for o, _ in P.map(lab._run_sym, [(s, name, None) for s in lab.SYMS], chunksize=8) for x in o]
        if len(sigs) < 20:
            print(f"\n=== {name}: {len(sigs)} sinyal (az)"); return
        kk = float(np.median([x["katr"] for x in sigs]))
        rnd = [x for _, r in P.map(lab._run_sym, [(s, name, kk) for s in lab.SYMS], chunksize=8) for x in r]
    for x in sigs:
        x["ov"] = sorted({q for d0, d1, q in OPEN.get(x["sym"], []) if d0 <= x["d0"] <= d1})
    ovc = Counter(q for x in sigs for q in x["ov"])

    def st(sel, ex, ts=("30", "50", "100", "TÜM")):
        rs = np.array([x[ex][0] for x in sel if x[ex] and x["tier"] in ts])
        return (len(rs), rs.mean() if len(rs) else np.nan, rs.std() / np.sqrt(len(rs)) if len(rs) > 1 else np.nan)

    def rm(ex, f=lambda x: True, ts=("30", "50", "100", "TÜM")):
        rr = [x[ex] for x in rnd if x[ex] is not None and x["tier"] in ts and f(x)]
        return np.mean(rr) if rr else np.nan

    print(f"\n=== {name}: {len(sigs)} sinyal · risk medyanı %{np.median([x['rp'] for x in sigs]) * 100:.1f} ({kk:.1f} ATR) · "
          f"örtüşme %{np.mean([bool(x['ov']) for x in sigs]) * 100:.0f} (Squeeze Break {ovc.get('sqzbrk', 0)}, Donchian {ovc.get('donchian', 0)})")
    for ex in ("t20", "trail", "chan", "2"):
        n, m, se = st(sigs, ex); r = rm(ex)
        n1, m1, _ = st(sigs, ex, ("30", "50", "100")); r1 = rm(ex, ts=("30", "50", "100"))
        print(f"  {ex:5} TÜM n{n} {m:+.2f}R (rast {r:+.2f}, fark t{(m - r) / se:.1f}) | BIST100 n{n1} {m1:+.2f}R (rast {r1:+.2f})")
    for lab_, f in (("2022–24", lambda x: x["y"] <= 2024), ("2025–26", lambda x: x["y"] >= 2025)):
        n, m, _ = st([x for x in sigs if f(x)], "t20"); n2, m2, _ = st([x for x in sigs if f(x) and not x["ov"]], "t20")
        print(f"  t20 {lab_}: {m:+.2f}R ({n}) · örtüşmeyen {m2:+.2f}R ({n2}) · rastgele {rm('t20', f):+.2f}")


if __name__ == "__main__":
    lab.prep()
    for k in (3, 5):
        run(f"k{k} yükselişte daralma, LH kırılımı", lambda F, k=k: MS(F, k, "up", "lh"), ZUP)
        run(f"k{k} yükselişte daralma, bölge tepesi (HH) kırılımı", lambda F, k=k: MS(F, k, "up", "hh"), ZUP)
        run(f"k{k} düşüşte daralma, LH kırılımı", lambda F, k=k: MS(F, k, "down", "lh"), ZA)
        run(f"k{k} düşüşte daralma, bölge tepesi kırılımı", lambda F, k=k: MS(F, k, "down", "hh"), ZA)
        run(f"k{k} her daralma, LH kırılımı", lambda F, k=k: MS(F, k, "any", "lh"), ALL)
    # filtre katkısı (k=3, her daralma)
    run("k3 her daralma, LH, hacim şartı yok", lambda F: MS(F, 3, "any", "lh", volx=0), ALL)
    run("k3 her daralma, LH, kapanış/gövde şartı yok", lambda F: MS(F, 3, "any", "lh", strict=False), ALL)
