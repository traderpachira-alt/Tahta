"""Strateji keşif düzeneği: kurgu = F -> [(t, stop, bilgi)], bölge = F -> bool dizisi (rastgele kıyas için).
Ölçüler: işlem sayısı, kârlı oranı, ort. R, aynı bölgede rastgele giriş ort. R, yıllar, kaçırılan rallileri yakalama, mevcut stratejilerle örtüşme."""
import sys, pickle, zlib
from multiprocessing import Pool
import numpy as np, pandas as pd

sys.path.insert(0, "scripts")
import signals as S
from strategies import donchian as DC

SP = "research/_veri"
D = pickle.load(open(f"{SP}/ch_data.pkl", "rb"))
PRICES, TIERS = D["prices"], D["tier"]
SYMS = [s for s in PRICES if TIERS.get(s) in ("30", "50", "100", "TÜM")]
EXITS = ["2", "3", "trail", "chan", "t20"]
YEARS = 4
_F = {}


def feats(sym):
    if sym in _F:
        return _F[sym]
    df = PRICES[sym].dropna(subset=["Close"])
    df = df[df["Volume"] > 0] if (df["Volume"] > 0).mean() > 0.5 else df
    F = S.frame(df)
    if F is None or len(F["c"]) < 260:
        _F[sym] = None
        return None
    c, h, l, o, v = F["c"], F["h"], F["l"], F["o"], F["v"]
    cs = pd.Series(c)
    F["s20"], F["s50"], F["s200"] = (cs.rolling(k).mean().to_numpy() for k in (20, 50, 200))
    F["hi250"] = pd.Series(h).rolling(250, min_periods=120).max().to_numpy()
    F["lo250"] = pd.Series(l).rolling(250, min_periods=120).min().to_numpy()
    F["v20"] = pd.Series(v).shift(1).rolling(20).mean().to_numpy()
    d = cs.diff(); up = d.clip(lower=0).ewm(alpha=1 / 14).mean(); dn = (-d.clip(upper=0)).ewm(alpha=1 / 14).mean()
    F["rsi"] = (100 - 100 / (1 + up / dn)).to_numpy()
    sd = cs.rolling(20).std().to_numpy()
    F["bbw"] = 4 * sd / F["s20"]
    F["bbw_rank"] = pd.Series(F["bbw"]).rolling(250, min_periods=120).rank(pct=True).to_numpy()
    rng = h - l
    F["clv"] = np.where(rng > 0, (c - l) / np.where(rng > 0, rng, 1), 0.5)   # kapanışın gün aralığındaki yeri (1 = tepede)
    F["body"] = np.where(rng > 0, np.abs(c - o) / np.where(rng > 0, rng, 1), 0)
    F["sym"] = sym
    F["tier"] = TIERS[sym]
    F["start"] = max(250, len(c) - YEARS * 252)
    # veri hatası: %22'den büyük günlük hareket içeren yerler
    r = np.r_[0, np.abs(np.diff(c) / c[:-1])]
    F["bad"] = pd.Series(r > 0.22).rolling(25, min_periods=1).max().shift(-20).fillna(0).to_numpy() > 0
    _F[sym] = F
    return F


def sim(F, t, entry, stop, ex):
    if ex == "chan":
        return DC.simulate(F, t, entry, stop, "chan", 60)
    if ex == "t20":
        return S.simulate(F, t, entry, stop, 99, 20)
    return S.simulate(F, t, entry, stop, ex, 60, (1.0, 1.0))


def ok_risk(entry, stop):
    return entry > stop and S.RISK_MIN <= (entry - stop) / entry <= S.RISK_MAX


RULES = {}
NOOP = lambda F: []


def _run_sym(args):
    sym, name, k_atr = args
    rule, zone = RULES[name]
    if k_atr:
        rule = NOOP
    F = feats(sym)
    if F is None:
        return [], []
    sigs = [x for x in rule(F) if F["start"] <= x[0] < len(F["c"]) and F["turn"][x[0]] >= S.MIN_TURNOVER
            and not F["bad"][x[0]] and ok_risk(F["c"][x[0]], x[1])]
    out, busy = [], {e: -1 for e in EXITS}
    for t, stop, *info in sigs:
        e = F["c"][t]
        rec = {"sym": sym, "tier": F["tier"], "t": t, "d0": F["idx"][t], "y": F["idx"][t].year, "rp": (e - stop) / e,
               "katr": (e - stop) / F["atr"][t], "info": info[0] if info else None,
               "above": bool(e > F["s200"][t])}
        for ex in EXITS:
            if t <= busy[ex]:
                rec[ex] = None
                continue
            r = sim(F, t, e, stop, ex)
            if r["status"] == "open":
                busy[ex] = len(F["c"]); rec[ex] = None
            else:
                busy[ex] = r["exit_t"]; rec[ex] = (r["r"], r["pct"], F["idx"][r["exit_t"]], r["status"])
        out.append(rec)
    rnd = []
    if k_atr:
        z = zone(F)
        cand = [t for t in range(F["start"], len(F["c"]) - 1) if z[t] and F["turn"][t] >= S.MIN_TURNOVER and not F["bad"][t]]
        if cand:
            g = np.random.default_rng(zlib.crc32(sym.encode()))
            for t in g.choice(cand, size=min(40, len(cand)), replace=False):
                e = F["c"][t]; stop = e - k_atr * F["atr"][t]
                if not ok_risk(e, stop):
                    continue
                rr = {"tier": F["tier"], "y": F["idx"][t].year}
                for ex in EXITS:
                    r = sim(F, t, e, stop, ex)
                    rr[ex] = None if r["status"] == "open" else r["r"]
                rnd.append(rr)
    return out, rnd


