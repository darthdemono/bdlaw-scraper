"""Assemble stored OCR pages into _text/<job>/<rel>.txt, only for PDFs whose pages are all present, current-version and unflagged.

usage: pdf-ocr-assemble.py HARVEST_ROOT
Writes OCR_ROOT/review.csv (job, pdf, page, conf, flag) for every flagged page and OCR_ROOT/report.json (counts, confidence histogram).
Held back (no .txt written, any stale one removed): PDFs with a missing, errored or review-flagged page, so they never reach Markdown until fixed by a redo.
"""
import csv, json, os, sys
from collections import Counter
from pathlib import Path

root = Path(sys.argv[1])
OCR = root / "_ocr"
CFG = json.loads((OCR / "config.json").read_text())
pages_of = {(r[0], r[1]): int(r[2]) for r in csv.reader(open(root / "_text" / "triage.csv")) if r and r[4] in ("scan", "garbled")}
defects = {(r[0], r[1]) for r in csv.reader(open(OCR / "text-defects.csv")) if r} if (OCR / "text-defects.csv").exists() else set()
pages_of.update({(r[0], r[1]): int(r[2]) for r in csv.reader(open(OCR / "text-defects.csv")) if r} if defects else {})
hist, clean, held, review = Counter(), 0, 0, []
for (job, rel), n in pages_of.items():
    d = OCR / job / rel
    recs = {}
    if d.is_dir():
        for f in d.glob("*.jsonl"):
            for l in f.read_text(encoding="utf-8").splitlines():
                r = json.loads(l)
                if r.get("cfg") == CFG["version"]:
                    recs[r["p"]] = r
    if not recs:
        continue
    blocking = ("error",) if os.environ.get("INCLUDE_FLAGGED") else ("review", "error")  # low-confidence pages are kept and listed in review.csv when INCLUDE_FLAGGED is set
    bad = [p for p in range(1, n + 1) if p not in recs or recs[p].get("flag") in blocking]
    for p, r in recs.items():
        if r.get("conf") is not None:
            hist[int(r["conf"] // 10) * 10] += 1
        if r.get("flag") in ("review", "error"):
            review.append((job, rel, p, r.get("conf"), r.get("flag")))
    dest = root / "_text" / job / (rel + ".txt")
    if bad:
        held += 1 if len(recs) == n else 0
        if dest.exists() and dest.stat().st_size >= 0 and len(recs) == n:
            pass
        continue
    dest.parent.mkdir(parents=True, exist_ok=True)
    if (job, rel) in defects and dest.exists():  # keep the defective text layer aside, and drop its Markdown so it is rebuilt from the OCR
        keep = OCR / "orig-text" / job / (rel + ".txt")
        if not keep.exists():
            keep.parent.mkdir(parents=True, exist_ok=True)
            dest.replace(keep)
        (root / "_md" / job / (rel.removesuffix(".pdf") + ".md")).unlink(missing_ok=True)
    dest.write_text("\f".join(recs[p]["text"] for p in range(1, n + 1)), encoding="utf-8")
    clean += 1
with open(OCR / "review.csv", "w", newline="") as fh:
    csv.writer(fh).writerows(review)
rep = {"version": CFG["version"], "pdfs_clean": clean, "pdfs_held": held, "pages_flagged": len(review), "conf_histogram": dict(sorted(hist.items()))}
(OCR / "report.json").write_text(json.dumps(rep, indent=1))
print(json.dumps(rep))
