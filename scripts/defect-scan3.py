#!/usr/bin/env python3
"""Third scan: single-cause rules from later page reads (read only). usage: defect-scan3.py SRC OUT.tsv"""
import re, sys, csv
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
SRC = Path(sys.argv[1]); OUT = sys.argv[2]
B = r"ঀ-৿"
def scan(p):
    rel = str(p.relative_to(SRC)); out = []
    add = lambda r, s, d="": out.append((r, s, rel, str(d)[:160]))
    t = p.read_text(encoding="utf-8", errors="replace"); body = t.split("\n---\n", 1)[-1]
    m = re.search(r"\([অ-হ়-্া-ৌ]{5,}\)চ্", body)
    if m: add("english-word-in-parentheses-decoded-as-bengali-letters", "high", m.group(0))
    m = re.search(r"[%s\)]চ্ (?=অর্থ|বলিতে|এর |বলিতে)" % B, body)
    if m: add("closing-quote-decoded-as-letter-ch-with-hasanta", "med", body[max(0, m.start() - 25):m.end() + 6].replace("\n", " "))
    if re.search(r"\(\s*$", body.strip()[-3:]) and len(body) > 300: add("body-ends-with-dangling-open-bracket", "low", body.strip()[-40:])
    if rel.startswith("../acts") or "bdlaws-act-" in rel:
        if re.search(r"(?i)(specified|set out|mentioned|contained) in (the |column \d+ of the )?Schedule", body) and not re.search(r"(?mi)^(#+\s*)?(\[?Section \d+: )?(the )?(first |second |third )?schedule\b|^\|", body):
            add("act-refers-to-schedule-but-page-has-no-schedule-text", "high")
    if re.search(r"(?m)^(Short title|Definitions?|Interpretation|Repeal|Savings?)\s+\d{1,2}[.।]\s", body): add("section-marginal-title-merged-in-front-of-section-number", "med", re.search(r"(?m)^(Short title|Definitions?|Interpretation|Repeal|Savings?)\s+\d{1,2}[.।]\s", body).group(0))
    if re.search(r"</?(?:div|p|td|tr|table|span|b|i|u)\b[^>]*>", body) and "<table" not in body[:0]:
        for tag in ("div", "td", "tr", "table", "span", "p"):  # a matched pair renders fine; only a closing tag without an opening one shows
            if tag == "span" or tag == "p":
                continue
            if re.search(r"</%s>" % tag, body) and "<%s" % tag not in body: add(f"html-closing-{tag}-tag-visible-in-text", "med", f"</{tag}>"); 
    m = re.search(r"(?<![0-9\u09e6-\u09ef])(?:[0-9]+[\u09e6-\u09ef][0-9\u09e6-\u09ef]*|[\u09e6-\u09ef]+[0-9][0-9\u09e6-\u09ef]*)(?![0-9\u09e6-\u09ef])", body)
    if m: add("one-number-written-in-both-bengali-and-latin-digits", "med", m.group(0))
    rows2 = re.findall(r"(?m)^\| ([^|\n]+) \| ([^|\n]+) \|\s*$", body)
    if len(rows2) >= 15:
        mid = sum(1 for a, b in rows2 if a.rstrip()[-1:].isalpha() and b.rstrip()[-1:].isalpha() and b[:1].islower())
        if mid / len(rows2) > 0.6: add("two-column-page-layout-flattened-into-two-cell-table-rows", "high", f"{len(rows2)} rows, {mid} cut mid-sentence")
    if re.search(r"<tr>", body) and not re.search(r"<table", body): add("html-table-rows-without-opening-table-tag", "med")
    if re.search(r"(?m)^title:\s*\"?Supreme Court Online Bulletin", t): add("title-is-journal-masthead-text-supreme-court-online-bulletin", "med", re.search(r'(?m)^title:\s*"?(.{0,80})', t).group(1))
    if rel.startswith(("Rulings/", "Law Reports/")) and len(body) > 60000 and len(re.findall(r"Present:?\s*(?:Mr\.?|Madam|Ms\.?)?\s*Justice", body)) >= 3: add("ruling-page-contains-3-or-more-separate-judgments", "high", f"{len(re.findall(r'Present:?\s*(?:Mr\.?|Madam|Ms\.?)?\s*Justice', body))} Present lines")
    if re.search(r"(?m)^\s*=\s*\d{1,3}\s*=\s*$", body): add("page-number-marker-equals-n-equals-on-own-line", "med", re.search(r"(?m)^\s*=\s*\d{1,3}\s*=\s*$", body).group(0).strip())
    if len(re.findall(r"(?m)^\s*J\.?\s*$", body)) >= 3: add("judge-initial-J-alone-on-a-line-repeated", "low", f"{len(re.findall(r'(?m)^\s*J\.?\s*$', body))}x")
    if any("|" not in l and re.search(r"ক্রম\.?\s+(?:জেলা|উপজেলা|নাম|পদবি|নং)|ক্রমিক\s+নং\s+\S+\s+\S+\s+\S+", l) and len(l) > 200 for l in body.splitlines()): add("table-header-and-rows-flattened-into-one-text-line", "high")
    n = len(body); bl = len(re.findall(r"[\u0985-\u09b9]", body)); hs = body.count("\u09cd")
    if bl > 200 and hs / bl > 0.35: add("body-is-random-conjunct-garbage-hasanta-over-35-percent-of-letters", "high", f"{hs / bl:.0%} hasanta")
    if n > 300000: add("single-page-over-300000-characters-holds-many-separate-notices", "high", n)
    elif n > 150000 and rel.startswith("Gazette/"): add("gazette-page-over-150000-characters-likely-whole-issue-in-one-page", "med", n)
    tt = re.search(r'(?m)^title:\s*"?(.*?)"?\s*$', t)
    tt = tt.group(1) if tt else ""
    if re.search(r"[A-Za-z]\d{3,}[a-z]{2,}|[a-z]{3}\d{3,}of\d{4}", tt): add("title-words-run-together-without-spaces", "med", tt[:70])
    if re.match(r"\d{5,} [A-Za-z]", tt): add("title-starts-with-numeric-upload-id", "med", tt[:50])
    return out
if __name__ == "__main__":
    files = list(SRC.rglob("*.md")); rows = []; c = Counter()
    with Pool(6) as pool:
        for res in pool.imap_unordered(scan, files, chunksize=64):
            rows += res
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f, delimiter="\t"); w.writerow(["rule", "severity", "path", "detail"]); w.writerows(rows)
    for k, n in Counter(r[0] for r in rows).most_common(): print(f"{n:7} {k}")
