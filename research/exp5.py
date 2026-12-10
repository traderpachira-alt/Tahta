import sys, pickle
import numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0, "research/_veri")
import lab
from exp1 import ALL
from exp4 import D5
TR = pickle.load(open("alltr_def.pkl", "rb"))
OPEN = {}
for k, L in TR.items():
    for x in L:
        OPEN.setdefault(x["sym"], []).append((x["d0"], x["d1"], k))

def run(name, rule):
    lab.RULES[name] = (rule, ALL)
    with Pool(4) as P:
        sigs = [x for o, _ in P.map(lab._run_sym, [(s, name, None) for s in lab.SYMS], chunksize=8) for x in o]
        k = float(np.median([x["katr"] for x in sigs]))
        rnd = [x for _, r in P.map(lab._run_sym, [(s, name, k) for s in lab.SYMS], chunksize=8) for x in r]
    for x in sigs:
        x["ov"] = sorted({kk for d0, d1, kk in OPEN.get(x["sym"], []) if d0 <= x["d0"] <= d1})
        # aynı gün başka stratejinin de sinyal verdiği (giriş aynı gün)
    print(f"\n=== {name}: {len(sigs)} sinyal, örtüşen {sum(bool(x['ov']) for x in sigs)}")
    from collections import Counter
    print("  örtüştüğü stratejiler:", dict(Counter(k for x in sigs for k in x["ov"])))
    def stat(sel, ex, ts=("30", "50", "100", "TÜM")):
        rs = np.array([x[ex][0] for x in sel if x[ex] and x["tier"] in ts])
        if len(rs) < 5:
            return "-"
        return f"n{len(rs)} {rs.mean():+.2f}R kârlı %{(rs > 0).mean()*100:.0f} (t{rs.mean()/ (rs.std()/np.sqrt(len(rs))):.1f} sıfıra göre)"
    def rmean(ex, f=lambda x: True, ts=("30", "50", "100", "TÜM")):
        rr = [x[ex] for x in rnd if x[ex] is not None and x["tier"] in ts and f(x)]
        return np.mean(rr)
    for ex in ("t20", "trail", "chan"):
        no = [x for x in sigs if not x["ov"]]; ov = [x for x in sigs if x["ov"]]
        dc = [x for x in sigs if "donchian" in x["ov"]]
        print(f"  {ex:5} rastgele {rmean(ex):+.2f} | örtüşmeyen {stat(no, ex)} | örtüşen {stat(ov, ex)} | Donchian açıkken {stat(dc, ex)}")
    for lab_, f in (("2022–24", lambda x: x["y"] <= 2024), ("2025–26", lambda x: x["y"] >= 2025)):
        no = [x for x in sigs if not x["ov"] and f(x)]
        print(f"  t20 {lab_}: örtüşmeyen {stat(no, 't20')} · rastgele {rmean('t20', f):+.2f}")
    no = [x for x in sigs if not x["ov"]]
    print(f"  t20 BIST 100 örtüşmeyen {stat(no, 't20', ('30','50','100'))} · rastgele {rmean('t20', ts=('30','50','100')):+.2f}")
    # Donchian'la aynı anda: sıkışma işlemi Donchian işlemine ek getiri sağlıyor mu (aynı hissede ikinci pozisyon)?
    return sigs

if __name__ == "__main__":
    lab.prep()
    for B, W, pm in ((40, 0.20, 0.6), (50, 0.20, 0.6), (40, 0.20, 0.5), (50, 0.20, 0.5)):
        run(f"D5 B{B} W{int(W*100)} pos{pm}", lambda F, B=B, W=W, pm=pm: D5(F, B, W, pm, True, False))