def prep():
    for s in SYMS:
        feats(s)


def evaluate(name, rule, zone, quiet=False):
    RULES[name] = (rule, zone)
    with Pool(4) as P:
        res = P.map(_run_sym, [(s, name, None) for s in SYMS], chunksize=8)
        sigs = [x for o, _ in res for x in o]
        if not sigs:
            print(name, "sinyal yok"); return None
        k = float(np.median([x["katr"] for x in sigs]))
        res2 = P.map(_run_sym, [(s, name, k) for s in SYMS], chunksize=8)
    rnd = [x for _, r in res2 for x in r]
    return report(name, sigs, rnd, k, quiet)


GAPS = pd.read_pickle(f"{SP}/gaps.pkl")
MISSED = GAPS[GAPS.hit == "-"]
ALLTR = pickle.load(open(f"{SP}/alltr.pkl", "rb"))
OPEN = {}
for kk, L in ALLTR.items():
    for x in L:
        OPEN.setdefault(x["sym"], []).append((x["d0"], x["d1"]))


def report(name, sigs, rnd, k, quiet=False):
    out = {"name": name, "k": k}
    lines = [f"\n=== {name}  (stop medyanı {k:.1f} ATR, risk medyanı %{np.median([x['rp'] for x in sigs]) * 100:.1f})"]
    for grp, ts in (("BIST 100", ("30", "50", "100")), ("BIST TÜM", ("30", "50", "100", "TÜM"))):
        parts = []
        for ex in EXITS:
            rs = np.array([x[ex][0] for x in sigs if x["tier"] in ts and x[ex]])
            rr = np.array([x[ex] for x in rnd if x["tier"] in ts and x[ex] is not None])
            if len(rs) == 0:
                parts.append(f"{ex}: -"); continue
            se = rs.std() / np.sqrt(len(rs))
            parts.append(f"{ex}: n{len(rs)} %{(rs > 0).mean() * 100:.0f} {rs.mean():+.2f}R (rast {rr.mean() if len(rr) else float('nan'):+.2f}, t{(rs.mean() - (rr.mean() if len(rr) else 0)) / se:.1f})")
            out[(grp, ex)] = (len(rs), rs.mean(), rr.mean() if len(rr) else None)
        lines.append(f"  {grp}: " + " | ".join(parts))
    # yıllar (TÜM, trail ve chan)
    for ex in ("trail", "chan", "t20"):
        yy = {}
        for x in sigs:
            if x[ex]:
                yy.setdefault(x["y"], []).append(x[ex][0])
        lines.append(f"  yıllar {ex}: " + " ".join(f"{y}:{np.mean(v):+.2f}({len(v)})" for y, v in sorted(yy.items())))
    # sağlamlık: dönem ve SMA200 ayrımı (BIST TÜM)
    for ex in ("3", "t20"):
        def m(f):
            rs = [x[ex][0] for x in sigs if x[ex] and f(x)]
            return f"{np.mean(rs):+.2f}({len(rs)})" if rs else "-"
        def rm(f):
            rs = [x[ex] for x in rnd if x[ex] is not None and f(x)]
            return f"{np.mean(rs):+.2f}" if rs else "-"
        out[("p", ex)] = tuple((np.mean([x[ex][0] for x in sigs if x[ex] and f(x)]) if any(x[ex] and f(x) for x in sigs) else np.nan,
                                np.mean([x[ex] for x in rnd if x[ex] is not None and f(x)]) if rnd else np.nan)
                               for f in (lambda x: x["y"] <= 2024, lambda x: x["y"] >= 2025))
        lines.append(f"  ayrım {ex}: 2022–24 {m(lambda x: x['y'] <= 2024)} (rast {rm(lambda x: x['y'] <= 2024)}) · 2025–26 {m(lambda x: x['y'] >= 2025)} (rast {rm(lambda x: x['y'] >= 2025)}) · SMA200 üstü {m(lambda x: x['above'])} · altı {m(lambda x: not x['above'])}")
    # kaçırılan rallileri yakalama: rally başlangıcından 3 gün önce ile 5 gün sonrası arasında sinyal
    bysym = {}
    for x in sigs:
        bysym.setdefault(x["sym"], []).append(x["d0"])
    caught = 0
    for _, m in MISSED.iterrows():
        ds = bysym.get(m.sym, [])
        if any(m.d - pd.Timedelta(days=5) <= d <= m.d + pd.Timedelta(days=8) for d in ds):
            caught += 1
    ov = sum(any(d0 <= x["d0"] <= d1 for d0, d1 in OPEN.get(x["sym"], [])) for x in sigs) / len(sigs)
    lines.append(f"  sinyal {len(sigs)} · kaçırılan {len(MISSED)} ralliden {caught} yakalandı (%{caught / len(MISSED) * 100:.1f}) · mevcut stratejilerle örtüşme %{ov * 100:.0f}")
    out.update(caught=caught, overlap=ov, n=len(sigs))
    if not quiet:
        print("\n".join(lines), flush=True)
    return out
