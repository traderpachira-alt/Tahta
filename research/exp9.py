import sys
sys.path.insert(0, "research/_veri")
import lab
from exp1 import ZA
from exp6 import run
from exp8 import multi
lab.prep()
run("Birleşim k3–7, filtresiz", lambda F: multi(F, volx=0, strict=False), ZA)
run("Birleşim k4–6, filtresiz, LH kırılımı", lambda F: multi(F, (4, 5, 6), top="lh", volx=0, strict=False), ZA)
run("Birleşim k4–7, filtresiz", lambda F: multi(F, (4, 5, 6, 7), volx=0, strict=False), ZA)
run("Birleşim k3–6, filtresiz", lambda F: multi(F, (3, 4, 5, 6), volx=0, strict=False), ZA)
