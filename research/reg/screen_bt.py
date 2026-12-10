"""Tarama geriye dönük testi (yalnızca araştırma): her ay sonu, o gün bilinebilecek mali tablolarla taramaya giren hisselerin
sonraki 3 ve 6 aylık getirisi, aynı gün verisi olan bütün hisselerin eşit ağırlıklı ortalamasıyla karşılaştırılır."""
import sys, json, pickle
import numpy as np, pandas as pd
sys.path.insert(0, "scripts")
import valuation as V, scores, dcf
SP = "research/_veri"
D = pickle.load(open(f"{SP}/reg/data.pkl", "rb")); P, TIER = D["prices"], D["tier"]
cache = json.loads(open(f"{SP}/arsivfin/isyatirim.json", encoding="utf-8").read())
FIN = cache["fin"]; SUMM = (cache.get("summary") or {}).get("data") or {}
mk = dcf.market_inputs()
fx = mk["fx"].copy(); fx.index = pd.DatetimeIndex(fx.index).tz_localize(None) if fx.index.tz is not None else pd.DatetimeIndex(fx.index)
closes = pd.DataFrame({t: df["Close"] for t, df in P.items() if t != "XU100"})
closes.index = pd.DatetimeIndex(closes.index).tz_localize(None).normalize() if closes.index.tz is not None else pd.DatetimeIndex(closes.index).normalize()
closes = closes[~closes.index.duplicated()].sort_index()
turn = pd.DataFrame({t: (df["Close"] * df["Volume"]) for t, df in P.items() if t != "XU100"})
turn.index = closes.index[:len(turn)] if len(turn) == len(closes) else pd.DatetimeIndex(turn.index).tz_localize(None).normalize()
turn20 = turn.rolling(20).mean()
X = P["XU100"]["Close"]; X.index = pd.DatetimeIndex(X.index).tz_localize(None).normalize() if X.index.tz is not None else pd.DatetimeIndex(X.index).normalize()

def trunc(fin, d):
    """d gününde bilinebilecek dönemlerle sınırlı mali tablo."""
    keep = {k: v for k, v in fin["periods"].items() if V._end(*map(int, k.split("/"))) + pd.Timedelta(days=V.LAG.get(int(k.split("/")[1]), 75)) <= d}
    return {"group": fin.get("group"), "periods": keep}

def shares_of(t):
    s = SUMM.get(t) or {}
    return s["mcapMn"] * 1e6 / s["close"] if s.get("mcapMn") and s.get("close") else None

dates = [d for d in pd.date_range("2024-06-28", "2026-08-31", freq="BME")]
rows = []
_raw = f"{SP}/reg/screen_raw.pkl"
import os as _os
if _os.path.exists(_raw): FIN = {}
for t, f in FIN.items():
    if t not in closes or not f.get("periods"):
        continue
    sh = shares_of(t)
    if not sh: continue
    c = closes[t]
    for d in dates:
        dd = c.index[c.index.get_indexer([d], method="ffill")[0]]
        px = c.loc[dd]
        if not np.isfinite(px): continue
        ft = trunc(f, dd)
        if not ft["periods"]: continue
        r = {"t": t, "d": dd, "px": px, "sector": (SUMM.get(t) or {}).get("sector"), "fin": ft["group"]}
        F = scores.Fin(ft); y, m = F.latest
        net, eq = F.ttm(y, m, "net"), F.get(y, m, "eq")
        mc = sh * px
        r["pe"] = mc / net if net and net > 0 else None
        r["pb"] = mc / eq if eq and eq > 0 else None
        r["roe"] = net / eq if net is not None and eq and eq > 0 else None
        if ft["group"] == "XI_29":
            rev, op, dep = F.ttm(y, m, "rev"), F.ttm(y, m, "op"), F.ttm(y, m, "dep")
            ebitda = op + abs(dep) if op is not None and dep is not None else None
            ndb = (F.get(y, m, "debtS") or 0) + (F.get(y, m, "debtL") or 0) - (F.get(y, m, "cash") or 0) - (F.get(y, m, "fininv") or 0)
            r["evEbitda"] = (mc + ndb) / ebitda if ebitda and ebitda > 0 else None
            r["netMargin"] = net / rev if rev and rev > 0 and net is not None else None
        r.update(V.usd_growth(ft, fx[fx.index <= dd]))
        r["fScore"] = scores.piotroski(ft)["fScore"]
        # ters DCF (o günkü fiyat, kur ve o gün bilinen mali tablolarla; beta ve ABD faizi bugünkü — küçük yaklaşıklık)
        s_ = {"last": px, "mcap": mc, "beta": 1.0, "sector": r["sector"]}
        try:
            dc = dcf.inputs(t, s_, ft, {"rf": mk["rf"], "fx": fx[fx.index <= dd]})
            r["dcfImpliedG"] = dc.get("impliedG") if dc.get("ok") else None
        except Exception:
            r["dcfImpliedG"] = None
        # geçmiş bant dilimi (o güne kadarki günlük seri)
        h = V.ratio_history(c[c.index <= dd], ft, sh)
        b = V.bands(h) if h is not None else {}
        for k in V.KEYS: r[k + "P"] = b[k]["p"] if k in b else None
        tv = turn20[t].get(dd, np.nan) if t in turn20 else np.nan
        r["liq"] = bool(np.isfinite(tv) and tv >= 20e6)
        rows.append(r)
