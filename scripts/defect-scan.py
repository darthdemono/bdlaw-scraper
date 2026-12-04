#!/usr/bin/env python3
"""Whole-library defect scan over the review site source (read only).

usage: defect-scan.py [SRC] [OUT.tsv]
  SRC default /mnt/wd-blue/BDLAW-harvest/_site-src/library ; OUT default ./defects.tsv
One TSV row per defect: rule, severity, path (relative to SRC), detail. Rules are cheap line and
frontmatter checks that a reader sees at once on the page: future dates, case numbers read as years,
empty or junk bodies, broken lists, big gaps, wall-of-text lines, legacy-font garbage, stray marks.
"""
import re, sys, csv, os
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

SRC = Path(sys.argv[1] if len(sys.argv) > 1 else "/mnt/wd-blue/BDLAW-harvest/_site-src/library")
OUT = sys.argv[2] if len(sys.argv) > 2 else "defects.tsv"
THIS_YEAR = 2026
ACT_ROOT = SRC.parent / "acts" if SRC.name == "library" else SRC
ACT_IDS = {m.group(1) for f in ACT_ROOT.rglob("bdlaws-act-*.md") if (m := re.search(r"bdlaws-act-(\d+)", f.name))}
PREFIX = SRC.name
BN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
FM = re.compile(r"\A---\n(.*?)\n---\n", re.S)
KV = re.compile(r'^([A-Za-z_]+):\s*"?(.*?)"?\s*$')
YEAR = re.compile(r"(?<!\d)(1[6-9]\d\d|20\d\d|2[1-9]\d\d)(?!\d)")
LEGACY = re.compile(r"[ÒÓÔÕ†‡‰ÿÑ»«¡¢£¤¥¦§¨©ª¬®¯°±²³´µ¶·¸¹º¼½¾¿]{3,}|[a-z]\w*[ª¡¢£¦]\w*")
LISTNUM = re.compile(r"^\s*(\d{1,3})[.)]\s+\S")
MARK = re.compile(r"<!--n:[^>]*-->")


def fm(text):
    m = FM.match(text)
    d = {}
    if m:
        for ln in m.group(1).splitlines():
            k = KV.match(ln)
            if k:
                d[k.group(1)] = k.group(2)
    return d, text[m.end():] if m else text


