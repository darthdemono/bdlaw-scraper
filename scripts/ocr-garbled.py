#!/usr/bin/env python3
"""Re-read by OCR the source PDFs of pages that are still unreadable, without touching _text or _md.

usage: ocr-garbled.py select HARVEST_ROOT LIBRARY LIST.csv            pages above the garble threshold -> their PDFs, smallest first
       ocr-garbled.py apply  HARVEST_ROOT LIST.csv TEXT_OUT MD_DIR    keep an OCR reading only when clearly better; remove that Markdown in MD_DIR so it is rebuilt
"""
import csv, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from bdlaw_scraper.fixes import better_reading, garble

THRESHOLD = 0.08
mode, root = sys.argv[1], Path(sys.argv[2])
csv.field_size_limit(10**9)


def select(library: Path, dest: str):
    pages = {(r[0], r[1]): int(r[2]) for r in csv.reader(open(root / "_text" / "triage.csv")) if len(r) > 2 and r[2].isdigit()}
    chosen = {}
    for p in library.rglob("*.md"):
        t = p.read_text(encoding="utf-8", errors="replace")
        head, _, body = t.partition("\n---\n")
        m = re.search(r'(?m)^source_file:\s*"?([^"\n]+?)"?\s*$', head)
        if not m or garble(body) <= THRESHOLD:
            continue
        job, _, rel = m.group(1).partition("/")
        if (job, rel) in pages:
            chosen[job, rel] = pages[job, rel]
    with open(dest, "w", newline="") as fh:
        csv.writer(fh).writerows(sorted(((j, r, n) for (j, r), n in chosen.items()), key=lambda x: x[2]))
    print("pdfs", len(chosen), "pages", sum(chosen.values()))


def reading(job, rel, n, version):
    recs = {}
    for f in (root / "_ocr" / job / rel).glob("*.jsonl"):
        for line in f.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("cfg") == version and r.get("flag") != "error":
                recs[r["p"]] = r["text"]
    return "\f".join(recs[p] for p in range(1, n + 1)) if all(p in recs for p in range(1, n + 1)) else None


def apply(listing: str, out: Path, md: Path):
    version = json.loads((root / "_ocr" / "config.json").read_text())["version"]
    took = kept = missing = 0
    out.mkdir(parents=True, exist_ok=True)
    for job, rel, n in csv.reader(open(listing)):
        new = reading(job, rel, int(n), version)
        if new is None:
            missing += 1
            continue
        page = md / job / (rel.removesuffix(".pdf") + ".md")
        old = next((f.read_text(encoding="utf-8", errors="replace") for f in (page, root / "_text" / job / (rel + ".txt")) if f.exists()), "")
        if not better_reading(old.split("\n---\n", 1)[-1], new):
            kept += 1
            continue
        dest = out / job / (rel + ".txt")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(new, encoding="utf-8")
        page.unlink(missing_ok=True)
        took += 1
    print("ocr reading taken", took, "old text kept", kept, "incomplete", missing)


if mode == "select":
    select(Path(sys.argv[3]), sys.argv[4])
else:
    apply(sys.argv[3], Path(sys.argv[4]), Path(sys.argv[5]))
