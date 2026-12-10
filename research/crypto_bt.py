import numpy as np, pandas as pd, yfinance as yf, warnings; warnings.filterwarnings('ignore')
d=yf.download(['BTC-USD','ETH-USD'],start='2016-06-01',auto_adjust=False,progress=False,group_by='ticker')
C=pd.DataFrame({k:d[k+'-USD']['Close'] for k in ('BTC','ETH')}).dropna()
print('veri:',C.index[0].date(),'–',C.index[-1].date(),' son fiyat',C.iloc[-1].round(0).to_dict())
R=C.pct_change().fillna(0); COST=0.001; START=pd.Timestamp('2018-01-01'); SPLIT=pd.Timestamp('2023-01-01')
def sleeve(sig, k):  # sig: gün sonu sinyali (1 tut / 0 nakit) → ertesi gün uygulanır
    pos=sig.shift(1).fillna(0); trades=pos.diff().abs().fillna(0)
    return pos*R[k] - trades*COST, pos, trades
def port(sigs):
    rs=[]; tm=[]; tr=0
    for k in ('BTC','ETH'):
        r,p,t=sleeve(sigs[k], k); rs.append(r); tm.append(p); tr+=t[t.index>=START].sum()
    r=(rs[0]+rs[1])/2  # günlük yeniden dengelenen 50/50 (basitleştirme)
    return r[r.index>=START], ((tm[0]+tm[1])/2)[r.index>=START].mean(), tr
def st(r):
    eq=(1+r).cumprod(); yrs=(r.index[-1]-r.index[0]).days/365.25
    return eq.iloc[-1]**(1/yrs)-1, (1-eq/eq.cummax()).max(), r.mean()/r.std()*np.sqrt(365)
def show(name,sigs):
    r,tim,tr=port(sigs); out=f"{name:36s}"
    for lab,m in (('2018-22',r.index<SPLIT),('2023-26',r.index>=SPLIT)):
        c,dd,sh=st(r[m]); out+=f" | {lab}: yıllık %{c*100:+5.0f} düşüş %{dd*100:3.0f} Sharpe {sh:4.2f}"
    c,dd,sh=st(r); out+=f" | TÜMÜ: yıllık %{c*100:+5.0f} düşüş %{dd*100:3.0f} | piyasada %{tim*100:.0f}, işlem {int(tr)}"
    print(out); return r
hold={k:pd.Series(1,index=C.index) for k in C}
show('Al-tut (BTC+ETH 50/50)',hold)
for k in ('BTC','ETH'):
    r=R[k][R.index>=START]; c,dd,sh=st(r); c1,_,_=st(r[r.index<SPLIT]); c2,dd2,_=st(r[r.index>=SPLIT])
    print(f"   {k} tek başına al-tut: yıllık %{c*100:+.0f} (2018-22 %{c1*100:+.0f}, 2023-26 %{c2*100:+.0f}), en büyük düşüş %{dd*100:.0f}")
hi=C.rolling(365).max()
for dd_ in (0.10,0.20,0.30,0.40):
    show(f'52H: zirveye %{int(dd_*100)} yakınsa tut',{k:(C[k]>=(1-dd_)*hi[k]).astype(int) for k in C})
show('SMA200 üstündeyse tut',{k:(C[k]>C[k].rolling(200).mean()).astype(int) for k in C})
show('12 ay getirisi > 0 ise tut',{k:(C[k]>C[k].shift(365)).astype(int) for k in C})
# yıllara göre: en iyi aday ve al-tut
best=None
