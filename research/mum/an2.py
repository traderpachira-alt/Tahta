import pickle, numpy as np, pandas as pd, sys
sys.path.insert(0, "scripts")
import signals, robust
R = {}
for p in ("eng", "ham", "ib"):
    R.update(pickle.load(open(f"res_{p}.pkl", "rb")))
MS = pickle.load(open("res_ms.pkl", "rb")); O = pickle.load(open("res_others.pkl", "rb")); O["morningstar"] = MS["H"]
def get(pid, fvg=True, **c):
    return R[(pid, tuple(sorted({**c, "fvg": fvg}.items())))]
SEL = {"Çekiç+onay (L=10, m=1,2)": ("ham", dict(L=10, m=1.2)), "Çekiç+onay (L=10, m=0,8)": ("ham", dict(L=10, m=0.8)),
       "İçeride mum (trend 2, iç stop)": ("ib", dict(trend=2, stop="ic")), "Yutan boğa (N=10, k=2)": ("eng", dict(N=10, k=2.0))}
for name, (pid, c) in SEL.items():
    v = get(pid, **c); H = pd.DataFrame(v["H"]); Rn = pd.DataFrame(v["rndCtx"])
    print(f"\n### {name}: {len(H)} işlem")
    g = H.groupby("y").r.agg(["size", "mean"]); gr = Rn.groupby("y").r.mean()
    print("  yıl: " + " · ".join(f"{y}: {m:+.2f} ({n}) / rst {gr.get(y, np.nan):+.2f}" for y, (n, m) in g.iterrows()))
    rb = robust.robustness(H.r.tolist(), H.y.tolist())
    print(f"  tüm: ort {H.r.mean():+.3f} · medyan {rb['med']:+.3f} · kırpılmış {rb['tm']:+.3f} · en iyi 3 hariç toplam {rb['ex3']} / {rb['sum']} · kârlı %{(H.r>0).mean()*100:.0f} · profil {rb['profile']} · ort. stop mesafesi %{H.rp.mean()*100:.1f} · ort. süre {H.bars.mean():.0f} gün")
    nf = pd.DataFrame(get(pid, fvg=False, **c)["H"])
    print(f"  FVG filtresi olmadan: {len(nf)} işlem, ort {nf.r.mean():+.3f} | filtrenin elediği: {len(nf)-len(H)} işlem, ort {(nf.r.sum()-H.r.sum())/max(1,len(nf)-len(H)):+.3f}")
    tg = {"30": "BIST 30", "50": "31–100", "100": "31–100", "TÜM": "100 dışı"}
    H["g"] = H.tier.map(tg); Rn["g"] = Rn.tier.map(tg)
    print("  grup: " + " · ".join(f"{k}: {x.r.mean():+.2f} ({len(x)}) / rst {Rn[Rn.g==k].r.mean():+.2f}" for k, x in H.groupby("g")))
    keys = {(x["sym"], x["d0"]) for x in v["H"]}
    for sid, L in O.items():
        ok = {(x["sym"], x["d0"]) for x in L}
        near = {(x["sym"], x["d0"] + pd.Timedelta(days=d)) for x in L for d in range(-3, 4)}
        print(f"    {sid:12} aynı gün ortak %{len(keys & ok)/len(keys)*100:4.1f} · ±3 gün %{len(keys & near)/len(keys)*100:4.1f}", end="")
    print()
    for per, lo, hi in (("2016–26", "2016", "2027"), ("2021–26", "2021", "2027")):
        tr = [x for x in v["H"] if pd.Timestamp(lo) <= x["d0"] < pd.Timestamp(hi)]
        a = signals.account(tr, 100000, 0.01)
        print(f"  100.000 ₺, %1 risk, {per}: {a}")
