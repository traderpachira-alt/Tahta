"""Göreli güç rotasyonu: her ay başında en güçlü N hisseyi eşit ağırlıkla al, ay boyunca tut."""
import pickle, numpy as np, pandas as pd, warnings; warnings.filterwarnings('ignore')
D = pickle.load(open('ch_data.pkl', 'rb')); TIER = D['tier']; P = D['prices']
def nz(s): s = s.copy(); s.index = s.index.tz_localize(None) if s.index.tz is not None else s.index; return s
C = pd.DataFrame({k: nz(v['Close']) for k, v in P.items() if k != 'XU100'}).sort_index()
V = pd.DataFrame({k: nz(v['Volume']) for k, v in P.items() if k != 'XU100'}).reindex(C.index)
XU = nz(P['XU100']['Close']).reindex(C.index).ffill()
TURN = (C * V).rolling(20).mean()
R1 = C.pct_change()
# Veri temizliği: BIST günlük fiyat sınırı ~%10; %22'den büyük günlük hareketler düzeltilmemiş bölünme/bedelsiz ya da veri hatası
BAD = (R1.abs() > 0.22)
print('şüpheli günlük hareket:', int(BAD.sum().sum()), 'gün,', int((BAD.sum() > 0).sum()), 'hisse')
R1 = R1.mask(BAD, 0.0).fillna(0.0)
C = (1 + R1).cumprod().where(C.notna())     # temiz fiyat endeksi (seviyesi önemsiz; yalnızca getiri)
START = pd.Timestamp('2022-11-21')
months = pd.Series(C.index, index=C.index).groupby(C.index.to_period('M')).first()
reb = [d for d in months if d >= START]
COST = 0.002
def run(universe, look, skip, N, regime=False, minturn=20e6):
    mem = [t for t in C.columns if TIER.get(t) in universe]
    eq, curve, hold, turnover, rows = 1.0, [], [], [], []
    for i, d in enumerate(reb):
        t0 = C.index.get_loc(d) - 1                   # karar: önceki günün kapanışı
        end = C.index.get_loc(reb[i + 1]) - 1 if i + 1 < len(reb) else len(C) - 1
        mom = C.iloc[t0 - skip] / C.iloc[t0 - look] - 1
        ok = mom[mem].dropna()
        ok = ok[TURN.iloc[t0][ok.index] >= minturn]
        on = not regime or XU.iloc[t0] > XU.iloc[t0 - 200:t0 + 1].mean()
        pick = list(ok.sort_values(ascending=False).index[:N]) if on else []
        chg = len(set(pick) ^ set(hold)) / max(N, 1) / 2 if pick or hold else 0
        hold = pick; turnover.append(chg)
        seg = C.iloc[t0:end + 1][pick] if pick else None
        r = (seg.iloc[-1] / seg.iloc[0] - 1).mean() if pick else 0.0   # ay boyunca al-tut, eşit ağırlık
        # gün içi eğri (eşit ağırlıklı al-tut)
        if pick:
            path = (seg / seg.iloc[0]).mean(axis=1).values
        else:
            path = np.ones(end - t0 + 1)
        cost = chg * 2 * COST / 2 * 2 if pick or chg else 0
        eqs = eq * path * (1 - cost); curve += list(eqs[1:]); eq = eqs[-1]
        rows.append(dict(d=d, r=eqs[-1] / eqs[0] * (1 - 0) - 1, xu=XU.iloc[end] / XU.iloc[t0] - 1, n=len(pick)))
    curve = np.array(curve); yrs = (C.index[-1] - reb[0]).days / 365.25
    mdd = (1 - curve / np.maximum.accumulate(curve)).max()
    df = pd.DataFrame(rows)
    return dict(final=eq, cagr=eq ** (1 / yrs) - 1, mdd=mdd, beat=(df.r > df.xu).mean(), turn=np.mean(turnover),
                years=df.assign(y=df.d.dt.year).groupby('y').apply(lambda g: (np.prod(1 + g.r) - 1, np.prod(1 + g.xu) - 1)))
# kıyaslar
xu_c = XU[XU.index >= reb[0]]; yrs = (C.index[-1] - reb[0]).days / 365.25
print(f"BIST 100 al-tut: 100k → {100_000 * xu_c.iloc[-1] / xu_c.iloc[0]:,.0f} ₺, yıllık {(xu_c.iloc[-1] / xu_c.iloc[0]) ** (1 / yrs) - 1:+.1%}, düşüş -{(1 - xu_c / xu_c.cummax()).max():.0%}")
for uname, uni in [('BIST 100', ('30', '50', '100')), ('BIST TÜM', ('30', '50', '100', 'TÜM'))]:
    ew = run(uni, 1, 0, 9999)   # eşit ağırlıklı bütün evren (look=1 → sıralama anlamsız, N büyük)
    print(f"\n===== {uname} · eşit ağırlıklı bütün evren: 100k → {ew['final']*1e5:,.0f} ₺, yıllık {ew['cagr']:+.1%}, düşüş -{ew['mdd']:.0%}")
    for look, skip, lab in [(63, 0, '3 ay'), (126, 0, '6 ay'), (126, 21, '6 ay (son ay hariç)'), (252, 21, '12 ay (son ay hariç)')]:
        for N in (5, 10, 20):
            for reg in (False, True):
                s = run(uni, look, skip, N, reg)
                ys = ' '.join(f"{y}:{a:+.0%}/{b:+.0%}" for y, (a, b) in s['years'].items())
                print(f"  {lab:20} ilk {N:2}{' +rejim' if reg else '       '} → {s['final']*1e5:>9,.0f} ₺ yıllık {s['cagr']:+6.1%} düşüş -{s['mdd']:.0%} · ayların %{s['beat']*100:.0f}'inde endeksi geçti · aylık değişim %{s['turn']*100:.0f} | {ys}")
