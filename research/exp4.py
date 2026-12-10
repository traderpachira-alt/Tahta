import sys, itertools
import numpy as np
sys.path.insert(0, "research/_veri")
import lab
from lab import evaluate
from exp1 import ALL, rng_max, rng_min, weekly


def D5(F, B=40, W=0.20, pos_min=0.55, obv=True, dry=False, volx=1.5, week=False):
    """Birikimli sıkışma, genişletilmiş: dry = kutunun son 10 mumunun hacmi kutu ortalamasının %80'i altında (kuruma);
    week = kırılım haftasının kapanışı da kutunun üstündeyse hafta son günü giriş."""
    c, h, l, v = F["c"], F["h"], F["l"], F["v"]
    sv = F.get("_sv")
    if sv is None:
        sv = F["_sv"] = np.sign(np.r_[0, np.diff(c)]) * v
    _, end, _ = weekly(F)
    out, last = [], -1
    for t in range(F["start"], len(c)):
        bh, bl = rng_max(h, t - B, t), rng_min(l, t - B, t)
        if bh / bl - 1 > W or not (c[t] > bh + 0.1 * F["atr"][t] and c[t - 1] <= bh):
            continue
        if np.mean((c[t - 10:t] - bl) / (bh - bl)) < pos_min:
            continue
        if obv and np.sum(sv[t - B:t]) <= 0:
            continue
        if dry and not np.mean(v[t - 10:t]) <= 0.8 * np.mean(v[t - B:t - 10]):
            continue
        if F["clv"][t] < 0.7 or F["body"][t] < 0.5 or (volx and not F["v"][t] >= volx * F["v20"][t]):
            continue
        e = t
        if week:
            while e < len(c) and not end[e]:
                e += 1
            if e >= len(c) or not c[e] > bh:
                continue
        if e <= last + 5:
            continue
        out.append((e, max(bl, c[e] - 3 * F["atr"][e]))); last = e
    return out


if __name__ == "__main__":
    lab.prep()
    rows = []
    grid = list(itertools.product((30, 40, 50), (0.15, 0.20, 0.25), (0.5, 0.6), (True, False), (False, True)))
    for B, W, pm, ob, dr in grid:
        name = f"B{B} W{int(W*100)} pos{pm} obv{int(ob)} dry{int(dr)}"
        r = evaluate(name, lambda F, B=B, W=W, pm=pm, ob=ob, dr=dr: D5(F, B, W, pm, ob, dr), ALL, quiet=True)
        if not r:
            continue
        g = lambda grp, ex: r.get((grp, ex), (0, np.nan, np.nan))
        (p1, r1), (p2, r2) = r[("p", "t20")]
        line = (f"{name:30} n{r['n']:4} | TÜM t20 {g('BIST TÜM','t20')[1]-g('BIST TÜM','t20')[2]:+.2f} trail {g('BIST TÜM','trail')[1]-g('BIST TÜM','trail')[2]:+.2f} "
                f"| B100 t20 {g('BIST 100','t20')[1]-g('BIST 100','t20')[2]:+.2f} | 22–24 {p1-r1:+.2f} 25–26 {p2-r2:+.2f} | örtüşme %{r['overlap']*100:.0f}")
        print(line, flush=True)
        rows.append((B, W, pm, ob, dr, r))
    import pickle
    pickle.dump([(a, b, c, d, e) for a, b, c, d, e, _ in rows], open("exp4_keys.pkl", "wb"))
    # hafta kapanışı teyidi: en iyi birkaç yapı için
    for B, W in ((40, 0.20), (40, 0.25)):
        evaluate(f"D5 hafta kapanışı B{B} W{int(W*100)}", lambda F, B=B, W=W: D5(F, B, W, week=True), ALL)
