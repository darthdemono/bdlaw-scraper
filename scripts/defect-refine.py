#!/usr/bin/env python3
"""Replace broad defect rules by explicit single-cause rules (read only).
usage: defect-refine.py SRC_ROOT IN.tsv OUT.tsv   (SRC_ROOT = _site-src ; paths in IN are relative to library/ or acts/)"""
import csv, re, sys
from pathlib import Path
ROOT = Path(sys.argv[1]); IN, OUT = sys.argv[2:4]
CJK = r"\u0980-\u09ff"
def body(p):
    for base in ("library", "acts"):
        f = ROOT / base / p
        if f.exists(): return f.read_text(encoding="utf-8", errors="replace")
    return ""
def split(rule, p, d):
    """return list of explicit rule names (may be several)"""
    if rule == "title-is-filename":
        if re.search(r"\[\d+_\d+\]$", d): return ["title-is-category-name-plus-pdf-id"]
        if re.match(r"\d{4}-\d\d-\d\d-\d\d-\d\d-\d\d", d): return ["title-is-upload-timestamp-slug"]
        if re.match(r"[a-z]{3}\d{6}", d): return ["title-is-bangladesh-bank-file-code"]
        if re.search(r"\.pdf|\.html?\b", d): return ["title-contains-file-extension"]
        return ["title-is-numeric-file-id"]
    if rule == "title-all-caps":
        return ["title-all-caps-contains-bengali"] if re.search("[" + CJK + "]", d) else ["title-all-caps-english"]
    if rule == "gazette-undated":
        sub = p.split("/")[2] if p.startswith("Gazette/Undated/") and len(p.split("/")) > 2 else "other"
        return ["gazette-in-undated-folder--" + re.sub(r"\W+", "-", sub).strip("-").lower()]
    if rule == "year-no-date": return ["gazette-has-year-folder-but-empty-gazette_date"]
    if rule == "english-word-converted-as-bengali":
        m = re.match(r"([A-Za-z]{2,}) ", d)
        return ["english-uppercase-word-decoded-as-bengali-letters" if m and m.group(1).isupper() else "english-lowercase-word-decoded-as-bengali-letters"]
    if rule == "unbalanced-brackets":
        t = body(p); op = sum(1 for l in t.splitlines() if len(l) < 400 and l.count("(") - l.count(")") >= 2)
        cl = sum(1 for l in t.splitlines() if len(l) < 400 and l.count(")") - l.count("(") >= 2)
        r = []
        if op >= 3: r.append("many-lines-with-unclosed-opening-bracket")
        if cl >= 3: r.append("many-lines-with-extra-closing-bracket")
        return r or ["many-lines-with-unbalanced-brackets"]
    if rule == "raw-html":
        t = body(p); r = []
        for tag, name in (("<font", "html-font-tag-in-text"), ("<span style", "html-span-style-in-text"), (r"<br\s*/?>", "html-br-tag-in-text")):
            if re.search(tag, t, re.I): r.append(name)
        return r or ["html-tag-in-text"]
    if rule == "stray-hash":
        t = body(p); r = []
        if re.search(r"^\s*#\s*$", t, re.M): r.append("line-containing-only-a-hash")
        if re.search(r"\(#\)|\(\s*#\s", t): r.append("hash-inside-parentheses")
        return r or ["stray-hash-character"]
    if rule == "table-malformed":
        t = body(p); r = []
        if re.search(r"^\|\s*\|\s*\|", t, re.M): r.append("table-row-with-empty-cells")
        if t.count("| --- |") and t.count("|") < 12: r.append("table-with-separator-but-no-data-rows")
        return r or ["table-malformed-other"]
    if rule == "page-furniture-in-list":
        t = body(p); r = []
        if re.search(r"(?m)^\s*\d+\.? <!--n:\([\d০-৯]{3,}\)-->", t): r.append("list-item-numbered-with-page-number-marker")
        if re.search(r"মূল্য\s*:\s*টাকা", t): r.append("price-line-মূল্য-টাকা-inside-text")
        return r
    if rule == "repeated-line":
        if "বাংলাদেশ গেজেট" in d or "বাংলােদশ" in d: return ["gazette-running-header-repeated-on-every-page"]
        if "[!" in d: return ["callout-marker-repeated"]
        return ["same-line-repeated-verbatim"]
    if rule == "wall-of-text": return ["paragraph-over-3000-chars-no-line-break"]
    if rule == "list-gap": return ["numbered-list-skips-numbers"]
    if rule == "list-starts-late": return ["numbered-list-starts-after-1"]
    return [rule]
rows = list(csv.DictReader(open(IN), delimiter="\t")); out = []
for r in rows:
    for n in split(r["rule"], r["path"], r["detail"]): out.append({**r, "rule": n})
with open(OUT, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["rule", "severity", "path", "detail"], delimiter="\t", extrasaction="ignore"); w.writeheader(); w.writerows(out)
import collections
c = collections.Counter(r["rule"] for r in out); print(len(rows), "->", len(out), "rows,", len(c), "types")
for k, n in c.most_common(): print(f"{n:8} {k}")
