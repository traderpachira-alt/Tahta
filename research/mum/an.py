import pickle, numpy as np, pandas as pd, sys
sys.path.insert(0, "scripts")
import robust
R = {}
for p in ("eng", "ham", "ib"):
    R.update(pickle.load(open(f"res_{p}.pkl", "rb")))
MS = pickle.load(open("res_ms.pkl", "rb"))
per = lambda y: "A" if y <= 2020 else "B"
def st(rs):
    rs = np.sort(np.asarray(rs, float)); n = len(rs)
    if n == 0: return dict(n=0)
    k = max(1, int(n * 0.05))
    return dict(n=n, avg=rs.mean(), win=(rs > 0).mean(), med=np.median(rs), tm=rs[k:n - k].mean() if n > 2 * k else np.nan)
NM = {"eng": "Yutan boğa", "ham": "Çekiç+onay", "ib": "İçeride mum"}
print("Dönem A = 2016–2020 (tasarım), B = 2021–2026 (sınama). R/işlem; rastgele = aynı bağlamda rastgele giriş\n")
rows = []
for (pid, cfg), v in R.items():
    c = dict(cfg)
    if not c["fvg"]: continue
    H = pd.DataFrame(v["H"]); H["p"] = H["y"].map(per)
    Rn = pd.DataFrame(v["rndCtx"]); Rn["p"] = Rn["y"].map(per)
    row = {"pid": pid, "cfg": ", ".join(f"{a}={b}" for a, b in c.items() if a != "fvg")}
    for p in "AB":
        s = st(H[H.p == p].r); rr = Rn[Rn.p == p].r.mean()
        row.update({f"n{p}": s["n"], f"avg{p}": s["avg"], f"rnd{p}": rr, f"edge{p}": s["avg"] - rr, f"med{p}": s["med"], f"tm{p}": s["tm"], f"win{p}": s["win"]})
    rows.append(row)
df = pd.DataFrame(rows)
pd.set_option("display.width", 250)
print(df.round(3).to_string(index=False))
ms = pd.DataFrame(MS["H"]); ms["p"] = ms["y"].map(per)
print("\nMorning star (aynı veri):", {p: (len(g), round(g.r.mean(), 3)) for p, g in ms.groupby("p")}, "rastgele (genel):", MS["randAll"])
df.to_pickle("summary.pkl")
