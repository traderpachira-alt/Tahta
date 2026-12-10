import pickle, numpy as np, pandas as pd, sys
sys.path.insert(0,'scripts'); import signals as S
prices=pickle.load(open('prices.pkl','rb'))
R={2022:[],2023:[],2024:[],2025:[],2026:[]}; allr=[]
for sym,df in prices.items():
    if sym=='XU100' or len(df)<300: continue
    o=df['Open'].to_numpy(float); c=df['Close'].to_numpy(float); v=df['Volume'].to_numpy(float)
    turn=pd.Series(c*v).rolling(20).mean().to_numpy(); n=len(o)
    for t in range(max(220,n-4*252),n-7):
        if turn[t]>=S.MIN_TURNOVER:
            r=o[t+6]/o[t+1]-1-0.002; allr.append(r); R[df.index[t].year].append(r)
a=np.array(allr); print(f"Rastgele giriş, 5 gün tut: ort %{a.mean()*100:+.2f}, kazanan %{(a>0).mean()*100:.0f}")
print({y:round(np.mean(v)*100,2) for y,v in R.items() if v})
