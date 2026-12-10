exec(open('rs_rot2.py').read().split('# kıyaslar')[0])
mem = [t for t in C.columns if TIER.get(t) in ('30', '50', '100', 'TÜM')]
Cm = C[mem]
above50 = (Cm > Cm.rolling(50).mean()).where(Cm.rolling(50).mean().notna())
above200 = (Cm > Cm.rolling(200).mean()).where(Cm.rolling(200).mean().notna())
B50 = above50.mean(axis=1); B200 = above200.mean(axis=1)
b30 = [t for t in C.columns if TIER.get(t) == '30']
EW30 = (1 + R1[b30].mean(axis=1)).cumprod()
ok_from = C.index[260]
print(f"Veri: {C.index[0].date()} – {C.index[-1].date()} · test {ok_from.date()} sonrası · SMA50 üstündeki hisse oranı: medyan %{B50[ok_from:].median()*100:.0f}, en düşük %{B50[ok_from:].min()*100:.0f}")
def events(series, thr, turn):
    s = series[ok_from:]; ev = []; i = 0; idx = s.index
    while i < len(s) - 1:
        hit = s.iloc[i] < thr if not turn else (s.iloc[i - 1] < thr and s.iloc[i] > s.iloc[i - 1]) if i > 0 else False
        if hit:
            ev.append(idx[i]); i += 20         # aynı dip için tekrar sinyal verme (en az 20 gün ara)
        i += 1
    return ev
def fwd(px, d, n):
    j = px.index.get_loc(d)
    return px.iloc[j + n] / px.iloc[j] - 1 if j + n < len(px) else np.nan
base = {n: (pd.Series([fwd(XU, d, n) for d in XU[ok_from:].index[:-n]]).mean()) for n in (10, 20, 40)}
print('Rastgele gün (BIST 100): ' + ' · '.join(f"{n} gün %{base[n]*100:+.1f}" for n in (10, 20, 40)))
for name, ser in [('SMA50 üstü oranı', B50), ('SMA200 üstü oranı', B200)]:
    for thr in (0.10, 0.15, 0.20, 0.25):
        for turn in (False, True):
            ev = events(ser, thr, turn)
            if not ev: continue
            rs = {n: [fwd(XU, d, n) for d in ev] for n in (10, 20, 40)}
            r30 = [fwd(EW30, d, 20) for d in ev]
            lab = f"{name} < %{thr*100:.0f}{' ve dönüş' if turn else ''}"
            print(f"  {lab:34} {len(ev):2} sinyal · BIST100 10g %{np.nanmean(rs[10])*100:+.1f} 20g %{np.nanmean(rs[20])*100:+.1f} 40g %{np.nanmean(rs[40])*100:+.1f} "
                  f"(20g kazanan %{np.nanmean(np.array(rs[20]) > 0)*100:.0f}) · BIST30 eşit 20g %{np.nanmean(r30)*100:+.1f} | tarihler: {', '.join(d.strftime('%m.%y') for d in ev)}")
