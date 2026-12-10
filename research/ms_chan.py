import sys, pickle, types, warnings; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
sys.path.insert(0, 'scripts')
import signals as S
from strategies import morningstar as MS
D = pickle.load(open('ch_data.pkl', 'rb')); TIER = D['tier']
prices = {k: v for k, v in D['prices'].items() if k != 'XU100'}

def make_sim(nx, trail_too=False):
    def simulate(F, t, entry, stop, mode, hold):
        key = f'_lx{nx}'
        if key not in F: F[key] = pd.Series(F['l']).shift(1).rolling(nx).min().to_numpy()
        lowx = F[key]; n = len(F['c']); risk = entry - stop; cost_r = S.COST * entry / risk
        cur, hi, armed = stop, entry, False
        res = lambda st, px, i: {'status': st, 'r': (px - entry) / risk - cost_r, 'pct': px / entry - 1 - S.COST, 'exit_t': i, 'exit': px}
        for i in range(t + 1, min(n, t + 1 + hold)):
            if F['l'][i] <= cur:
                return res('trail' if armed and cur > stop else 'stop', min(cur, F['o'][i]) if i > t + 1 else cur, i)
            if i > t + 1 and F['c'][i] < lowx[i]:
                return res('chan', F['c'][i], i)
            hi = max(hi, F['h'][i])
            if trail_too:   # ek olarak +1R sonrası 1R takip stopu
                if hi >= entry + risk: armed = True
                if armed: cur = max(cur, hi - risk)
        if n - 1 < t + hold: return {'status': 'open', 'r': (F['c'][-1] - entry) / risk, 'pct': F['c'][-1] / entry - 1, 'stop_now': cur, 'armed': armed}
        return res('time', F['c'][t + hold], t + hold)
    return simulate

V = {'trail': 'Takip eden stop (bugün)', '3': 'Sabit 3R', 'c10': 'Stop + kanal 10', 'c5': 'Stop + kanal 5', 'c20': 'Stop + kanal 20', 'c10t': 'Stop + kanal 10 + takip stopu'}
sims = {'c10': make_sim(10), 'c5': make_sim(5), 'c20': make_sim(20), 'c10t': make_sim(10, True)}
def strat_for(scale):
    m = types.SimpleNamespace(**{k: getattr(MS, k) for k in dir(MS) if not k.startswith('__')})
    m.VARIANTS = V; m.DEFAULT_V = 'trail'; m.CUSTOM_EXITS = tuple(sims)
    m.simulate = lambda F, t, e, s, mode, hold: sims[mode](F, t, e, s, mode, hold)
    m.ACCOUNT_RISK = 0.01
    return m
for tf, data, scale in [('1D', prices, 1), ('4H', D['h4'], 2)]:
    if tf == '4H':   # 4S'de kanal uzunluklarını gün eşdeğerine çevir
        sims.update({'c10': make_sim(20), 'c5': make_sim(10), 'c20': make_sim(40), 'c10t': make_sim(20, True)})
    R = S.run(data, TIER, strat_for(scale), tf=tf)
    print(f'\n===== Morning star · {tf} ' + ('(kanal uzunlukları gün cinsinden: 4S mum sayısı x2)' if tf == '4H' else ''))
    for tier in ['BIST 30', 'BIST 100', 'BIST TÜM']:
        print(f'  {tier}')
        for v, lab in V.items():
            s = R['stats'][tier][v]; a = R['accounts'][tier][v]
            ys = ' '.join(f"{y}:{d['avgR']:+.2f}" for y, d in s['byYear'].items())
            print(f"    {lab:30} n={s['n']:4} kâr%{s['win']*100:3.0f} ort{s['avgR']:+.2f} rnd{s['randR']:+.2f} fark{s['avgR']-s['randR']:+.2f} pf{s['pf']} süre{s['bars']:5.1f} | 100k→{a['final']:>9,} ₺ yıllık{a['cagr']*100:+6.1f}% düşüş-{a['mdd']*100:.0f}% | {ys}")
