import sys; sys.path.insert(0,'scripts')
import fetch_data as F, yfinance as yf
for t in ['TUPRS','EREGL','ASELS']:
    df=yf.download(t+'.IS',period='5y',auto_adjust=False,actions=True,progress=False,multi_level_index=False).dropna(subset=['Close'])
    ay=F.avg_price_yields(df); m=F.div_metrics(df)
    d=df['Dividends'];d=d[d>0]
    print('==',t,'son fiyat',round(df.Close.iloc[-1],2))
    for k,v in d.items(): print('  ',k.date(),round(v,4),'o gün',round(v/df.Close.shift(1)[k],4),'ort',None if ay[k] is None else round(ay[k],4))
    print('  ',{k:(round(m[k],4) if m[k] is not None else None) for k in ['divYield','divYieldPrev','divYieldAvg','divYieldAvgPrev','lastDivYieldAvg']})
