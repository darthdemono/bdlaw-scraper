#!/usr/bin/env python3
"""defect-report.py IN.tsv OUT.md OUT-urls.tsv : group a defect-scan TSV into a readable report and add review-site URLs."""
import csv, re, sys, random, urllib.parse
from collections import defaultdict
md, outtsv, *srcs = sys.argv[1:]
BASE = "http://127.0.0.1:8090"
WHAT = {
 "duplicate-source-pdf": "Same source PDF published as several pages (upload_file and bgpress copies, or hash-suffixed twins).",
 "page-furniture-in-list": "Page numbers, prices ('মূল্য: টাকা') or 3-digit counters captured as list items.",
 "english-word-converted-as-bengali": "English words inside Bengali gazettes run through the legacy converter ('Code ড়ভ Criminal' for 'of', 'ধহফ' for 'and').",
 "gazette-undated": "Gazette filed under Undated: no usable publication date.",
 "title-is-filename": "Title is a generic label plus a raw PDF id ('Other Gazette Items Undated [50437_62582]') or a file name.",
 "title-truncated": "Title cut off with an ellipsis mid-sentence.",
 "title-all-caps": "Title is an all-caps shout, often with Bengali garbage mixed in.",
 "wall-of-text": "A single line of 3,000+ characters: paragraph breaks lost.",
 "gazette-page-header-in-body": "Gazette running header ('৫০৮৬ বাংলাদেশ গেজেট, অতিরিক্ত ...') left inside the body.",
 "year-no-date": "Filed under a year folder while gazette_date is empty: the year came from a number in the text.",
 "raw-html": "Raw HTML tags (font, span, div, br) in the body.",
 "bengali-vowel-sign-at-word-start": "Bengali text with vowel signs at the start of words ('াম িচ'): Bijoy order not repaired.",
 "legacy-span-dropped": "Legacy-font spans replaced by [...] placeholders: text lost.",
 "title-is-masthead": "Title is the gazette masthead 'রেজিস্টার্ড নং ডি এ-১' instead of the subject.",
 "list-gap": "Numbered list skips numbers (items missing).",
 "repeated-line": "The same line repeated four or more times.",
 "list-starts-late": "Numbered list starts at 2-5: the first items are missing.",
 "title-starts-mid-word": "Title starts mid-word with a vowel sign ('িল ২০২৮ ...'): the cut fell inside a word.",
 "unbalanced-brackets": "Many paragraphs with unmatched parentheses.",
 "stray-hash": "A stray '#' or '(#' left in text.",
 "table-fragmented-words": "Table with one word per cell: a text line was split into cells.",
 "dot-leaders": "Dot, underscore or dash leaders left as text.",
 "scob-year-mismatch": "SCOB case filed under one year while its running header says another.",
 "title-footnote-mark": "Title carries a footnote mark or a running-header prefix ('5 SCOB [2015] AD ...').",
 "stray-em-rule": "Stray '⸻' characters in statute text.",
 "heading-is-paragraph": "A heading line longer than 200 characters.",
 "empty-heading": "Empty heading line.",
 "js-placeholder-text": "'undefined', 'null' or 'NaN' in the body.",
 "table-malformed": "Table with empty rows or a header and too few cells.",
 "body-near-empty": "Body under 300 characters.",
 "heading-flood": "Most lines are headings.",
 "legacy-font-garbage": "Runs of legacy glyphs (©©¼ ¶·² ...) on the page.",
 "future-year-folder": "Gazette filed under a future year (2028, 2031, 2034): a tenure end, service number or plot number read as the year.",
 "title-no-letters": "Title has no letters (numbers or punctuation only).",
 "running-header": "'Page N of M' left in the body.",
 "title-missing": "No title.",
 "gazette-filed-under-act-year": "Gazette filed under the year in an act's name ('Partnership Act, 1932' in 1932, 'Companies Act 1994' in 1994): the year is a case or act number, not a publication date.",
 "search-identical-title": "Search shows the same title for 10+ different pages: results cannot be told apart.",
 "search-empty-snippet": "Search result with no usable snippet.",
 "search-title-too-long": "Search result title over 150 characters.",
 "english-caps-garbled-in-bengali": "Company name in English capitals rendered as Bengali letters ('ডওগঅ LIMITED').",
 "repeated-letter-run": "One Bengali letter repeated 6+ times ('থথথথথথথ'): a separator line decoded as text.",
 "act-running-title-in-body": "Act page with a running title and page number ('72 Foreign Marriage Act, 1903') inside the text.",
 "act-year-vs-folder": "Act filed under a year folder that differs from the year in its title.",
 "footnote-unused": "Footnote text that no reference points to.",
 "footnote-undefined": "Footnote reference with no footnote text.",
 "link-to-missing-act": "Link to an act number that does not exist in the library.",
 "title-too-long": "Title over 180 characters.",
}
rows = []
for s in srcs:
    for r in csv.DictReader(open(s), delimiter="\t"):
        if "path" not in r:  # search rows carry a url
            r["path"] = r.pop("url")
        if "acts" in s and not r["path"].startswith("http"):
            r["path"] = "ACTS:" + r["path"]
        rows.append(r)
def url(p):
    if p.startswith("http"):
        return p
    if p.startswith("ACTS:"):
        return BASE + "/acts/" + urllib.parse.quote(p[5:-3])
    segs = [re.sub(r"\s+", "-", s) for s in p[:-3].split("/")]
    return BASE + "/library/" + "/".join(urllib.parse.quote(s) for s in segs)
by = defaultdict(list)
BN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
for r in rows:
    if r["rule"] == "year-no-date":  # the year in the folder is the year in the act's name, not a publication date
        m = re.search(r"folder (\d{4})", r["detail"])
        if m and re.search(r"(act|ordinance|order|আইন|অধ্যাদেশ|আদেশ)[^0-9]{0,6}" + m.group(1), r["path"].split("/")[-1].translate(BN), re.I):
            r["rule"], r["severity"] = "gazette-filed-under-act-year", "high"
    r["url"] = url(r["path"])
    by[r["rule"]].append(r)
with open(outtsv, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, delimiter="\t")
    w.writerow(["rule", "severity", "url", "detail"])
    for r in sorted(rows, key=lambda r: (r["rule"], r["path"])):
        w.writerow([r["rule"], r["severity"], r["url"], r["detail"]])
random.seed(1)
docs = len({r["path"] for r in rows})
out = ["# Library defects found by scan (03-12-2026)", "",
       f"{len(rows):,} defects on {docs:,} distinct pages or search entries (library 113,787 pages, acts 1,607, search 115,396), {len(by)} defect types. Found only, nothing fixed. Full list with one URL per defect: `{outtsv}`. Server: `http://127.0.0.1:8090`.", "",
       "| # | Defect type | Count | What the reader sees |", "|---|---|---|---|"]
order = sorted(by, key=lambda k: -len(by[k]))
for i, k in enumerate(order, 1):
    out.append(f"| {i} | {k} | {len(by[k]):,} | {(WHAT.get(k) or k.replace('-', ' ').replace('_', ' ').capitalize() + '. Example detail: ' + (by[k][0].get('detail') or '')[:90])} |")
for k in order:
    v = by[k]
    out += ["", f"## {k} ({len(v):,})", "", (WHAT.get(k) or k.replace("-", " ").capitalize() + "."), ""]
    for r in random.sample(v, min(12, len(v))):
        out.append(f"- {r['url']}" + (f" ({r['detail'][:70]})" if r["detail"] else ""))
open(md, "w", encoding="utf-8").write("\n".join(out) + "\n")
print(len(rows), docs, len(by))
