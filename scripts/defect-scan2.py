#!/usr/bin/env python3
"""Second defect scan: metadata, dates, encoding and structure rules not in defect-scan.py (read only).
usage: defect-scan2.py SRC OUT.tsv [SAMPLE_N]"""
import re, sys, csv, unicodedata, hashlib, datetime, random
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

SRC = Path(sys.argv[1]); OUT = sys.argv[2]
SAMPLE = int(sys.argv[3]) if len(sys.argv) > 3 else 0
BN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
FM = re.compile(r"\A---\n(.*?)\n---\n", re.S)
KV = re.compile(r'^([A-Za-z_]+):\s*"?(.*?)"?\s*$')
BM = {"জানুয়ারি":1,"জানুয়ারী":1,"ফেব্রুয়ারি":2,"ফেব্রুয়ারী":2,"মার্চ":3,"এপ্রিল":4,"মে":5,"জুন":6,"জুলাই":7,"আগস্ট":8,"আগষ্ট":8,"সেপ্টেম্বর":9,"অক্টোবর":10,"নভেম্বর":11,"ডিসেম্বর":12}
WD = {"সোমবার":0,"মঙ্গলবার":1,"বুধবার":2,"বৃহস্পতিবার":3,"শুক্রবার":4,"শনিবার":5,"রবিবার":6}
BM = {unicodedata.normalize("NFD", k): v for k, v in BM.items()}
BMON = "|".join(BM)
DATE = re.compile(r"(%s)\s*(\d{1,2})\s*,?\s*(\d{4})" % BMON)
DATE2 = re.compile(r"(\d{1,2})\s*(%s)\s*,?\s*(\d{4})" % BMON)
WDRE = re.compile(r"(%s)\s*,?\s*(%s)\s*(\d{1,2})\s*,?\s*(\d{4})" % ("|".join(WD), BMON))
BNMON = {"বৈশাখ":(4,14),"জ্যৈষ্ঠ":(5,15),"আষাঢ়":(6,15),"শ্রাবণ":(7,16),"ভাদ্র":(8,16),"আশ্বিন":(9,16),"কার্তিক":(10,16),"অগ্রহায়ণ":(11,15),"পৌষ":(12,15),"মাঘ":(1,14),"ফাল্গুন":(2,13),"চৈত্র":(3,15)}
PAIR = re.compile(r"(\d{1,2})\s*(%s)\s*(\d{4})\s*বঙ্গাব্দ?\s*/\s*(\d{1,2})\s*(%s)\s*,?\s*(\d{4})" % ("|".join(BNMON), BMON))
PAIR2 = re.compile(r"(\d{1,2})\s*(%s)\s*(\d{4})\s*/\s*(\d{1,2})\s*(%s)\s*,?\s*(\d{4})" % ("|".join(BNMON), BMON))
BENG = re.compile(r"[ঀ-৿]"); LAT = re.compile(r"[A-Za-z]")


def fm(text):
    m = FM.match(text); d = {}
    if m:
        for ln in m.group(1).splitlines():
            k = KV.match(ln)
            if k:
                if k.group(1) in d: d["_dup_" + k.group(1)] = 1
                d[k.group(1)] = k.group(2)
    return d, text[m.end():] if m else text


def todate(s):
    s = unicodedata.normalize("NFD", s.translate(BN))
    m = DATE.search(s)
    if m: return datetime.date(int(m.group(3)), BM[m.group(1)], int(m.group(2)))
    m = DATE2.search(s)
    if m: return datetime.date(int(m.group(3)), BM[m.group(2)], int(m.group(1)))


