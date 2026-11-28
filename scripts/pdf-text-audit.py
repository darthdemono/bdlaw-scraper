"""Find text-layer PDFs whose Bengali text is defective, so they are OCRed instead of trusted.

usage: pdf-text-audit.py HARVEST_ROOT
Some text layers store vowel signs in visual order (the sign before its consonant) and drop the reph, so words start with a vowel sign
(e.g. a word beginning with the e-kar). Real Bengali never starts a word with a vowel sign; the rate of such words is the defect signal.
Writes OCR_ROOT/text-defects.csv (job, pdf rel, pages, rate); pdf-ocr2.py then queues those PDFs next to the scans.
"""
import csv, sys
from pathlib import Path

root = Path(sys.argv[1])
T, OCR = root / "_text", root / "_ocr"
LO, HI = chr(0x9be), chr(0x9cc)
THRESH = 0.002
out = []
for r in csv.reader(open(T / "triage.csv")):
    if not r or r[4] != "text":
        continue
    try:
        toks = (T / r[0] / (r[1] + ".txt")).read_text(encoding="utf-8").split()
    except OSError:
        continue
    if not toks:
        continue
    k = sum(1 for x in toks if LO <= x[0] <= HI)
    if k / len(toks) > THRESH and k >= 3:
        out.append((r[0], r[1], r[2], round(k / len(toks), 4)))
OCR.mkdir(exist_ok=True)
with open(OCR / "text-defects.csv", "w", newline="") as fh:
    csv.writer(fh).writerows(out)
print(len(out), "defective of", "text PDFs;", sum(int(o[2]) for o in out), "pages")
