import sys, pickle, time, zlib
import numpy as np, pandas as pd
sys.path.insert(0, "scripts"); sys.path.insert(0, "research/mum")
import signals, pat
from strategies import REGISTRY
D = pickle.load(open("data.pkl", "rb"))
P = {s: df[df.index >= "2015-01-01"] for s, df in D["P"].items()}
P = {s: df for s, df in P.items() if len(df) >= 260}
T = D["tier"]
GRID = {
    "eng": [dict(N=5, k=1.0), dict(N=5, k=2.0), dict(N=10, k=1.0), dict(N=10, k=2.0)],
    "ham": [dict(L=20, m=0.8), dict(L=20, m=1.2), dict(L=10, m=0.8), dict(L=10, m=1.2)],
    "ib": [dict(trend=1, stop="ana"), dict(trend=1, stop="ic"), dict(trend=2, stop="ana"), dict(trend=2, stop="ic")],
}
RND = 80


def random_ctx(st):
    """Aynı hisselerde, formasyonun BAĞLAMINDA (ör. düşüş sonrası) rastgele mumlar; formasyonun stop yapısı ve aynı çıkış."""
    out = []
    for sym, df in P.items():
        if T.get(sym) not in ("30", "50", "100", "TÜM"):
            continue
        F = signals.frame(df)
        if F is None:
            continue
        n = len(F["c"])
        cand = [t for t in range(st.WARMUP, n - 1) if F["turn"][t] >= signals.MIN_TURNOVER and pat.ok_date(F, t) and st.ctx(F, t)]
        if not cand:
            continue
        rng = np.random.default_rng(zlib.crc32(sym.encode()))
        for t in rng.choice(cand, size=min(RND, len(cand)), replace=False):
            e = F["c"][t]; s = st.baseline_stop(F, t)
            if not (signals.RISK_MIN <= (e - s) / e <= signals.RISK_MAX):
                continue
            r = signals.simulate(F, t, e, s, "trail", 60, (1.0, 1.0))
            if r["status"] != "open":
                out.append({"y": F["idx"][t].year, "r": r["r"], "tier": T.get(sym)})
    return out


res = {}
if __name__ == "__main__":
    which = sys.argv[1:] or list(GRID)
    for pid in [w for w in which if w in GRID]:
        for cfg in GRID[pid] + ([] if pid == "ms" else []):
            for fvg in (True, False):
                c = {**cfg, "fvg": fvg}
                st = pat.make(pid, c)
                t0 = time.time()
                R = signals.run(P, T, st, years=12)
                rnd = random_ctx(st) if fvg else None
                key = (pid, tuple(sorted(c.items())))
                res[key] = {"H": R["history"], "randAll": R["stats"]["BIST TÜM"]["trail"]["randR"], "rndCtx": rnd}
                print(pid, c, len(R["history"]), "işlem", f"{time.time() - t0:.0f} sn", flush=True)
        pickle.dump(res, open(f"res_{pid}.pkl", "wb")); res = {}
    if "ms" in which or not sys.argv[1:]:
        ms = REGISTRY["morningstar"]
        R = signals.run(P, T, ms, years=12)
        H = [x for x in R["history"] if x["d0"] >= pat.START]
        pickle.dump({"H": H, "randAll": R["stats"]["BIST TÜM"]["trail"]["randR"]}, open("res_ms.pkl", "wb"))
        print("morningstar", len(H), flush=True)
