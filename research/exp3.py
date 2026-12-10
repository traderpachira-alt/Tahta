import sys
sys.path.insert(0, "research/_veri")
import lab
from lab import evaluate
from exp1 import ALL, ZA
from exp2 import A3v, C2v, W1v, M1, D4
lab.prep()
evaluate("A3 yaş 80", lambda F: A3v(F, min_age=80), ZA)
evaluate("C2 uzama %15", lambda F: C2v(F, ext=1.15), lambda F: (F["s50"] > F["s200"]) & (F["c"] > F["s200"]))
evaluate("W1 haftalık boşluk", W1v, ALL)
evaluate("M1 aylık boşluk", M1, ALL)
for B, W in ((40, 0.20), (35, 0.18), (50, 0.20), (40, 0.25), (50, 0.25), (60, 0.25)):
    evaluate(f"D4 birikimli sıkışma {B} mum %{int(W*100)}", lambda F, B=B, W=W: D4(F, B, W), ALL)
