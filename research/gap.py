import sys, pickle
sys.path.insert(0, "scripts")
import numpy as np, pandas as pd
import signals
from strategies import REGISTRY
D = pickle.load(open(sys.argv[1], "rb")); prices, tiers = D["prices"], D["tier"]
cap = {}
orig = signals.account
def spy(trades, *a, **k):
    key = cur
    if len(trades) > len(cap.get(key, [])): cap[key] = list(trades)
    return orig(trades, *a, **k)
signals.account = spy
for k, s in REGISTRY.items():
    cur = k
    signals.run(prices, tiers, s, tf="1D")
pickle.dump(cap, open(sys.argv[2], "wb"))
print({k: len(v) for k, v in cap.items()})
