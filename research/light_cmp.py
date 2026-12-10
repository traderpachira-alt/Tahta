import sys, time, pickle, json
sys.path.insert(0, "scripts")
import signals
from strategies import REGISTRY
D = pickle.load(open(sys.argv[1], "rb"))
tf_data = {"1D": D["prices"], "4H": D["h4"]}
T = {"full": 0, "light": 0}; same = True
for k, s in REGISTRY.items():
    for tf in s.TIMEFRAMES:
        P = tf_data.get(tf)
        if P is None: continue
        t0 = time.time(); a = signals.run(P, D["tier"], s, tf=tf); T["full"] += time.time() - t0
        t0 = time.time(); b = signals.run(P, D["tier"], s, tf=tf, light=True); T["light"] += time.time() - t0
        eq = all(json.dumps(a[x], default=str, sort_keys=True) == json.dumps(b[x], default=str, sort_keys=True) for x in ("active", "recent", "candidates", "history"))
        same &= eq
        print(f"  {k:12} {tf}: aynı={eq}", flush=True)
print(f"tam {T['full']:.0f} sn · hafif {T['light']:.0f} sn · hepsi aynı: {same}")
