#!/usr/bin/env python3
"""Before/after defect counts for the finished rounds. usage: autopilot-report.py HARVEST_ROOT ROUND..."""
import csv, sys
from collections import Counter
from pathlib import Path

root = Path(sys.argv[1])
DROP = {"digits-mix-bengali-and-latin-in-one-number", "scanner-watermark-text-in-body", "html-closing-div-tag-visible-in-text", "html-closing-table-tag-visible-in-text", "html-closing-td-tag-visible-in-text",
        "html-closing-tr-tag-visible-in-text", "html-div-class-in-text", "html-table-row-markup-visible-in-text", "html-tag-in-text", "paragraph-anchor-marker-visible-in-text"}


def count(d: Path) -> Counter:
    rows = set()
    for name in ("refined", "defect-scan2", "defect-scan3", "defect-split"):
        f = d / f"{name}.tsv"
        if f.exists():
            with open(f, errors="replace") as fh:
                next(fh, None)
                for line in fh:
                    p = line.rstrip("\n").split("\t")
                    if len(p) > 2 and p[0] not in DROP:
                        rows.add((p[0], p[2]))
    return Counter(r for r, _ in rows)


rounds = [(n, count(root / "_defects" / (f"round{n}" if n.isdigit() else n))) for n in sys.argv[2:]]
rounds = [(n, c) for n, c in rounds if c]
print("# Defect counts by round\n")
if not rounds:
    sys.exit(print("No scan results yet. See _defects/*/status.log.") or 0)
print("| Defect type | " + " | ".join(f"round {n}" if n.isdigit() else n for n, _ in rounds) + " |\n|---|" + "---|" * len(rounds))
print("| **total** | " + " | ".join(str(sum(c.values())) for _, c in rounds) + " |")
for k in sorted(set().union(*(c for _, c in rounds)), key=lambda k: -rounds[-1][1][k]):
    print(f"| {k} | " + " | ".join(str(c[k]) for _, c in rounds) + " |")
for n, _ in rounds:
    s = root / "_defects" / (f"round{n}" if n.isdigit() else n) / "search.log"
    if s.exists():
        print(f"\nSearch index, round {n}: {s.read_text().strip().splitlines()[-1]}")
