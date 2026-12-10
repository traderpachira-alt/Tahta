"""1) Trend içi geri çekilme. Motor yalnızca okunur; strateji araştırma içinde tanımlı."""
import sys, pickle, types, warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
sys.path.insert(0, 'scripts')
import signals as S
from indicators import wilder_rsi
D = pickle.load(open('ch_data.pkl', 'rb')); TIER = D['tier']
prices = {k: v for k, v in D['prices'].items() if k != 'XU100'}
HOLD = 10

def prep(F):
    P = F.get('_pb')
    if P is None:
        c = pd.Series(F['c'])
        P = F['_pb'] = {'rsi2': wilder_rsi(F['c'], 2), 'sma5': c.rolling(5).mean().to_numpy(), 'sma50': c.rolling(50).mean().to_numpy(),
                        'sma200': c.rolling(200).mean().to_numpy()}
    return P
def up(F, t, P, strict):
    ok = F['c'][t] > P['sma200'][t]
    return bool(ok and (not strict or P['sma50'][t] > P['sma200'][t]))

def make(entry_kind, strict, stop_atr):
    def signal(F, t):
        if t < 200: return None
        P = prep(F); c = F['c']
        if not up(F, t, P, strict) or not np.isfinite(F['atr'][t]): return None
        if entry_kind == 'rsi10' and not P['rsi2'][t] < 10: return None
        if entry_kind == 'rsi5' and not P['rsi2'][t] < 5: return None
        if entry_kind == 'down3' and not (c[t] < c[t-1] < c[t-2] < c[t-3]): return None
        return {'entry': c[t], 'stop': c[t] - stop_atr * F['atr'][t]}
    def simulate(F, t, entry, stop, mode, hold):
        P = prep(F); n = len(F['c']); risk = entry - stop; cr = S.COST * entry / risk
        res = lambda st, px, i: {'status': st, 'r': (px - entry) / risk - cr, 'pct': px / entry - 1 - S.COST, 'exit_t': i, 'exit': px}
        for i in range(t + 1, min(n, t + 1 + HOLD)):
            if F['l'][i] <= stop: return res('stop', min(stop, F['o'][i]) if i > t + 1 else stop, i)
            if mode == 'sma5' and F['c'][i] > P['sma5'][i]: return res('sma5', F['c'][i], i)
            if mode == 'hh' and F['c'][i] > F['h'][i - 1]: return res('hh', F['c'][i], i)
            if mode == 'rsi70' and P['rsi2'][i] > 70: return res('rsi70', F['c'][i], i)
        if n - 1 < t + HOLD: return {'status': 'open', 'r': 0, 'pct': 0, 'stop_now': stop, 'armed': False}
        return res('time', F['c'][t + HOLD], t + HOLD)
    m = types.SimpleNamespace(ID='pb', TIMEFRAMES=('1D',), WARMUP=200, TRAIL=(1.0, 1.0), ACCOUNT_RISK=0.01,
        VARIANTS={'sma5': 'SMA5 üstü kapanış', 'hh': 'Önceki gün tepesi üstü kapanış', 'rsi70': 'RSI2 > 70', 'time': '10 gün tut'},
        DEFAULT_V='sma5', CUSTOM_EXITS=('sma5', 'hh', 'rsi70', 'time'), signal=signal, simulate=simulate,
        baseline_stop=lambda F, t: F['c'][t] - stop_atr * F['atr'][t],
        baseline_ok=lambda F, t: t >= 200 and up(F, t, prep(F), strict))
    return m
out = {}
for name, args in {'RSI2<10, fiyat>SMA200': ('rsi10', False, 2.0), 'RSI2<5, trend (SMA50>200)': ('rsi5', True, 2.0),
                   'RSI2<10, trend, stop 3 ATR': ('rsi10', True, 3.0), '3 gün düşüş, trend': ('down3', True, 2.0)}.items():
    R = S.run(prices, TIER, make(*args), tf='1D', recent_days=60)
    out[name] = R
    print(f'\n### {name}')
    for tier in ['BIST 30', 'BIST 100', 'BIST TÜM']:
        for v in ['sma5', 'hh', 'rsi70', 'time']:
            s = R['stats'][tier][v]; a = R['accounts'][tier][v]
            if not s.get('n'): continue
            ys = ' '.join(f"{y}:{d['avgR']:+.2f}" for y, d in s['byYear'].items())
            print(f"  {tier:9} {v:6} n={s['n']:4} kâr%{s['win']*100:3.0f} ort{s['avgR']:+.2f} rnd{s['randR']:+.2f} fark{s['avgR']-s['randR']:+.2f} pf{s['pf']} süre{s['bars']:4.1f} seri{s['streak']:3} | 100k→{a['final']:>9,} ₺ {a['cagr']*100:+5.1f}%/-{a['mdd']*100:.0f}% | {ys}")
pickle.dump({k: {'stats': v['stats'], 'accounts': v['accounts']} for k, v in out.items()}, open('pb_res.pkl', 'wb'))
