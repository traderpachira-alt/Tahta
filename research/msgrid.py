import sys, pickle, json
import numpy as np
sys.path.insert(0, "scripts")
import signals
from strategies import msbrk as M
D = pickle.load(open(sys.argv[1], "rb"))
NAMES = {"zone": "Bölge dibi − 0,2 ATR (en fazla 3 ATR)", "mid": "Bölge ortası (en fazla 3 ATR)", "atr2": "Giriş − 2 ATR",
         "atr3": "Giriş − 3 ATR", "bar": "Kırılım mumunun dibi"}
res = {}
for mode in NAMES:
    M.STOP_MODE = mode
    M.baseline_stop = (lambda F, t, k=2.0 if mode == "atr2" else 3.0: F["c"][t] - k * F["atr"][t])
    r = signals.run(D["prices"], D["tier"], M, tf="1D")
    res[mode] = {g: {v: (r["stats"][g][v], r["accounts"][g][v]) for v in M.VARIANTS} for g in ("BIST 100", "BIST TÜM")}
    print(mode, "bitti", flush=True)
pickle.dump(res, open(sys.argv[2], "wb"))
for g in ("BIST TÜM", "BIST 100"):
    print(f"\n##### {g}")
    for mode, nm in NAMES.items():
        print(f"\n-- Stop: {nm}")
        for v, vn in M.VARIANTS.items():
            st, ac = res[mode][g][v]
            if not st.get("n"):
                continue
            print(f"   {vn:32} n{st['n']:4} kârlı %{st['win']*100:3.0f} ort {st['avgR']:+.2f}R rast {st['randR']:+.2f}R | "
                  f"sınırlı {ac['final']:>10,} ₺ (yıllık {ac['cagr']*100:+.0f}%, düşüş −%{ac['mdd']*100:.0f}, {ac['taken']} işlem, {ac['missed']} kaçtı) | "
                  f"sınırsız {ac['u']['final']:>10,} ₺ (düşüş −%{ac['u']['mdd']*100:.0f}, {ac['u']['maxExp']}×)")
