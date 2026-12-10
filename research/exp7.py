import sys
sys.path.insert(0, "research/_veri")
import lab
from exp1 import ZA, ALL
from exp6 import MS, run
lab.prep()
for k in (4, 6, 7):
    run(f"k{k} düşüşte daralma, bölge tepesi kırılımı", lambda F, k=k: MS(F, k, "down", "hh"), ZA)
run("k5 düşüş, bölge tepesi, bekleme 20", lambda F: MS(F, 5, "down", "hh", maxwait=20), ZA)
run("k5 düşüş, bölge tepesi, bekleme 45", lambda F: MS(F, 5, "down", "hh", maxwait=45), ZA)
run("k5 düşüş, bölge tepesi, hacim şartı yok", lambda F: MS(F, 5, "down", "hh", volx=0), ZA)
run("k5 düşüş, bölge tepesi, kapanış/gövde şartı yok", lambda F: MS(F, 5, "down", "hh", strict=False), ZA)
run("k5 düşüş, bölge tepesi, rastgele kıyas tüm günler", lambda F: MS(F, 5, "down", "hh"), ALL)
