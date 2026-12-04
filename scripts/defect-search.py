#!/usr/bin/env python3
"""defect-search.py [search.json] OUT.tsv : defects visible in the site's search results (read only)."""
import json, sys, csv, collections
src = sys.argv[1] if len(sys.argv) > 2 else "/mnt/wd-blue/BDLAW-harvest/_site-dist/search.json"
out = sys.argv[-1]
d = json.load(open(src))
tt = collections.Counter(e["t"] for e in d)
rows = []
for e in d:
    base = "http://127.0.0.1:8090" + e["u"]
    if len(e["x"].strip()) < 30:
        rows.append(("search-empty-snippet", "med", base, e["t"][:70]))
    if tt[e["t"]] >= 10:
        rows.append(("search-identical-title", "high", base, f"x{tt[e['t']]} {e['t'][:60]}"))
    if len(e["t"]) > 150:
        rows.append(("search-title-too-long", "low", base, str(len(e["t"]))))
    if not e["g"] and e["u"].startswith("/library/Rulings"):
        rows.append(("search-no-tags-ruling", "low", base, e["t"][:60]))
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, delimiter="\t"); w.writerow(["rule", "severity", "url", "detail"]); w.writerows(rows)
c = collections.Counter(r[0] for r in rows)
print(len(rows), dict(c))
