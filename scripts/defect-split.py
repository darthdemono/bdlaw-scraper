#!/usr/bin/env python3
"""Find pages that were split and could be combined (read only). usage: defect-split.py SRC OUT.tsv"""
import re, sys, csv, os, hashlib
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path
SRC = Path(sys.argv[1]); OUT = sys.argv[2]
FM = re.compile(r"\A---\n(.*?)\n---\n", re.S)
HDR = re.compile(r"^[\d০-৯]{1,5} বাংলাদেশ গেজেট|^বাংলাদেশ গেজেট, ?(?:অতিরিক্ত|অতিঃ)?,? ?[^\n]{0,40}[\d০-৯]{4} [\d০-৯]{1,5}")
MAST = re.compile(r"^#? ?(রেজিস্টার্ড নং|Registered No)")
def info(p):
    rel = str(p.relative_to(SRC))
    t = p.read_text(encoding="utf-8", errors="replace")
    m = FM.match(t); fmt = m.group(1) if m else ""; body = t[m.end():] if m else t
    body = re.sub(r"(?m)^# .*\n", "", body, 1).strip()
    g = re.search(r'gazette_date:\s*"?(.*?)"?\s*$', fmt, re.M); ti = re.search(r'title:\s*"?(.*?)"?\s*$', fmt, re.M)
    sf = re.search(r"source_file:\s*(\S+)", fmt)
    return rel, (g.group(1) if g else ""), (ti.group(1) if ti else ""), body[:160], body[-200:], len(body), (sf.group(1) if sf else "")
if __name__ == "__main__":
    files = [p for p in SRC.rglob("*.md")]
    with Pool(6) as pool: rows = pool.map(info, files, chunksize=64)
    out = []
    def near(v):  # drop pages whose length is within 3% of an earlier page: those are copies, not parts
        keep = []
        for x in v:
            if not any(abs(x[3] - y[3]) <= 0.03 * max(x[3], y[3], 1) for y in keep): keep.append(x)
        return keep
    by = defaultdict(list)
    for rel, gd, ti, head, tail, n, sf in rows:
        if rel.startswith("Gazette/") and gd: by[(os.path.dirname(rel), gd)].append((rel, head, tail, n, ti))
    for (d, gd), v in by.items():
        if len(v) < 2: continue
        lens = [x[3] for x in v]
        if len(near(v)) == 1:
            for x in v: out.append(("gazette-pages-same-date-same-folder-near-identical-text", "high", x[0], f"{len(v)} pages dated {gd}, lengths {min(lens)}-{max(lens)}"))
            continue
        g2 = defaultdict(list)
        for x in near(v): g2[re.sub(r"\s+", "", x[4])[:25]].append(x)
        for k, w in g2.items():
            if len(w) > 1:
                for x in w: out.append(("gazette-notice-split-across-pages-same-title-start-different-text", "high", x[0], f"{len(w)} parts dated {gd}, title starts '{x[4][:30]}'"))
    cs = defaultdict(list)
    for rel, gd, ti, head, tail, n, sf in rows:
        if rel.startswith(("Rulings/", "Law Reports/")):
            key = re.sub(r"\s+", " ", ti.lower()).strip()
            if re.search(r"(no\.?|petition|appeal|case)\s*\d+ ?(of|/)\s*\d{4}", key): cs[(os.path.dirname(rel), key)].append((rel, head, tail, n, ti))
    for (d, key), v in cs.items():
        if len(v) < 2: continue
        if len(near(v)) == 1:
            for x in v: out.append(("ruling-pages-same-case-title-near-identical-text", "high", x[0], f"{len(v)} pages titled '{key[:60]}', lengths {min(y[3] for y in v)}-{max(y[3] for y in v)}"))
        else:
            for x in near(v): out.append(("ruling-case-split-across-pages-same-title-different-text", "high", x[0], f"{len(near(v))} parts titled '{key[:60]}'"))
    # 4 pages cut at a page boundary: the next sibling begins where this body stops (page-numbered Bangladesh Code parts)
    for rel, gd, ti, head, tail, n, sf in rows:
        if re.search(r"[ -]page-\d+-\d+\.md$", rel): out.append(("act-file-is-one-page-range-of-a-larger-act", "high", rel, "filename carries page-N-M"))
        if re.search(r"-(ka|kha|ga|gha)\.md$", rel): out.append(("act-file-is-numbered-ka-kha-part", "med", rel, "filename ends with ka/kha"))
        if "!--n" in rel or "<!--n:" in ti: out.append(("page-title-contains-leaked-list-marker-comment", "high", rel, ti[:70]))
    with open(OUT, "w", newline="") as f:
        w = csv.writer(f, delimiter="\t"); w.writerow(["rule", "severity", "path", "detail"]); w.writerows(out)
    from collections import Counter
    for k, n in Counter(r[0] for r in out).most_common(): print(f"{n:7} {k}")
