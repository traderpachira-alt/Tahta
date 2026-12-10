import sys, pickle, numpy as np
sys.path.insert(0, 'scripts'); import signals as S
from ch_rep import select
import ch_rep
def show(TF, combos):
    X = pickle.load(open(f'ch_res_{TF}.pkl', 'rb')); ch_rep.T, ch_rep.RND = X['trades'], X['rnd']
    for tset in ['BIST TÜM', 'BIST 100', 'BIST 30']:
        print(f'\n== {TF} · {tset} ==   (ort = işlem başına R; fark = ort − rastgele)')
        for k, f, e in combos:
            s = ch_rep.summary(k, f, e, tset)
            if not s: print(f'{k} {f} {e}: az işlem'); continue
            print(f"{k:4} {f or '-':5} {e:5} n={s['n']:4} kâr%{s['win']*100:3.0f} ort{s['avg']:+.2f} rnd{s['rnd']:+.2f} fark{s['avg']-s['rnd']:+.2f} pf{s['pf']:.2f} hesap{s['cagr']*100:+5.1f}%/-{s['mdd']*100:.0f}%  " + ' '.join(f"{y}:{v:+.2f}" for y, v in s['years'].items()))
combos = [('D20', '', 'chan'), ('D20', 'T', 'chan'), ('D20', 'TH', 'chan'), ('D20', 'THG', 'chan'), ('D20', 'THR', 'chan'), ('D20', 'TVHG', 'chan'),
          ('D20', 'THG', 'trail'), ('D20', 'THG', '5'),
          ('D55', '', 'chan'), ('D55', 'T', 'chan'), ('D55', 'THG', 'chan'), ('D55', 'THR', 'chan'), ('D55', 'THG', 'trail'),
          ('K15', 'THG', 'chan'), ('BBS', 'THG', 'chan')]
show(sys.argv[1], combos)
# rastgele (yükseliş trendinde) yıllara göre, D20 kanal çıkışı
X = pickle.load(open(f'ch_res_{sys.argv[1]}.pkl', 'rb'))
