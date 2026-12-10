"""Kanal kırılımı araştırması: Donchian ve sıkışma (kutu / Bollinger) kırılımları. Motor (signals.py) yalnızca okunur."""
import sys, pickle, zlib, itertools, warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
sys.path.insert(0, 'scripts')
import signals as S
from strategies import morningstar as MS

D = pickle.load(open('ch_data.pkl', 'rb'))
TIER = D['tier']
TF = sys.argv[1] if len(sys.argv) > 1 else '1D'
DATA = D['prices'] if TF == '1D' else D['h4']
BPD = 1 if TF == '1D' else 2
HOLD = 60 * BPD
YEARS = 4
xu = D['prices']['XU100']['Close']; xu.index = xu.index.tz_localize(None) if xu.index.tz is not None else xu.index
REG = (xu > xu.rolling(50).mean())
REG_PREV = REG.shift(1)
EXITS = ['trail', '3', '5', 'chan']

def roll_max(a, n):  # önceki n mumun en yükseği (t hariç): out[t] = max(a[t-n:t])
    return pd.Series(a).shift(1).rolling(n).max().to_numpy()
def roll_min(a, n):
    return pd.Series(a).shift(1).rolling(n).min().to_numpy()

def sim_chan(F, t, entry, stop, hold, X=10):
    """Kanal çıkışı: başlangıç stopu + kapanış son X mumun en düşüğünün altına inince kapanıştan çık."""
    n = len(F['c']); risk = entry - stop; cost_r = S.COST * entry / risk
    lowX = F['lowX']
    for i in range(t + 1, min(n, t + 1 + hold)):
        if F['l'][i] <= stop:
            px = min(stop, F['o'][i])
            return {'status': 'stop', 'r': (px - entry) / risk - cost_r, 'pct': px / entry - 1 - S.COST, 'exit_t': i}
        if i > t + 1 and F['c'][i] < lowX[i]:
            px = F['c'][i]
            return {'status': 'chan', 'r': (px - entry) / risk - cost_r, 'pct': px / entry - 1 - S.COST, 'exit_t': i}
    if n - 1 < t + hold:
        return {'status': 'open'}
    px = F['c'][t + hold]
    return {'status': 'time', 'r': (px - entry) / risk - cost_r, 'pct': px / entry - 1 - S.COST, 'exit_t': t + hold}

def run_exit(F, t, entry, stop, ex):
    if ex == 'chan':
        return sim_chan(F, t, entry, stop, HOLD)
    return S.simulate(F, t, entry, stop, ex, HOLD, (1.0, 1.0))

CONFIGS = {'D40': dict(kind='don', N=40), 'D110': dict(kind='don', N=110)}
_OLD = {
    'D20':   dict(kind='don', N=20),
    'D55':   dict(kind='don', N=55),
    'K15':   dict(kind='box', N=15, W=4.0, stop='low'),   # 15 mumluk kutu, genişlik ≤ 4 ATR, stop kutu dibi
    'K15m':  dict(kind='box', N=15, W=4.0, stop='mid'),   # aynı, stop kutu ortası
    'K25':   dict(kind='box', N=25, W=5.0, stop='low'),
    'BBS':   dict(kind='bbs', N=20),                      # Bollinger sıkışması (genişlik son 120 mumun en dar %15'i) + üst bant kırılımı
}

def signals_for(F, cfg):
    o, h, l, c, atr = F['o'], F['h'], F['l'], F['c'], F['atr']
    n = len(c); N = cfg['N']; out = []
    if cfg['kind'] == 'don':
        top = roll_max(h, N)
        brk = (c > top) & (np.roll(c, 1) <= np.roll(top, 1))
        for t in np.where(brk)[0]:
            if t < max(N + 2, 60): continue
            out.append((t, c[t], c[t] - 2 * atr[t], top[t], None))
    elif cfg['kind'] == 'box':
        top, bot = roll_max(h, N), roll_min(l, N)
        width = (top - bot) / np.roll(atr, 1)
        brk = (c > top) & (c > o) & (width <= cfg['W']) & (np.roll(c, 1) <= np.roll(top, 1))
        for t in np.where(brk)[0]:
            if t < 60: continue
            st = bot[t] if cfg['stop'] == 'low' else (top[t] + bot[t]) / 2
            out.append((t, c[t], st * (1 - 0.001), top[t], bot[t]))
    else:  # Bollinger sıkışması
        s = pd.Series(c); mid = s.rolling(20).mean(); sd = s.rolling(20).std()
        up = (mid + 2 * sd).to_numpy(); bw = (4 * sd / mid).to_numpy()
        thr = pd.Series(bw).rolling(120).quantile(0.15).to_numpy()
        sq = pd.Series(bw <= thr).shift(1).rolling(5).max().to_numpy() == 1   # son 5 mumda sıkışma vardı
        brk = sq & (c > up) & (c > o) & (np.roll(c, 1) <= np.roll(up, 1))
        lo10 = roll_min(l, 10)
        for t in np.where(brk)[0]:
            if t < 140: continue
            out.append((t, c[t], lo10[t] * (1 - 0.001), up[t], None))
    return out

