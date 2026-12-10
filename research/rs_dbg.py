exec(open('rs_rot2.py').read().split('# kıyaslar')[0])
Craw = pd.DataFrame({k: nz(v['Close']) for k, v in P.items() if k != 'XU100'}).sort_index()
mem = [t for t in C.columns if TIER.get(t) in ('30','50','100','TÜM')]
for i, d in enumerate(reb):
    if d.year < 2025 or d < pd.Timestamp('2025-09-01'): continue
    t0 = C.index.get_loc(d) - 1; end = C.index.get_loc(reb[i+1]) - 1 if i + 1 < len(reb) else len(C) - 1
    mom = (C.iloc[t0-21] / C.iloc[t0-252] - 1)[mem].dropna(); mom = mom[TURN.iloc[t0][mom.index] >= 20e6]
    pick = list(mom.sort_values(ascending=False).index[:5])
    r = (Craw.iloc[end][pick] / Craw.iloc[t0][pick] - 1)
    print(d.date(), ' '.join(f"{t}({mom[t]:+.0%}→{r[t]:+.0%})" for t in pick))
