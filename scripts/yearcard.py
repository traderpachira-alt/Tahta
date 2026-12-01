"""Bu yılın sinyal karnesi (anasayfa): her strateji için yılbaşından bu yana oluşan sinyaller ve 1 Ocak'ta 100.000 ₺ ile
başlayan ayrı bir hesap; aylara göre kırılım.

Hesap motorun hesap simülasyonuyla aynı kurallarla yürür (signals.account): her işlemde güncel bakiyenin strateji risk oranı
kadarı riske edilir; "nakitle sınırlı" hesapta pozisyon boştaki nakdi aşarsa sinyal kaçar, "sınırsız" hesapta bütün sinyallere
girilir. Açık pozisyonlar bugünkü değerinde (son kapanış, maliyet düşülerek) bakiyeye eklenir. Aylık getiri ay sonu bakiyesine
göredir: ay sonunda açık olan pozisyonlar o ayın son kapanış fiyatıyla değerlenir (fiyat yoksa maliyetle).
"""
from __future__ import annotations

import pandas as pd

CAPITAL = 100_000
COST = 0.002
END = "9999"


def _key(d) -> str:
    """Günlük girişler kapanışta (18:00); 4 saatlik mumlar kendi saatinde. Sıralama ve ay ayrımı için metin anahtarı."""
    if isinstance(d, str):
        return d if " " in d else d + " 18:00"
    d = pd.Timestamp(d)
    return d.strftime("%Y-%m-%d %H:%M") if (d.hour or d.minute) else d.strftime("%Y-%m-%d") + " 18:00"


def _trades(history: list[dict], active: list[dict], year: int) -> list[dict]:
    y = str(year)
    out = [{"t": x.get("sym", ""), "d0": _key(x["d0"]), "d1": _key(x["d1"]), "pct": float(x["pct"]), "rp": float(x["rp"]),
            "r": float(x["r"]), "e": float(x.get("e") or 0), "open": False} for x in history if _key(x["d0"])[:4] == y]
    for a in active:
        if _key(a["d"])[:4] != y or not a.get("e") or a.get("s0") is None or not a.get("c"):
            continue
        out.append({"t": a["t"], "d0": _key(a["d"]), "d1": END, "pct": a["c"] / a["e"] - 1 - COST, "rp": (a["e"] - a["s0"]) / a["e"],
                    "r": float(a.get("r") or 0.0), "e": float(a["e"]), "open": True})
    return out


def _sim(tr: list[dict], risk: float, limited: bool, months: list[str], mclose=None) -> dict:
    """mclose(sym, "YYYY-MM") → o ayın son kapanışı (ay sonunda açık pozisyonları değerlemek için) ya da None."""
    T = sorted(tr, key=lambda x: (x["d0"], x["t"]))
    days = sorted({x["d0"] for x in T} | {x["d1"] for x in T if x["d1"] != END})
    by = {}
    for x in T:
        by.setdefault(x["d0"], []).append(x)
    bal, op, taken, missed, peak, mdd = float(CAPITAL), [], 0, 0, float(CAPITAL), 0.0
    eq, mi = {}, 0

    def close_until(d):
        nonlocal bal
        for p in [p for p in op if p["d1"] <= d]:
            bal += p["pos"] * p["pct"]
            op.remove(p)

    def snap(m):
        mtm = 0.0
        for p in op:
            c = mclose(p["t"], m) if mclose else None
            mtm += p["pos"] * (c / p["e"] - 1) if c and p["e"] else 0.0
        eq[m] = bal + mtm

    for d in days:
        while mi < len(months) and months[mi] < d[:7]:     # bu güne gelmeden biten aylar: ay sonu bakiyesi
            snap(months[mi])
            mi += 1
        close_until(d)
        peak = max(peak, bal)
        mdd = max(mdd, 1 - bal / peak) if peak > 0 else 1.0
        for x in by.get(d, []):
            pos = max(bal, 0) * risk / max(x["rp"], 1e-6)
            used = sum(p["pos"] for p in op)
            if (limited and pos > bal - used) or pos <= 0:
                missed += 1
                continue
            op.append({"pos": pos, "pct": x["pct"], "d1": x["d1"], "t": x["t"], "e": x["e"]})
            taken += 1
    while mi < len(months) - 1:
        snap(months[mi])
        mi += 1
    final = bal + sum(p["pos"] * p["pct"] for p in op)
    if months:
        eq[months[-1]] = final
    mon = []
    prev = float(CAPITAL)
    for m in months:
        mon.append(round(eq[m] / prev - 1, 4) if prev > 0 else None)
        prev = eq[m]
    return {"final": round(final), "mdd": round(min(mdd, 1.0), 4), "taken": taken, "missed": missed, "mon": mon}


