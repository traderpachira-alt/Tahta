import sys, pickle
sys.argv = ["x"]
exec(open("run.py").read().split("res = {}")[0])
from strategies import REGISTRY
out = {}
for sid in ("donchian", "msbrk", "fvgpb", "sqzbrk"):
    R = signals.run(P, T, REGISTRY[sid], years=12)
    out[sid] = [x for x in R["history"] if x["d0"] >= pat.START]
    print(sid, len(out[sid]), flush=True)
pickle.dump(out, open("res_others.pkl", "wb"))
