"""Yayımlanan data/fin/*.json özetlerinden yerel deneme için İş Yatırım önbelleği kurar (yaklaşık: 8 çeyrek, kalem alt kümesi)."""
import json, sys, time, glob, os
sys.path.insert(0, "scripts")
import isyatirim
src, out = sys.argv[1], sys.argv[2]
S = json.load(open(os.path.join(src, "summary.json")))
summ = {s["t"]: {"name": s.get("name"), "sector": s.get("sector"), "freeFloat": s.get("freeFloat"),
                 "mcapMn": (s.get("mcap") or 0) / 1e6 or None, "close": s.get("last")} for s in S["stocks"]}
fin = {}
for f in glob.glob(os.path.join(src, "*.json")):
    t = os.path.basename(f)[:-5]
    if t == "summary": continue
    try: j = json.load(open(f))
    except ValueError: continue
    st = j.get("st")
    if not st: continue
    q, ys = st["q"], st["y"]; rows = {r[0]: r for r in st["rows"]}
    P = {}
    def put(p, k, v):
        if v is not None: P.setdefault(p, {})[k] = v
    for k in ("rev", "gross", "net", "cfo", "capex", "div", "ebitda"):
        r = rows.get(k)
        if not r: continue
        qv, yv = r[3], r[4]
        cum = {}
        for p, v in zip(q, qv):
            y, m = map(int, p.split("/"))
            if v is None: cum[y] = None; continue
            if m == 12 and y in ys and (y not in cum or cum.get(y) is None):
                put(p, k, yv[ys.index(y)]); continue
            if m == 3: cum[y] = 0.0
            if cum.get(y) is None: continue
            cum[y] += v; put(p, k, cum[y])
        for y, v in zip(ys, yv): put(f"{y}/12", k, v)
    for k, kk in (("assets", "assets"), ("eq", "eq"), ("nd", "debtS")):
        r = rows.get(k)
        if r:
            for p, v in zip(q, r[3]): put(p, kk, v)
    for p in P:
        if "ebitda" in P[p]: P[p]["op"] = P[p].pop("ebitda"); P[p]["dep"] = 0.0
        P[p].setdefault("minority", 0.0)
    fin[t] = {"_ts": time.time(), "_full": time.time(), "_chk": time.time(), "v": isyatirim.SCHEMA, "group": st.get("group"), "periods": P}
os.makedirs(out, exist_ok=True)
json.dump({"summary": {"_ts": time.time(), "data": summ}, "fin": fin}, open(os.path.join(out, "isyatirim.json"), "w"), ensure_ascii=False)
print("şirket", len(fin), "örnek", sorted(fin["THYAO"]["periods"])[:3], fin["THYAO"]["periods"]["2026/9"])
