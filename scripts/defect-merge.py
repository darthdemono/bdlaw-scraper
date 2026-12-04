#!/usr/bin/env python3
"""Merge all scan outputs into one TSV with explicit rule names; drop faulty and double-counted rows."""
import csv, re, sys
from pathlib import Path
D = Path("/mnt/wd-blue/BDLAW-harvest/_defects"); SRC = Path("/mnt/wd-blue/BDLAW-harvest/_site-src")
out = []; seen = set()
def add(rule, sev, path, detail, base):
    k = (rule, base, path)
    if k in seen: return
    seen.add(k); out.append((rule, sev, "ACTS:" + path if base == "acts" else path, detail))
DROP = {"digits-mix-bengali-and-latin-in-one-number", "scanner-watermark-text-in-body", "html-closing-td-tag-visible-in-text", "html-closing-tr-tag-visible-in-text", "html-closing-table-tag-visible-in-text"}
FNAME = re.compile(r"\[\d+_\d+\]|Undated|^(Orders|Elections|Other Gazette|Public Notices|Company and Court|Appointments)")
def read(f, base):
    p = D / f
    if not p.exists(): return
    for r in csv.DictReader(open(p), delimiter="\t"):
        rule, path = r["rule"], r["path"]
        if rule in DROP or (rule == "source-file-missing" and base == "acts"): continue
        if rule == "table-header-and-rows-flattened-into-one-text-line":
            t = (SRC / ("library" if base == "library" else "acts") / path).read_text(encoding="utf-8", errors="replace")
            if not any("|" not in l and len(l) > 200 and re.search(r"ক্রম\.?\s+(?:জেলা|উপজেলা|নাম|পদবি)", l) for l in t.splitlines()): continue
        if rule == "heading-text-differs-from-frontmatter-title" and (FNAME.search(r["detail"].split(" | ")[-1]) or r["detail"].startswith(("রেজিস্টার্ড", "Registered"))): continue
        if rule == "title-words-do-not-occur-in-body" and FNAME.search(r["detail"]): continue
        add(rule, r["severity"], path, r["detail"], base)
read("refined-library.tsv", "library"); read("scan2-library.tsv", "library"); read("scan2-acts.tsv", "acts")
read("split2-03-12-2026.tsv", "library"); read("scan3-library.tsv", "library"); read("scan3-acts.tsv", "acts")
with open(D / "merged-new-03-12-2026.tsv", "w", newline="") as f:
    w = csv.writer(f, delimiter="\t"); w.writerow(["rule", "severity", "path", "detail"]); w.writerows(out)
from collections import Counter
c = Counter(r[0] for r in out); print(len(out), "rows", len(c), "types")
for k, n in c.most_common(): print(f"{n:8} {k}")