def scan(path):
    rel = str(path.relative_to(SRC)); out = []
    add = lambda r, s, d="": out.append((r, s, rel, str(d)[:160]))
    try: text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError: return [("invalid-utf8", "high", rel, "")]
    d, body = fm(text); parts = rel.split("/"); name = parts[-1]
    title = d.get("title", ""); head = body[:3000]; bt = body.translate(BN)
    letters = len(BENG.findall(body)) + len(LAT.findall(body))
    # ---- metadata
    lang = d.get("language", "")
    if letters > 200:
        bn = len(BENG.findall(body)) / letters
        if lang == "en" and bn > 0.6: add("language-tag-says-en-but-body-is-bengali", "med", f"{bn:.0%} Bengali")
        if lang == "bn" and bn < 0.1: add("language-tag-says-bn-but-body-is-english", "med", f"{bn:.0%} Bengali")
    if not lang: add("language-tag-missing", "low")
    if d.get("category") and d["category"] != parts[0]: add("category-vs-folder", "med", f"{d['category']} vs {parts[0]}")
    if parts[0] == "Gazette" and len(parts) > 1 and d.get("subtype") and d["subtype"] != parts[1]: add("subtype-vs-folder", "med", f"{d['subtype']} vs {parts[1]}")
    if "_dup_title" in d or any(k.startswith("_dup_") for k in d): add("frontmatter-duplicate-key", "med")
    sf = d.get("source_file", "")
    if not sf: add("source-file-missing", "med")
    elif d.get("source_kind") == "pdf" and not sf.lower().endswith(".pdf"): add("source-kind-vs-extension", "low", sf[-40:])
    if re.search(r"[A-Za-z]:\\|^/home/|^/mnt/", sf): add("source-file-local-path", "med", sf[:80])
    gd = d.get("gazette_date", "")
    gdate = None
    if gd:
        try: gdate = todate(gd)
        except ValueError: add("gazette-date-impossible", "high", gd)
        if gdate is None and not re.search(r"\d{4}-\d\d-\d\d", gd): add("gazette-date-month-name-garbled-legacy-font" if re.search(r"ফেব্রম্ন|ম্নয়ারি", gd) else "gazette-date-unparseable-format", "med", gd)
        if gdate and gdate > datetime.date(2026, 12, 3): add("gazette-date-in-future", "high", gd)
        if gdate and gdate.year < 1947 and parts[0] == "Gazette": add("gazette-date-pre-1947", "med", gd)
        m = re.search(r"\(([^()]*\d{4})\)\s*$", title)
        if m and gdate:
            try:
                td = todate(m.group(1))
                if td and td != gdate: add("title-date-vs-gazette-date", "med", f"{m.group(1)} vs {gd}")
            except ValueError: pass
    # weekday vs date in body header
    for m in WDRE.finditer(bt[:4000].replace("\n", " ")) if False else []: pass
    hm = WDRE.search(head.translate(BN))
    if hm:
        try:
            dt = datetime.date(int(hm.group(4)), BM[hm.group(2)], int(hm.group(3)))
            if dt.weekday() != WD[hm.group(1)]: add("header-weekday-vs-date", "med", hm.group(0))
            if gdate and dt != gdate and parts[0] == "Gazette": add("header-date-vs-gazette-date", "med", f"{hm.group(0)} vs {gd}")
        except ValueError: add("header-date-impossible", "high", hm.group(0))
    for pm in list(PAIR.finditer(bt[:6000])) + list(PAIR2.finditer(bt[:6000])):
        g = pm.groups()
        try:
            bm_, bday = BNMON[g[1]]; gm_ = BM[g[4]]; gday = int(g[3]); by = int(g[2])
            gy = int(g[5])
            # Bangla day d of month ~ Gregorian start day + d-1
            est = datetime.date(gy, bm_, bm_ and bday) + datetime.timedelta(days=int(g[0]) - 1)
            if est.year != gy and bm_ == 1: est = datetime.date(gy, bm_, bday) + datetime.timedelta(days=int(g[0]) - 1)
            real = datetime.date(gy, gm_, gday)
            if abs((est - real).days) > 3 and not (est.year != real.year and abs((est - real).days) > 300):
                add("bangla-vs-gregorian-date", "med", pm.group(0)[:80]); break
        except (ValueError, KeyError): pass
        # Bangla year vs gregorian year (offset 593/594)
        if not (593 <= int(g[5]) - int(g[2]) <= 594): add("bangla-year-vs-gregorian-year", "med", pm.group(0)[:80]); break
    # ---- encoding hygiene
    zw = re.findall(r"[​⁠﻿­‪-‮]", body)
    if len(zw) >= 3: add("zero-width-characters-in-text", "low", f"{len(zw)}x U+{ord(zw[0]):04X}")
    ctrl = re.findall(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", body)
    if ctrl: add("control-character-in-text", "high", repr(ctrl[0]))
    if len(re.findall(r" ", body)) >= 20: add("many-non-breaking-spaces", "low", str(body.count(" ")))
    if "\t" in body and "|" not in body[:200]: add("tab-chars", "low")
    if re.search(r"[া-ৌ]{2,}", body):
        add("two-vowel-signs-in-a-row-garbled-letters", "med", re.search(r"\S*[া-ৌ]{2,}\S*", body).group(0)[:30])
    if re.search(r"্(?=[\s.,;:।)])", body): add("hasanta-at-word-end-garbled-conjunct", "med", re.search(r"\S{0,8}্(?=[\s.,;:।)])", body).group(0))
    if re.search(r"(?:\b[অ-হ]\s){5,}", body): add("single-letters-separated-by-spaces", "med", re.search(r"(?:\b[অ-হ]\s){5,}", body).group(0)[:30])
    dec = len(re.findall(r"[ডঢ]়", body))
    if dec >= 3: add("decomposed-ra-dha", "low", f"{dec}x (should be ড় ঢ় precomposed)")
    mix = re.findall(r"(?:\d[০-৯]|[০-৯]\d)\d*", body)
    if mix: add("digits-mix-bengali-and-latin-in-one-number", "med", mix[0])
    if re.search(r"&(?:amp|nbsp|lt|gt|quot|#\d+);", body): add("html-entity-in-text", "med", re.search(r"&(?:amp|nbsp|lt|gt|quot|#\d+);", body).group(0))
    if re.search(r"(?m)^\s*\*\*[^*\n]*$|(?<!\*)\*\*(?!\*)[^*\n]*$", body) and body.count("**") % 2: add("unbalanced-bold", "low")
    if re.search(r"(?:^|\s)(?:Page|পৃষ্ঠা)\s*\d+\s*(?:of|/)\s*\d+", body): add("page-x-of-y-in-text", "low", re.search(r"(?:Page|পৃষ্ঠা)\s*\d+\s*(?:of|/)\s*\d+", body).group(0))
    if re.search(r"(?i)camscanner|scanned by", body): add("scanner-watermark-text-in-body", "low", re.search(r"(?i)camscanner|scanned by", body).group(0))
    if re.search(r"(?m)^#{1,6} .*\n#{1,6} ", body) and len(re.findall(r"(?m)^#{1,6} ", body)) > 3: add("consecutive-headings", "low")
    hs = [len(h) for h in re.findall(r"(?m)^(#{1,6}) ", body)]
    if any(b - a > 1 for a, b in zip(hs, hs[1:])): add("heading-level-skip", "low")
    if re.search(r"(?m)^(?:\s*\n){5,}", body): add("blank-line-run", "low")
    if re.search(r"https?://\S{200,}", body): add("giant-url", "low")
    if re.search(r"[A-Za-z]+(?:[অ-হ][া-ৌ]?){2,}[A-Za-z]+", body): add("latin-bengali-glued", "low", re.search(r"[A-Za-z]+(?:[অ-হ][া-ৌ]?){2,}[A-Za-z]+", body).group(0)[:30])
    # ---- body shape
    plain = body.strip()
    if len(plain) > 400:
        tail = plain.rstrip()[-1]
        if tail.isalpha() and not plain[-60:].count("।") and not re.search(r"[.!?;:)\]»”\"'।]\s*$", plain) and not parts[0] == "Gazette": add("body-ends-without-sentence-end", "low", plain[-50:])
    first = re.sub(r"(?m)^#.*\n", "", plain, 1).strip()[:1]
    if first and first.islower() and LAT.match(first): add("body-starts-with-lowercase-letter", "low", plain[:50])
    ht = re.search(r"(?m)^# (.+)$", body)
    if ht and title and ht.group(1).strip().strip('"') != title.strip('"') and "…" not in title and not title.startswith('"'):
        if ht.group(1).strip()[:30] != title.strip()[:30]: add("heading-text-differs-from-frontmatter-title", "med", f"{ht.group(1)[:50]} | {title[:50]}")
    if len(re.sub(r"\s+", "", plain)) > 0 and len(plain.splitlines()) == 1 and len(plain) > 20000: add("single-line-huge-body", "med", len(plain))
    if title and len(title) > 25 and len(plain) > 800:
        core = re.sub(r"[…\s().,\-]|\([^)]*\)$", "", title)[:25]
        if core and core not in re.sub(r"\s", "", plain)[:20000] and not title.startswith(("#", "Document")): add("title-words-do-not-occur-in-body", "med", title[:70])
    # ---- found by reading SCOB, BLAST and Bangladesh Bank pages
    if re.search(r"\^para-\d+", body): add("paragraph-anchor-marker-visible-in-text", "med", re.search(r"\S*\^para-\d+", body).group(0)[-40:])
    od = re.findall(r"\d+ (?:st|nd|rd|th)\b", body)
    if len(od) >= 2: add("ordinal-suffix-separated-from-number", "low", od[0])
    if parts[0] == "Law Reports" and "Appellate Division" in rel and re.match(r"Writ Petitions? No", title) and re.search(r"Civil (Appeal|Petition)", body[:4000]): add("scob-appellate-page-titled-with-lower-court-writ-petition", "med", title)
    ht1 = re.search(r"(?m)^# (.+)$", body)
    if ht1 and re.search(r"\.pdf$|^\d{2}-\d{2}-\d{4}-|^\d{4}-\d\d-\d\d-\d\d-|_Eng$|_\d{2}_[A-Za-z]+$|^\d{5,}_[A-Za-z]", ht1.group(1).strip()): add("heading-is-source-pdf-filename", "med", ht1.group(1)[:60])
    if title and not title.endswith(("…", "...")) and len(title) in (90, 100) and re.search(r"[A-Za-z\u0980-\u09ff]$", title) and not re.search(r"[.)।\]]$", title): add("title-cut-at-fixed-length-without-ellipsis", "med", title[-40:])
    if re.search(r"[a-z]-[a-z]*(?:in|of|to|for|the)[a-z]{3,}", body) and False: pass
    if "<!--n:" in title: add("title-contains-list-marker-comment", "high", title[:60])
    if len(re.findall(r"(?m)^\|[^|\n]+\|[^|\n]+\|\s*$", body)) == 1 and len(re.findall(r"(?m)^\|", body)) == 1: add("single-row-table-used-for-one-field", "low", re.search(r"(?m)^\|.*\|\s*$", body).group(0)[:60])
    # ---- found by reading Pakistan Code and 1972-folder gazette pages
    if re.search(r"\S{3,} \d{1,2}\[\d+[A-Z]?\. [A-Z][^.\n]{3,70}\.\s*[—-]", body): add("next-section-text-run-into-previous-section-without-heading", "med", re.search(r"\d{1,2}\[\d+[A-Z]?\. [A-Z][^.\n]{3,70}\.", body).group(0)[:60])
    if rel.startswith("Laws/Pakistan Code/Undated/") and re.search(r"\[\d{1,2}(?:st|nd|rd|th) [A-Z][a-z]+\.? ?,? ?\d{4}\]", body): add("pakistan-code-act-in-undated-folder-but-date-in-text", "low", re.search(r"\[\d{1,2}(?:st|nd|rd|th) [A-Z][a-z]+\.? ?,? ?\d{4}\]", body).group(0))
    if re.search(r"[A-Z][a-z]+\. \d{4}\]", body[:3000]): add("month-followed-by-period-instead-of-comma", "low", re.search(r"[A-Z][a-z]+\. \d{4}\]", body[:3000]).group(0))
    if re.search(r"(?m)^CONTNETS\s*$", body): add("typo-contnets-heading", "low")
    if parts[0] == "Gazette" and len(parts) > 1 and parts[1].isdigit() and not gd:
        mb = re.search(r"(%s)\s*(\d{1,2}),?\s*(\d{4})|(\d{1,2})\s*(%s)\s*,?\s*(\d{4})" % (BMON, BMON), bt[:5000])
        if mb:
            by = int(mb.group(3) or mb.group(6))
            if 1947 <= by <= 2026 and by != int(parts[1]): add("gazette-folder-year-contradicts-first-date-in-body", "high", f"folder {parts[1]} vs body {mb.group(0)}")
    # ---- found by reading rulings and Bangladesh Code pages
    if re.search(r"[A-Za-z,;] :\d{1,3}: [A-Za-z]", body): add("page-number-marker-colon-n-colon-inside-sentence", "med", re.search(r".{15}[A-Za-z,;] :\d{1,3}: [A-Za-z].{10}", body).group(0) if re.search(r".{15}[A-Za-z,;] :\d{1,3}: [A-Za-z].{10}", body) else ":N:")
    if re.search(r"(?m)^\s*1\.\s*$", body): add("empty-numbered-list-item", "med")
    if re.search(r"(?m)^\[\[bdlaws-act-\d+\\?\|[^\]]+\]\] \d{1,4}\s*$", body): add("act-title-then-page-number-line-in-text", "med", re.search(r"(?m)^\[\[bdlaws-act-\d+\\?\|[^\]]+\]\] \d{1,4}\s*$", body).group(0)[-60:])
    if re.search(r"(?m)^[A-Z][a-z]+(?: [a-z]+){0,4} \d{1,3}\. (?:In this|This|No |Every |The )", body): add("side-heading-merged-into-section-text", "med", re.search(r"(?m)^[A-Z][a-z]+(?: [a-z]+){0,4} \d{1,3}\. (?:In this|This|No |Every |The )", body).group(0)[:60])
    if re.search(r"(?m)^\| [A-Z][^|\n]{2,30},? \| \d{1,3}\. ", body): add("side-heading-split-into-table-cell-beside-section", "med", re.search(r"(?m)^\| [A-Z][^|\n]{2,30},? \| \d{1,3}\. ", body).group(0)[:60])
    # ---- file name
    if len(name) > 180: add("filename-too-long", "low", len(name))
    if re.search(r"[​﻿\xa0]|\s\.md$|\s{2,}", name): add("filename-odd-whitespace", "low", repr(name[:60]))
    if re.search(r"^[\W_]+\.md$|^\.", name): add("filename-no-letters", "med", name)
    sec = [int(x.translate(BN)) for x in re.findall(r"(?m)^\s*(?:#+\s*)?([০-৯\d]{1,3})[।.]\s", body) if x]
    if parts[0] == "Laws" and len(sec) > 8:
        gaps = [(a, b) for a, b in zip(sec, sec[1:]) if b > a + 1 and b < a + 6]
        if len(gaps) >= 3: add("act-section-numbers-skip", "med", f"{len(gaps)} gaps e.g. {gaps[0]}")
        if sec[0] > 3 and sec[0] < 20: add("act-first-section-not-1", "low", sec[0])
    out.append(("_hash", "", rel, hashlib.md5(re.sub(r"\s+", "", plain).encode()).hexdigest() if len(plain) > 500 else ""))
    return out


if __name__ == "__main__":
    files = sorted(SRC.rglob("*.md"))
    if SAMPLE: random.seed(5); files = random.sample(files, SAMPLE)
    print(len(files), "files", flush=True)
    hashes = defaultdict(list); cnt = Counter(); rows = []
    with Pool(6) as p:
        for i, res in enumerate(p.imap_unordered(scan, files, chunksize=64)):
            for r in res:
                if r[0] == "_hash":
                    if r[3]: hashes[r[3]].append(r[2])
                else: rows.append(r); cnt[r[0]] += 1
            if i % 20000 == 0: print(i, len(rows), flush=True)
    for h, ps in hashes.items():
        if len(ps) > 1:
            for q in ps:
                if len({Path(x).name.split("-")[-1] for x in ps}) > 0: rows.append(("two-or-more-pages-have-identical-body-text", "med", q, f"{len(ps)} pages share the text, e.g. {ps[0][-60:]}")); cnt["two-or-more-pages-have-identical-body-text"] += 1
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f, delimiter="\t"); w.writerow(["rule", "severity", "path", "detail"]); w.writerows(rows)
    print("total defects", len(rows)); [print(f"{n:8} {r}") for r, n in cnt.most_common()]
