import sys, pickle, json
sys.path.insert(0, sys.argv[1] + "/scripts")
import signals
from strategies import REGISTRY
D = pickle.load(open(sys.argv[2], "rb"))
prices, h4, tiers = D["prices"], D.get("h4"), D["tier"]
out = {}
for k, s in REGISTRY.items():
    for tf in s.TIMEFRAMES:
        P = prices if tf == "1D" else h4
        if P is None: continue
        r = signals.run(P, tiers, s, tf=tf)
        out[f"{k}:{tf}"] = {"stats": r.get("stats"), "accounts": r.get("accounts"), "nact": len(r.get("active", [])), "nrec": len(r.get("recent", [])), "ncand": len(r.get("candidates", []))}
json.dump(out, open(sys.argv[3], "w"), default=str, sort_keys=True)
