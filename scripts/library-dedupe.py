#!/usr/bin/env python3
"""Move pages whose body text is identical to another page's out of a built library (nothing is deleted).
usage: library-dedupe.py LIBRARY DUPDIR"""
import csv, hashlib, re, shutil, sys
from collections import defaultdict
from pathlib import Path
lib, out = Path(sys.argv[1]), Path(sys.argv[2])
groups = defaultdict(list)
for p in lib.rglob("*.md"):
    body = p.read_text(encoding="utf-8").split("\n---\n", 1)[-1]
    body = re.sub(r"\A\s*# [^\n]*\n", "", body)
    flat = re.sub(r"\s+", "", body)
    if len(flat) > 200:
        groups[hashlib.md5(flat.encode()).digest()].append(p)
out.mkdir(parents=True, exist_ok=True)
moved = 0
with open(out / "moved.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    for v in groups.values():
        v.sort(key=lambda p: ("Undated" in p.parts, len(p.name), str(p)))  # keep the dated page with the plain name
        for p in v[1:]:
            rel = p.relative_to(lib)
            (out / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(p, out / rel)
            w.writerow([rel, v[0].relative_to(lib)])
            moved += 1
print("moved", moved, "duplicate pages")

# two names that differ only in " " and "-" get one URL on the site, so one page hides the other: give the later ones a number
seen, renamed = set(), 0
for p in sorted(lib.rglob("*.md")):
    key = re.sub(r"[ \-]+", "-", str(p.relative_to(lib))).lower()
    if key in seen:
        n = 2
        while f"{key[:-3]}-{n}.md" in seen:
            n += 1
        p = p.rename(p.with_name(f"{p.stem}-{n}.md"))
        key = f"{key[:-3]}-{n}.md"
        renamed += 1
    seen.add(key)
print("renamed", renamed, "pages whose URL collided")