def scan(path):
    rel = str(path.relative_to(SRC))
    out = []
    add = lambda rule, sev, detail="": out.append((rule, sev, rel, str(detail)[:160]))
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception as e:  # unreadable
        return [("unreadable", "high", rel, str(e)[:100])]
    d, body = fm(text)
    parts = rel.split("/")
    title = d.get("title", "")
    cat = parts[0]
    # ---- frontmatter and date rules
    if not d:
        add("no-frontmatter", "high")
    if not title or title.lower() in ("untitled", "none"):
        add("title-missing", "high")
    if title:
        if title.rstrip().endswith(("…", "...")):
            add("title-truncated", "med", title)
        if re.search(r"<sup>|\[\d+\]|^\d+\[", title):
            add("title-footnote-mark", "med", title)
        if len(title) > 180:
            add("title-too-long", "low", len(title))
        if re.fullmatch(r"[\W\d_]+", title):
            add("title-no-letters", "high", title)
        if re.search(r"\.pdf|\.html?\b|_\d{3,}", title):
            add("title-is-filename", "med", title)
        if re.search(r"[ÒÓ†‡ª¡]{2,}", title):
            add("title-legacy-garbage", "high", title)
    if cat == "Gazette":
        sub = parts[1] if len(parts) > 2 else ""
        gd = d.get("gazette_date", "")
        years_fd = [int(y) for y in YEAR.findall(gd.translate(BN))]
        if sub.isdigit():
            y = int(sub)
            if y > THIS_YEAR:
                add("future-year-folder", "high", f"{sub} | {title[:80]}")
            if years_fd and y not in years_fd:
                add("year-mismatch", "high", f"folder {sub} vs gazette_date {gd}")
            if not years_fd:
                add("year-no-date", "med", f"folder {sub} but gazette_date empty")
            if y < 1947 and re.search(r"(?i)bangladesh|বাংলাদেশ", title) and "1971" not in title:
                add("year-before-bangladesh", "low", f"{sub} | {title[:70]}")
        elif sub == "Undated":
            add("gazette-undated", "med", title[:90])
        if gd and any(y > THIS_YEAR for y in years_fd):
            add("future-gazette-date", "high", gd)
    # case-number-as-year: folder year appears only as "No. 1932" style number in title
    ynum = re.search(r"(?i)(?:no\.?|case|petition|appeal|সংখ্যা|নং)\s*[-:]?\s*(\d{1,5})\s*(?:of|/|-)?\s*(\d{4})", title.translate(BN))
    # ---- body rules
    n = len(body.strip())
    lines = body.splitlines()
    nonblank = [l for l in lines if l.strip()]
    if n < 80:
        add("body-empty", "high", n)
    elif n < 300:
        add("body-near-empty", "med", n)
    low = body.lower()
    if body.count("�") > 0:
        add("replacement-chars", "high", body.count("�"))
    if re.search(r"Ã[\x80-\xbf¡-¿]|â€", body):
        add("mojibake", "high")
    if "[Urdu script omitted]" in body or "script omitted]" in body:
        add("script-omitted", "med")
    if "[…]" in body:
        add("legacy-span-dropped", "low", body.count("[…]"))
    lg = LEGACY.findall(body)
    if len(lg) >= 5:
        add("legacy-font-garbage", "high", " ".join(lg[:4]))
    if re.search(r"\b(undefined|NaN|null)\b", body[:5000]):
        add("js-placeholder-text", "high")
    # big gaps
    gap = 0
    mx = 0
    for l in lines:
        if l.strip():
            mx = max(mx, gap)
            gap = 0
        else:
            gap += 1
    if mx >= 5:
        add("big-gap", "med", f"{mx} blank lines")
    # wall of text
    long_l = [len(l) for l in nonblank if len(l) > 3000 and not l.lstrip().startswith(("<", "|"))]
    if long_l:
        add("wall-of-text", "med", f"{len(long_l)} lines, longest {max(long_l)}")
    # dot leaders / separators
    if re.search(r"(\.\s?){12,}|_{12,}|-{20,}(?!\|)", body):
        add("dot-leaders", "low")
    # duplicate adjacent lines / repeated heading
    seen = Counter(l.strip() for l in nonblank if 12 < len(l.strip()) < 200)
    rep = [k for k, v in seen.items() if v >= 4 and not k.startswith(("|", "<", "-", "*"))]
    if rep:
        add("repeated-line", "med", f"x{seen[rep[0]]}: {rep[0][:70]}")
    # headings
    hs = [l for l in lines if l.startswith("#")]
    if hs and sum(1 for h in hs if len(h) > 200) > 0:
        add("heading-is-paragraph", "med", len(max(hs, key=len)))
    if re.search(r"^#{1,6}\s*$", body, re.M):
        add("empty-heading", "med")
    if re.search(r"^\s*#\s*$|\(#\)|\(\s*#\s", body, re.M):
        add("stray-hash", "med")
    if len(hs) > 40 and len(hs) > len(nonblank) * 0.5:
        add("heading-flood", "med", f"{len(hs)} of {len(nonblank)} lines")
    # list numbering
    run, expect, gaps, restarts = None, None, 0, 0
    for l in lines:
        m = LISTNUM.match(l)
        if m:
            v = int(m.group(1))
            if run is None:
                run, expect = v, v + 1
                if v not in (0, 1) and len(lines) > 30:
                    gaps += 0
            else:
                if v == expect:
                    expect += 1
                elif v == 1:
                    restarts += 1
                    expect = 2
                elif v > expect and v - expect < 20:
                    gaps += 1
                    expect = v + 1
                else:
                    expect = v + 1
        elif l.strip() and not l.startswith((" ", "\t", ">", "|")):
            pass
    if gaps >= 2:
        add("list-gap", "med", f"{gaps} skipped numbers")
    first = next((LISTNUM.match(l) for l in lines if LISTNUM.match(l)), None)
    if first and int(first.group(1)) > 1 and int(first.group(1)) < 6:
        add("list-starts-late", "med", f"first item {first.group(1)}")
    # unbalanced brackets in short paragraphs
    unb = 0
    for l in nonblank[:400]:
        if len(l) < 400 and (l.count("(") - l.count(")") >= 2 or l.count(")") - l.count("(") >= 2):
            unb += 1
    if unb >= 5:
        add("unbalanced-brackets", "low", f"{unb} lines")
    # tables
    if re.search(r"^\|\s*\|\s*\|", body, re.M) or body.count("| --- |") and body.count("|") < 12:
        add("table-malformed", "med")
    # running headers
    if re.search(r"(?m)^\s*(Page|পৃষ্ঠা)\s*\d+\s*(of|/)\s*\d+\s*$", body):
        add("running-header", "low")
    # raw html leaks
    if re.search(r"<(font|span style|div class|br\s*/?)\b", body, re.I) and "<table" not in low:
        add("raw-html", "low")
    # all-caps screaming title
    if title and len(title) > 25 and title.upper() == title and re.search("[A-Z]", title):
        add("title-all-caps", "low", title[:60])
    # ---- rules from reading acts and judgments
    if re.search(r"(?m)^\d{1,4} \[\[bdlaws-act-\d+\\?\|[^\]]+\]\]", body):
        add("act-running-title-in-body", "med", re.search(r"(?m)^\d{1,4} \[\[bdlaws-act-\d+\\?\|[^\]]+\]\]", body).group(0)[:60])
    if re.search(r"[\u0985-\u09b9]{2,8} (LIMITED|LTD|PLC|COMPANY|BANK)\b", body):
        add("english-caps-garbled-in-bengali", "high", re.search(r"[\u0985-\u09b9]{2,8} (LIMITED|LTD|PLC|COMPANY|BANK)", body).group(0))
    if re.search(r"([\u0980-\u09ff])\1{5,}", body):
        add("repeated-letter-run", "med", re.search(r"([\u0980-\u09ff])\1{5,}", body).group(0)[:20])
    refs = set(re.findall(r"\[\^(\w+)\](?!:)", body)); defs = set(re.findall(r"(?m)^\[\^(\w+)\]:", body))
    if refs - defs:
        add("footnote-undefined", "med", f"{len(refs - defs)} refs without text, e.g. {sorted(refs - defs)[:3]}")
    if defs - refs:
        add("footnote-unused", "low", f"{len(defs - refs)} notes never cited")
    bad = [n for n in set(re.findall(r"\[\[bdlaws-act-(\d+)", body)) if n not in ACT_IDS]
    if bad:
        add("link-to-missing-act", "high", f"bdlaws-act-{bad[0]} (+{len(bad) - 1})")
    if cat == "Laws" and len(parts) > 2 and parts[2].isdigit():
        ty = YEAR.findall(title.translate(BN))
        if ty and int(parts[2]) != int(ty[-1]):
            add("act-year-vs-folder", "med", f"folder {parts[2]} vs title year {ty[-1]}")
    # ---- rules found by reading whole pages
    if re.match(r"(রেজিস্টার্ড নং ডি এ-১|Registered No\.? ?DA-1)\b", title):
        add("title-is-masthead", "high", title[:60])
    if re.match(r"\d{4}-\d\d-\d\d-\d\d-\d\d-\d\d|\d{5,}_|[a-z]{3}\d{6}|[A-Za-z]+\d{4,}[a-z]*\d*$", title):
        add("title-is-filename", "med", title[:60])
    if re.match(r"[\u09be-\u09cd\u09d7\u0981-\u0983]", title):
        add("title-starts-mid-word", "high", title[:50])
    if re.search(r"[A-Za-z]{2,} [\u0980-\u09ff]{1,4} [A-Za-z]{2,}", body):
        add("english-word-converted-as-bengali", "high", re.search(r"[A-Za-z]{2,} [\u0980-\u09ff]{1,4} [A-Za-z]{2,}", body).group(0))
    if "\u2e3b" in body:
        add("stray-em-rule", "low", body.count("\u2e3b"))
    mis = re.findall(r"(?:^|\s)[\u09be-\u09cc\u09d7]\w*", body[:20000])
    if len(mis) >= 5:
        add("bengali-vowel-sign-at-word-start", "high", " ".join(m.strip() for m in mis[:4]))
    if re.search(r"(?m)^\s*\d+\.? <!--n:\([\d০-৯]{3,}\)-->", body) or re.search(r"মূল্য\s*:\s*টাকা", body):
        add("page-furniture-in-list", "med")
    if re.search(r"(?m)^[\d০-৯]{2,5} বাংলাদেশ গেজেট|বাংলাদেশ গেজেট, (অতিরিক্ত|অতিঃ)?,? ?[^\n]{0,40}[\d০-৯]{4}\s*$", body):
        add("gazette-page-header-in-body", "med")
    if cat == "Gazette" and re.match(r"[\d০-৯]{1,5} বাংলাদেশ গেজেট", body.strip()) and n < 3000:
        add("gazette-continuation-fragment", "high", f"{n} chars")
    sm = re.search(r"(\d+) SCOB \[(\d{4})\]", body[:600].translate(BN))
    if cat == "Law Reports" and sm:
        fy = re.search(r"/(\d{4}), issue", rel)
        if fy and fy.group(1) != sm.group(2):
            add("scob-year-mismatch", "med", f"folder {fy.group(1)} vs header {sm.group(2)}")
    if re.search(r"(?m)^(?:\s*\|[^\n]*\|\s*\n){0,1}<table>\s*<tr><td>[^<]{0,40}</td><td>[^<]{0,40}</td><td>[^<]{0,40}</td>", body) and body.count("<tr>") > 3 and n < 6000:
        add("table-fragmented-words", "med")
    if d.get("source_file"):
        add_id = re.search(r"(\d+_\d+)\.pdf", d["source_file"])
        if add_id:
            out.append(("__id__", "", rel, add_id.group(1)))
    return out


def main():
    files = [p for p in SRC.rglob("*.md")]
    print(len(files), "files", flush=True)
    rows, per = [], Counter()
    seen_titles = defaultdict(list)
    with Pool(max(2, os.cpu_count() - 1)) as pool:
        for i, res in enumerate(pool.imap_unordered(scan, files, chunksize=64)):
            rows += res
            if i % 20000 == 0:
                print(i, len(rows), flush=True)
    ids = defaultdict(list)
    keep = []
    for r in rows:
        if r[0] == "__id__":
            ids[r[3]].append(r[2])
        else:
            keep.append(r)
    rows = keep
    dup = 0
    for k, v in ids.items():
        if len(v) > 1:
            for r in sorted(v)[1:]:
                rows.append(("duplicate-source-pdf", "high", r, f"same PDF id {k} as {sorted(v)[0].split('/')[-1][:60]}"))
                dup += 1
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["rule", "severity", "path", "detail"])
        w.writerows(rows)
    c = Counter(r[0] for r in rows)
    print("total defects", len(rows))
    for k, v in c.most_common():
        print(f"{v:8d}  {k}")


if __name__ == "__main__":
    main()
