import sys, pickle, numpy as np, pandas as pd
sys.path.insert(0, 'scripts'); import signals as S
TF = sys.argv[1] if len(sys.argv) > 1 else '1D'
X = pickle.load(open(f'ch_res_{TF}.pkl', 'rb')); T, RND = X['trades'], X['rnd']
FILTS = ['', 'T', 'V', 'H', 'G', 'R', 'TV', 'TH', 'TVH', 'TVHG', 'THG', 'TVHGR', 'THR']
def select(lst, filt, e, tiers):
    rows = [x for x in lst if x['tier'] in tiers and all(x['flags'][f] for f in filt) and x['res'][e] is not None]
    rows.sort(key=lambda x: (x['sym'], x['t'])); out = []; busy = {}
    for x in rows:   # aynı hissede önceki işlem kapanmadan yeni işlem yok
        if x['t'] <= busy.get(x['sym'], -1): continue
        busy[x['sym']] = x['res'][e]['x']; out.append(x)
    return out
def summary(k, filt, e, tset):
    tiers = S.TIER_SETS[tset]; sel = select(T[k], filt, e, tiers)
    if len(sel) < 20: return None
    rs = np.array([x['res'][e]['r'] for x in sel])
    acc = S.account([{'d0': x['d0'], 'd1': x['idx'][x['res'][e]['x']], 'pct': x['res'][e]['pct'], 'rp': x['rp'], 'sym': x['sym']} for x in sel])
    rr = [r for (tr, up, r) in RND[k][e] if tr in tiers and (up or 'T' not in filt)]
    by = {}
    for x in sel: by.setdefault(x['y'], []).append(x['res'][e]['r'])
    return dict(n=len(rs), win=(rs > 0).mean(), avg=rs.mean(), rnd=np.mean(rr) if rr else np.nan, pf=rs[rs > 0].sum() / -rs[rs < 0].sum(),
                cagr=acc['cagr'], mdd=acc['mdd'], years={y: np.mean(v) for y, v in sorted(by.items())})
if __name__ == '__main__':
    for tset in ['BIST TÜM', 'BIST 100']:
        print(f'\n===== {TF} · {tset} =====')
        for k in T:
            for e in ['trail', '3', '5', 'chan']:
                rows = []
                for f in FILTS:
                    s = summary(k, f, e, tset)
                    if s: rows.append((f or '-', s))
                best = sorted(rows, key=lambda r: -r[1]['avg'])[:4]
                base = dict(rows).get('-')
                line = f"{k:5} {e:5} | filtresiz: " + (f"n={base['n']:4} kâr%{base['win']*100:3.0f} ort{base['avg']:+.2f} rnd{base['rnd']:+.2f} hesap{base['cagr']*100:+5.1f}%/-{base['mdd']*100:.0f}%" if base else '—')
                print(line)
                for f, s in best:
                    print(f"        {f:6} n={s['n']:4} kâr%{s['win']*100:3.0f} ort{s['avg']:+.2f} rnd{s['rnd']:+.2f} pf{s['pf']:.2f} hesap{s['cagr']*100:+5.1f}%/-{s['mdd']*100:.0f}%  yıllar " + ' '.join(f"{y}:{v:+.2f}" for y, v in s['years'].items()))
