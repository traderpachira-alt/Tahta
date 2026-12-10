import sys, pickle, numpy as np, pandas as pd
sys.path.insert(0, 'scripts'); import signals as S
import ch_rep
d = pickle.load(open('ch_data.pkl', 'rb'))
starts = sorted(g.index[0] for g in d['h4'].values()); print('4S veri başlangıcı (medyan):', starts[len(starts)//2].date())
CUT = pd.Timestamp('2025-01-01')
def run(file, k, f, e, tset, cut=None):
    X = pickle.load(open(file, 'rb')); T = X['trades']
    if cut is not None: T = {kk: [x for x in v if pd.Timestamp(x['d0']) >= cut] for kk, v in T.items()}
    ch_rep.T, ch_rep.RND = T, X['rnd']
    s = ch_rep.summary(k, f, e, tset)
    return s
rows = [('Günlük D20 (tüm 4 yıl)', 'ch_res_1D.pkl', 'D20', None),
        ('Günlük D20 (2025+)', 'ch_res_1D.pkl', 'D20', CUT),
        ('4S, 20 mum (=10 gün), çıkış 10 mum (2025+)', 'ch_res_4H.pkl', 'D20', CUT),
        ('4S, 40 mum (=20 gün), çıkış 20 mum (2025+)', 'ch_res_4Heq.pkl', 'D40', CUT),
        ('4S, 110 mum (=55 gün), çıkış 20 mum (2025+)', 'ch_res_4Heq.pkl', 'D110', CUT)]
for tset in ['BIST TÜM', 'BIST 100']:
    print('\n==', tset, '· T+H+G, kanal çıkışı ==')
    for lab, fl, k, cut in rows:
        s = run(fl, k, 'THG', 'chan', tset, cut)
        if s: print(f"{lab:46} n={s['n']:5} kâr%{s['win']*100:3.0f} ort{s['avg']:+.2f} rnd{s['rnd']:+.2f} fark{s['avg']-s['rnd']:+.2f} pf{s['pf']:.2f}  " + ' '.join(f"{y}:{v:+.2f}" for y, v in s['years'].items()))
# maliyetin R içindeki payı: ortalama stop mesafesi
for lab, fl, k in [('günlük D20', 'ch_res_1D.pkl', 'D20'), ('4S D40', 'ch_res_4Heq.pkl', 'D40')]:
    T = pickle.load(open(fl, 'rb'))['trades'][k]; rp = np.median([x['rp'] for x in T])
    print(f'{lab}: medyan stop mesafesi %{rp*100:.1f} → %0,2 maliyet = {0.002/rp:.2f}R')
