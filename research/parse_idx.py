import re, sys, json
def syms(path, col_hint):
    h = open(path).read()
    t = re.search(r'<table[^>]*id="constituents"[^>]*>(.*?)</table>', h, re.S)
    body = t.group(1) if t else h
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.S)
    out = []
    for r in rows[1:]:
        cells = re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)
        if not cells: continue
        s = re.sub(r"<[^>]+>", "", cells[0]).strip()
        if re.fullmatch(r"[A-Z.\-]{1,6}", s): out.append(s.replace(".", "-"))
    return out
a = syms(sys.argv[1] + "/sp500.html", 0); b = syms(sys.argv[1] + "/sp100.html", 0)
json.dump({"sp500": a, "sp100": b}, open(sys.argv[1] + "/idx.json", "w"))
print(len(a), a[:5], len(b), b[:5])
