import sys, pickle, json, time
sys.path.insert(0, "scripts")
import signals
from strategies import REGISTRY
D = pickle.load(open(sys.argv[1], "rb"))
for k in sys.argv[2:]:
    t0 = time.time()
    r = signals.run(D["prices"], D["tier"], REGISTRY[k], tf="1D")
    s = REGISTRY[k]
    print(f"\n== {s.META['name']} ({time.time()-t0:.0f} sn) açık {len(r['active'])} · son 60g {len(r['recent'])} · hazırlanan {len(r['candidates'])}")
    for g in ("BIST 100", "BIST TÜM"):
        for v in s.VARIANTS:
            st, ac = r["stats"][g][v], r["accounts"][g][v]
            print(f"  {g:8} {v:5} n{st['n']:4} kârlı %{st.get('win',0)*100:3.0f} ort {st.get('avgR',0):+.2f}R rast {st.get('randR') or 0:+.2f}R" + (f" · sınırlı {ac['final']:,} sınırsız {ac['u']['final']:,}" if ac else ""))
        st = r["stats"][g][s.DEFAULT_V]
        print("   yıllar:", {y: (d["n"], d["avgR"]) for y, d in st["byYear"].items()})
