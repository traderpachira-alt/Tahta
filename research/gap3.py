import sys, pickle
sys.path.insert(0, "scripts")
import signals
from strategies import REGISTRY
D = pickle.load(open(sys.argv[1], "rb"))
calls = []
orig = signals.account
def spy(trades, *a, **k):
    calls.append(list(trades)); return orig(trades, *a, **k)
signals.account = spy
cap = {}
for k, s in REGISTRY.items():
    calls.clear()
    signals.run(D["prices"], D["tier"], s, tf="1D")
    V = list(s.VARIANTS)
    cap[k] = calls[-len(V):][V.index(s.DEFAULT_V)]     # BIST TÜM, varsayılan çıkış
pickle.dump(cap, open(sys.argv[2], "wb"))
print({k: len(v) for k, v in cap.items()})
