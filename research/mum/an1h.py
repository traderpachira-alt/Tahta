import pickle, numpy as np, pandas as pd, sys
sys.path.insert(0, "scripts")
import signals, robust
R = pickle.load(open("res_1h.pkl", "rb")); R4 = pickle.load(open("res_4h.pkl", "rb"))
def half(d): return "1" if d < pd.Timestamp("2025-06-01") else "2"
def line(nm, H, Rn, nf=None):
    H = pd.DataFrame(H); Rn = pd.DataFrame(Rn); H["h"] = H.d0.map(half); Rn["h"] = Rn.d.map(half)
    rb = robust.robustness(H.r.tolist(), H.y.tolist())
    a = signals.account(H.to_dict("records"), 100000, 0.01)
    yb = sum(H[H.y == y].r.mean() > Rn[Rn.y == y].r.mean() for y in sorted(H.y.unique()))
    print(f"{nm:22} n={len(H):5} ort {H.r.mean():+.3f} (rst {Rn.r.mean():+.3f}) | yarılar " + " / ".join(f"{g.r.mean():+.2f} ({Rn[Rn.h==k].r.mean():+.2f})" for k, g in H.groupby("h"))
          + f" | yıl {yb}/{H.y.nunique()} | med {rb['med']:+.2f} kırp {rb['tm']:+.2f} ex3 {rb['ex3']:.0f}/{rb['sum']:.0f} kârlı %{(H.r>0).mean()*100:.0f} stop %{H.rp.mean()*100:.1f} süre {H.bars.mean():.0f}"
          + f" | 100k: {a['final']:,} (yıllık %{a['cagr']*100:.0f}, düşüş %{a['mdd']*100:.0f}, kaçan {a['missed']})" + (f" | FVG'siz {len(nf)} {pd.DataFrame(nf).r.mean():+.3f}" if nf else ""))
for L in (10, 20):
    for m in (0.5, 0.8, 1.2):
        line(f"1S L={L} m={m}", R[("1H", L, m, True)]["H"], R[("1H", L, m, True)]["rndCtx"], R[("1H", L, m, False)]["H"])
for m in (0.5, 0.8, 1.2):
    v = R[("4H", 10, 0.8, True)] if m == 0.8 else R4[tuple(sorted(dict(L=10, m=m, fvg=True).items()))]
    line(f"4S L=10 m={m}", v["H"], v["rndCtx"])