def month_closes(prices: dict[str, pd.DataFrame], syms, year: int):
    """{sym: {"YYYY-MM": o ayın son kapanışı}} — yalnızca istenen hisseler ve yıl."""
    out = {}
    for s in set(syms):
        df = prices.get(s)
        if df is None or not len(df):
            continue
        c = df["Close"].dropna()
        idx = pd.DatetimeIndex(c.index)
        c.index = idx.tz_localize(None) if idx.tz is not None else idx
        c = c[c.index.year == year]
        if len(c):
            out[s] = c.groupby(c.index.strftime("%Y-%m")).last().to_dict()
    return lambda sym, m: out.get(sym, {}).get(m)


def card(items: list[dict], idx: pd.DataFrame | None, pf: dict | None, today: pd.Timestamp,
         prices: dict[str, pd.DataFrame] | None = None) -> dict | None:
    """items: [{"id", "name", "tf", "risk", "history", "active"}] (motor çıktısı). pf: portföy stratejisi çıktısı (isteğe bağlı)."""
    year = int(today.year)
    months = [f"{year}-{m:02d}" for m in range(1, int(today.month) + 1)]
    rows = []
    trs = [_trades(it["history"], it["active"], year) for it in items]
    mclose = month_closes(prices, [x["t"] for tr in trs for x in tr], year) if prices else None
    for it, tr in zip(items, trs):
        cl = [x for x in tr if not x["open"]]
        lim, unl = _sim(tr, it["risk"], True, months, mclose), _sim(tr, it["risk"], False, months, mclose)
        mon = []
        for m in months:
            r = [x["r"] for x in tr if x["d0"][:7] == m]
            mon.append({"n": len(r), "sumR": round(sum(r), 1)})
        rows.append({"id": it["id"], "name": it["name"], "tf": it["tf"], "risk": it["risk"], "n": len(tr), "open": len(tr) - len(cl),
                     "win": sum(1 for x in cl if x["r"] > 0), "closed": len(cl),
                     "avgR": round(sum(x["r"] for x in cl) / len(cl), 3) if cl else None, "sumR": round(sum(x["r"] for x in cl), 1),
                     "lim": lim, "unl": unl, "mon": mon})
    out = {"year": year, "months": months, "capital": CAPITAL, "rows": rows, "asOf": today.strftime("%Y-%m-%d")}
    if idx is not None and len(idx):
        c = idx["Close"].dropna().copy()
        c.index = pd.DatetimeIndex(c.index).tz_localize(None) if getattr(c.index, "tz", None) is not None else pd.DatetimeIndex(c.index)
        base = c[c.index < pd.Timestamp(year, 1, 1)]
        if len(base):
            prev, mon = float(base.iloc[-1]), []
            start = prev
            for m in months:
                cm = c[c.index.strftime("%Y-%m") == m]
                if len(cm):
                    mon.append(round(float(cm.iloc[-1]) / prev - 1, 4))
                    prev = float(cm.iloc[-1])
                else:
                    mon.append(None)
            out["bench"] = {"name": "BIST 100 al-tut", "final": round(CAPITAL * prev / start), "mon": mon}
    if pf and pf.get("history"):
        by_m = {h["d"][:7]: h for h in pf["history"]}
        mon, eq = [], 1.0
        for m in months:
            h = by_m.get(m)
            if h is None:
                mon.append(None)
                continue
            r = float(h["r"]) if h.get("on") else 0.0
            mon.append(round(r, 4))
            eq *= 1 + r
        out["pf"] = {"id": pf.get("id"), "name": pf.get("name"), "final": round(CAPITAL * eq), "mon": mon}
    return out
