import json, numpy as np
SP = "research/_veri"
T = json.load(open(f"{SP}/y26/trades.json")); cols = T["cols"]; ids = [u["id"] for u in T["strategies"]]
def trades(sid, lo):
    out = []
    for r in T["rows"]:
        x = dict(zip(cols, r))
        if ids[x["k"]] == sid and x["tf"] == "1D" and x["d0"] >= lo:
            out.append({"t": x["t"], "d0": x["d0"], "d1": x["d1"], "pct": x["pct"], "rp": (x["e"] - x["s0"]) / x["e"], "r": x["r"]})
    return out
def sim(tr, risk, cap=None, limited=True, cap0=100000):
    T_ = sorted(tr, key=lambda x: (x["d0"], x["t"])); days = sorted({x["d0"] for x in T_} | {x["d1"] for x in T_}); by = {}
    for x in T_: by.setdefault(x["d0"], []).append(x)
    bal, op, tk, ms, pk, mdd = cap0, [], 0, 0, cap0, 0
    for d in days:
        for p in [p for p in op if p["d1"] <= d]: bal += p["pos"] * p["pct"]; op.remove(p)
        pk = max(pk, bal); mdd = max(mdd, 1 - bal / pk)
        for x in by.get(d, []):
            pos = bal * risk / max(x["rp"], 1e-6)
            if cap: pos = min(pos, cap * bal)
            used = sum(p["pos"] for p in op)
            if limited and pos > bal - used: ms += 1; continue
            op.append({"pos": pos, "pct": x["pct"], "d1": x["d1"]}); tk += 1
    return bal + sum(p["pos"] * p["pct"] for p in op), tk, ms, mdd
for sid, base in (("fvgpb", 0.01), ("sma200rt", 0.01), ("donchian", 0.005), ("risebaby", 0.005)):
    rp = np.array([x["rp"] for x in trades(sid, "2000")])
    print(f"\n{sid}: stop mesafesi medyan %{np.median(rp)*100:.1f} · 1% riskte pozisyon medyan bakiyenin %{np.median(0.01/rp)*100:.0f}'i")
    for lo, lab in (("2000", "4 yıl"), ("2026-01-01", "2026")):
        tr = trades(sid, lo)
        for risk, cap in ((base, None), (base, 0.25), (base, 0.20), (base, 0.15), (base / 2, None), (base / 2, 0.20)):
            f, tk, ms, mdd = sim(tr, risk, cap)
            print(f"  {lab:6} risk %{risk*100:.2f} tavan {('—' if not cap else '%'+str(int(cap*100))):>4}: {f:>10,.0f} ₺ · {tk} alındı, {ms} kaçtı · düşüş %{mdd*100:.0f}")