import os
RAW = f"{SP}/reg/screen_raw.pkl"
if rows:
    df = pd.DataFrame(rows); df.to_pickle(RAW)
else:
    df = pd.read_pickle(RAW)
print("gözlem:", len(df), "tarih:", df.d.nunique(), "hisse:", df.t.nunique())
# kesitsel: gerekçeli PD/DD ve değerleme skoru (her tarih ayrı)
out = []
for d, g in df.groupby("d"):
    st = g.to_dict("records")
    for s in st:
        s["finGroup"] = s["fin"]
        for k, v in list(s.items()):
            if isinstance(v, float) and not np.isfinite(v): s[k] = None
    V.justified_pb(st); V.val_scores(st)
    out += st
df = pd.DataFrame(out)
# ileri getiriler
def fwd(t, d, months):
    c = closes[t]; e = d + pd.DateOffset(months=months)
    i1 = c.index.get_indexer([e], method="ffill")[0]
    return c.iloc[i1] / c.loc[d] - 1 if i1 >= 0 and c.index[i1] > d else np.nan
for mth in (3, 6):
    df[f"f{mth}"] = [fwd(t, d, mth) for t, d in zip(df.t, df.d)]
df.to_pickle(f"{SP}/reg/screen_obs.pkl")
SCR = {
    "Ucuz (eski: F/K<8, PD/DD<1,5)": lambda x: (x.pe > 0) & (x.pe < 8) & (x.pb > 0) & (x.pb < 1.5),
    "Göreli ucuz (skor ≥ 70)": lambda x: x.valScore >= 70,
    "Göreli pahalı (skor < 30)": lambda x: x.valScore < 30,
    "Güçlü F-skoru (≥ 7)": lambda x: x.fScore >= 7,
    "Zayıf F-skoru (≤ 3)": lambda x: x.fScore <= 3,
    "Mütevazı fiyatlama (ima ≤ %2)": lambda x: x.dcfImpliedG <= 0.02,
    "Kârlı büyüme (eski, TL)": None,
    "Kârlı büyüme ($)": lambda x: (x.roe > 0.25) & (x.netMargin > 0.10) & (x.revGrowthUsd > 0),
    "Ucuz + kaliteli (skor ≥ 70, F ≥ 6)": lambda x: (x.valScore >= 70) & (x.fScore >= 6),
}
for liq in (False, True):
    sub = df[df.liq] if liq else df
    print(f"\n=== {'Yalnızca likit (20 mn ₺+)' if liq else 'Bütün hisseler'} · fazla getiri = tarama ort. − bütün hisselerin ort. (eşit ağırlık)")
    for name, f in SCR.items():
        if f is None: continue
        res = []
        for d, g in sub.groupby("d"):
            m = f(g).fillna(False).astype(bool)
            if m.sum() < 5: continue
            for mth in (3, 6):
                pass
            res.append((d, int(m.sum()), g.loc[m, "f3"].mean() - g.f3.mean(), g.loc[m, "f6"].mean() - g.f6.mean()))
        if not res: print(f"  {name}: yeterli örnek yok"); continue
        R = pd.DataFrame(res, columns=["d", "n", "x3", "x6"])
        R3 = R.dropna(subset=["x3"]); R6 = R.dropna(subset=["x6"])
        print(f"  {name:36} ort. {R.n.mean():5.0f} hisse · 3 ay: fazla {R3.x3.mean()*100:+5.1f}% (ayların %{(R3.x3>0).mean()*100:3.0f}'inde önde, {len(R3)} ay) · 6 ay: {R6.x6.mean()*100:+5.1f}% (%{(R6.x6>0).mean()*100:3.0f}, {len(R6)} ay)")
