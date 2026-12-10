import sys
import numpy as np
sys.path.insert(0, "research/_veri")
import lab
from exp1 import ZA, ALL
from exp6 import MS, run


def below(F, sigs):
    return [s for s in sigs if F["c"][s[0]] < F["s200"][s[0]]]


def multi(F, ks=(3, 4, 5, 6, 7), need=1, ctx="down", top="hh", volx=1.5, strict=True, only_below=False):
    """need=1: herhangi bir ölçekte kırılım (birleşim). need=2: en az 2 ölçek 3 mum içinde kırılım verirse (uzlaşı).
    Aynı mumda birden çok ölçek varsa en büyük yapı (en düşük bölge dibi, yani en geniş stop) değil, en dar stop kullanılır."""
    per = {}
    for k in ks:
        s = MS(F, k, ctx, top, volx=volx, strict=strict)
        if only_below:
            s = below(F, s)
        for t, stop, z in s:
            per.setdefault(t, []).append((k, stop, z))
    out, last = [], -10**9
    ts = sorted(per)
    for t in ts:
        near = {k for u in ts if t - 2 <= u <= t for k, _, _ in per[u]}
        if len(near) < need or t <= last + 5:
            continue
        k, stop, z = max(per[t], key=lambda x: x[1])
        out.append((t, stop, z)); last = t
    return out


if __name__ == "__main__":
    lab.prep()
    run("Birleşim k3–7 (düşüş, bölge tepesi)", lambda F: multi(F), ZA)
    run("Birleşim k4–6", lambda F: multi(F, (4, 5, 6)), ZA)
    run("Uzlaşı ≥2 ölçek k3–7", lambda F: multi(F, need=2), ZA)
    run("Uzlaşı ≥2 ölçek k3–7, hacim şartı yok", lambda F: multi(F, need=2, volx=0), ZA)
    run("Birleşim k4–6, hacim şartı yok", lambda F: multi(F, (4, 5, 6), volx=0), ZA)
    run("Birleşim k4–6, hacim ve kapanış şartı yok", lambda F: multi(F, (4, 5, 6), volx=0, strict=False), ZA)
    run("Geniş bağlam: SMA200 altında her daralma, birleşim k4–6", lambda F: multi(F, (4, 5, 6), ctx="any", only_below=True), ZA)
    run("Geniş bağlam: SMA200 altında her daralma, uzlaşı ≥2 k3–7", lambda F: multi(F, need=2, ctx="any", only_below=True), ZA)