def baseline_stop(F, cfg, t):
    if cfg['kind'] == 'don': return F['c'][t] - 2 * F['atr'][t]
    if cfg['kind'] == 'bbs': return F['l'][t - 10:t].min() * 0.999
    lo = F['l'][t - cfg['N']:t].min(); hi = F['h'][t - cfg['N']:t].max()
    return (lo if cfg['stop'] == 'low' else (lo + hi) / 2) * 0.999

trades = {k: [] for k in CONFIGS}   # her kırılım, tüm çıkışlarla; filtre bayraklarıyla
rnd = {k: {e: [] for e in EXITS} for k in CONFIGS}
for sym, df in DATA.items():
    tier = TIER.get(sym)
    if tier not in ('30', '50', '100', 'TÜM'): continue
    F = S.frame(df)
    if F is None or len(F['c']) < 200: continue
    n = len(F['c']); c, h, v = F['c'], F['h'], F['v']
    start = max(60, n - YEARS * 252 * BPD)
    F['lowX'] = roll_min(F['l'], 20)
    sma200 = pd.Series(c).rolling(200 * BPD).mean().to_numpy(); sma50 = pd.Series(c).rolling(50 * BPD).mean().to_numpy()
    vavg = pd.Series(v).shift(1).rolling(20).mean().to_numpy()
    peak = pd.Series(h).shift(1).rolling(250 * BPD).max().to_numpy()
    idx = F['idx']; days = pd.DatetimeIndex(idx).normalize()
    reg = (REG_PREV if TF == '4H' else REG).reindex(days).to_numpy()
    for k, cfg in CONFIGS.items():
        for (t, entry, stop, top, bot) in signals_for(F, cfg):
            if t < start or not (F['turn'][t] >= S.MIN_TURNOVER): continue
            rp = (entry - stop) / entry
            if not (S.RISK_MIN <= rp <= S.RISK_MAX): continue
            R = entry - stop
            # Yakın direnç (vekil): son 1 yılın tepesi girişin 0–2R üstündeyse direnç var
            res_near = peak[t] > entry and peak[t] < entry + 2 * R
            fvg_over = any(g[0] > entry for g in MS.unfilled_bearish_fvgs(F, t))
            flags = {'T': bool(c[t] > sma200[t] and sma50[t] > sma200[t]), 'V': bool(vavg[t] > 0 and v[t] / vavg[t] >= 1.5),
                     'H': not res_near, 'G': not fvg_over, 'R': bool(reg[t] == True)}
            res = {}
            for e in EXITS:
                r = run_exit(F, t, entry, stop, e)
                if r['status'] == 'open': res[e] = None; continue
                res[e] = {'r': r['r'], 'pct': r['pct'], 'st': r['status'], 'x': r['exit_t']}
            trades[k].append({'sym': sym, 'tier': tier, 't': t, 'd0': idx[t], 'y': idx[t].year, 'rp': rp, 'flags': flags,
                              'res': res, 'idx': idx})
        # rastgele kıyas
        cand = [t for t in range(max(start, 200), n - 1) if F['turn'][t] >= S.MIN_TURNOVER]
        if cand:
            rng = np.random.default_rng(zlib.crc32((sym + k).encode()))
            for t in rng.choice(cand, size=min(40, len(cand)), replace=False):
                entry = c[t]; stop = baseline_stop(F, cfg, t)
                if not (S.RISK_MIN <= (entry - stop) / entry <= S.RISK_MAX): continue
                up = bool(c[t] > sma200[t] and sma50[t] > sma200[t])
                for e in EXITS:
                    r = run_exit(F, t, entry, stop, e)
                    if r['status'] != 'open': rnd[k][e].append((tier, up, r['r']))
pickle.dump({'trades': trades, 'rnd': rnd}, open(f'ch_res_{TF}eq.pkl', 'wb'))
print('tamam', TF, {k: len(v) for k, v in trades.items()})
