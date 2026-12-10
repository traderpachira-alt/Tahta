import sys, time, pickle, cProfile, pstats
sys.path.insert(0, "scripts")
import signals
from strategies import REGISTRY
D = pickle.load(open(sys.argv[1], "rb"))
for k, s in REGISTRY.items():
    for tf in s.TIMEFRAMES:
        P = D["prices"] if tf == "1D" else D["h4"]
        t0 = time.time(); signals.run(P, D["tier"], s, tf=tf, light=True); print(f"{k:12} {tf} {time.time()-t0:5.1f} sn", flush=True)
pr = cProfile.Profile(); pr.enable()
signals.run(D["prices"], D["tier"], REGISTRY["msbrk"], tf="1D", light=True)
signals.run(D["prices"], D["tier"], REGISTRY["vwaprc"], tf="1D", light=True)
pr.disable(); pstats.Stats(pr).sort_stats("cumulative").print_stats(14)
