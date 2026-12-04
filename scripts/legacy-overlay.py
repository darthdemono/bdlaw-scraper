"""Make room in a prepared MD_DIR for freshly reconverted legacy text: drop the Markdown it replaces, unless OCR read that file clearly better.

usage: legacy-overlay.py HARVEST_ROOT LEGACY_TEXT OCR_TEXT MD_DIR   (MD_DIR holds hard links: files are unlinked, never rewritten)
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from bdlaw_scraper.fixes import better_reading


def overlay(root, legacy, ocr, md):
    old_ocr = {(r[0], r[1]) for r in csv.reader(open(root / "_ocr/text-defects.csv")) if r} if (root / "_ocr/text-defects.csv").exists() else set()
    listed = root / "_defects/autopilot/ocr-list.csv"  # read again this round: judged against the new text below, not skipped
    again = {(r[0], r[1]) for r in csv.reader(open(listed)) if r} if listed.exists() else set()
    gone = kept = 0
    for r in csv.reader(open(legacy / "legacy.csv")):
        if len(r) < 3 or r[2] == "error":
            continue
        txt = legacy / r[0] / (r[1] + ".txt")
        if not txt.exists():
            continue
        new = ocr / r[0] / (r[1] + ".txt")
        if (r[0], r[1]) in old_ocr or (r[0], r[1]) not in again and (root / "_ocr" / r[0] / r[1]).is_dir() or new.exists() and better_reading(txt.read_text(encoding="utf-8"), new.read_text(encoding="utf-8", errors="ignore")):
            txt.rename(txt.with_name(txt.name + ".ocr-won"))
            kept += 1
            continue
        page = md / r[0] / (r[1].removesuffix(".pdf") + ".md")
        if page.exists():
            page.unlink()
            gone += 1
    return gone, kept


if __name__ == "__main__":
    print("to rebuild %d kept from OCR %d" % overlay(*map(Path, sys.argv[1:5])))
