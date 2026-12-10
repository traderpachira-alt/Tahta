"""Trend içi geri çekilme + yükseliş FVG'si (fiyat boşluğu) testi. Motor yalnızca okunur."""
import sys, pickle, zlib, warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
sys.path.insert(0, 'scripts')
import signals as S
from strategies import morningstar as MS
D = pickle.load(open('ch_data.pkl', 'rb')); TIER = D['tier']
P = {k: v for k, v in D['prices'].items() if k != 'XU100'}
HOLD = 40
EXITS = ['2', '3', 'trail', 'chan']
MAX_AGE = 30          # FVG en fazla 30 mum önce oluşmuş olmalı

def sim(F, t, entry, stop, mode, entry_bar_check):
    """Giriş t'de; limit girişte (B) giriş mumunda stop görüldüyse temkinli olarak stop sayılır."""
    risk = entry - stop
    if entry_bar_check and F['l'][t] <= stop:
        return {'status': 'stop', 'r': -1 - S.COST * entry / risk, 'pct': stop / entry - 1 - S.COST, 'exit_t': t}
    if mode == 'chan':
        lowx = F['lowx']; n = len(F['c']); cr = S.COST * entry / risk
        for i in range(t + 1, min(n, t + 1 + HOLD)):
            if F['l'][i] <= stop:
                px = min(stop, F['o'][i]); return {'status': 'stop', 'r': (px - entry) / risk - cr, 'pct': px / entry - 1 - S.COST, 'exit_t': i}
            if i > t + 1 and F['c'][i] < lowx[i]:
                px = F['c'][i]; return {'status': 'chan', 'r': (px - entry) / risk - cr, 'pct': px / entry - 1 - S.COST, 'exit_t': i}
        if n - 1 < t + HOLD: return {'status': 'open'}
        px = F['c'][t + HOLD]; return {'status': 'time', 'r': (px - entry) / risk - cr, 'pct': px / entry - 1 - S.COST, 'exit_t': t + HOLD}
    return S.simulate(F, t, entry, stop, mode, HOLD, (1.0, 1.0))

rows = []
for sym, df in P.items():
    tier = TIER.get(sym)
    if tier not in ('30', '50', '100', 'TÜM'): continue
    F = S.frame(df)
    if F is None or len(F['c']) < 260: continue
    o, h, l, c, atr, turn = F['o'], F['h'], F['l'], F['c'], F['atr'], F['turn']
    n = len(c); start = max(210, n - 4 * 252)
    cs = pd.Series(c); s50, s200 = cs.rolling(50).mean().to_numpy(), cs.rolling(200).mean().to_numpy()
    F['lowx'] = pd.Series(l).shift(1).rolling(10).min().to_numpy()
    zones = []   # [oluştuğu mum, alt, üst, dokunuldu, impuls tepesi]
    for t in range(3, n):
        # yeni yükseliş FVG'si: t mumunun en düşüğü > t-2 mumunun en yükseği; ortadaki mum güçlü yeşil (impuls)
        if l[t] > h[t - 2] and c[t - 1] > o[t - 1] and np.isfinite(atr[t - 1]) and (c[t - 1] - o[t - 1]) >= 1.0 * atr[t - 1]:
            zones.append([t, h[t - 2], l[t], False, h[t]])
        # bölgeleri güncelle: süre dolanlar ve altında kapanış olanlar düşer
        live = []
        for z in zones:
            if t - z[0] > MAX_AGE or c[t] < z[1]: continue
            z[4] = max(z[4], h[t]); live.append(z)
        zones = live
        if t < start or not (turn[t] >= S.MIN_TURNOVER) or not np.isfinite(atr[t]): continue
        up = c[t] > s200[t] and s50[t] > s200[t]
        # ilk dokunuş: FVG oluştuktan en az 2 mum sonra, düşük üst sınıra iniyor
        for z in sorted(zones, key=lambda z: -z[0]):
            if z[3] or t < z[0] + 2 or l[t] > z[2]: continue
            z[3] = True
            bot, top = z[1], z[2]
            size = (top - bot) / atr[t]
            fvg_over = any(g[0] > top for g in MS.unfilled_bearish_fvgs(F, t))
            room = (z[4] - top)          # dokunuştan önceki impuls tepesine mesafe
            for ek in ('A', 'B', 'C'):
                if ek == 'A':      # dokunuş günü yeşil ve bölgenin üstünde ya da içinde kapanış → kapanışta gir
                    if not (c[t] > o[t] and c[t] >= bot): continue
                    te, entry, chk = t, c[t], False
                elif ek == 'B':    # limit emir bölgenin üst sınırında; açılış üstündeyse üst sınırdan dolar
                    if not (o[t] > top): continue
                    te, entry, chk = t, top, True
                else:              # teyit: dokunuştan sonraki 3 mum içinde kapanış önceki mumun tepesini aşar (bölge bozulmadan)
                    te = next((k for k in range(t, min(n, t + 4)) if c[k] > h[k - 1] and l[k] >= bot * 0.97 and c[k] >= bot), None)
                    if te is None or not (turn[te] >= S.MIN_TURNOVER): continue
                    entry, chk = c[te], False
                for sk in ('alt', 'alt-0.5ATR'):
                    stop = bot * 0.999 if sk == 'alt' else bot - 0.5 * atr[te]
                    rp = (entry - stop) / entry
                    if not (S.RISK_MIN <= rp <= S.RISK_MAX): continue
                    res = {}
                    for e in EXITS:
                        r = sim(F, te, entry, stop, e, chk)
                        res[e] = None if r['status'] == 'open' else (r['r'], r['pct'], r['exit_t'], r['status'])
                    rows.append(dict(sym=sym, tier=tier, t=te, d0=F['idx'][te], y=F['idx'][te].year, ek=ek, sk=sk, rp=rp,
                                     up=up, G=not fvg_over, size=size, room=room / (entry - stop), res=res, idx=F['idx']))
    # rastgele kıyas: yükseliş trendinde rastgele günler, stop mesafesi 1 ATR (aynı çıkışlar)
pickle.dump(rows, open('fvg_rows.pkl', 'wb'))
print('sinyal sayısı', len(rows))
