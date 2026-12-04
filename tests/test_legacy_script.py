"""The Bijoy converter's English protection only works if the batch script passes it the Latin-font words."""
import csv
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
XML = '<fontspec id="0" size="1" family="ABC+TimesNewRomanPSMT" color="#000"/><text top="1" font="0">FASHION Reg.</text>'


def test_batch_script_keeps_latin_font_words(tmp_path):
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    for name, out in (("pdftotext", "FASHION Reg. Avgvi"), ("pdftohtml", XML)):
        (bin_ / name).write_text(f"#!/bin/sh\nprintf '%s' '{out}'\n")
        (bin_ / name).chmod(0o755)
    out = tmp_path / "out"
    out.mkdir()
    csv.writer((out / "triage.csv").open("w")).writerow(["j", "a.pdf", 1, 1, "legacy"])
    subprocess.run([sys.executable, ROOT / "scripts/pdf-legacy-to-txt.py", tmp_path, out], check=True, env={**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}"})
    text = (out / "j/a.pdf.txt").read_text()
    assert "FASHION Reg." in text and "Avgvi" not in text


def test_overlay_drops_replaced_markdown_and_keeps_old_ocr(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    overlay = __import__("importlib").import_module("legacy-overlay").overlay
    legacy, ocr, md = tmp_path / "l", tmp_path / "o", tmp_path / "md"
    for rel in ("a.pdf", "b.pdf"):
        for path, body in ((legacy / "j" / f"{rel}.txt", "new"), (md / "j" / f"{rel[0]}.md", "old")):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body)
    (tmp_path / "_ocr/j/b.pdf").mkdir(parents=True)
    (tmp_path / "_ocr/j/a.pdf").mkdir()  # read again this round, so the new legacy text still replaces its page
    (tmp_path / "_defects/autopilot").mkdir(parents=True)
    (tmp_path / "_defects/autopilot/ocr-list.csv").write_text("j,a.pdf,1\n")
    (legacy / "legacy.csv").write_text("j,a.pdf,ok,3\nj,b.pdf,ok,3\n")
    assert overlay(tmp_path, legacy, ocr, md) == (1, 1)
    assert not (md / "j/a.md").exists() and (md / "j/b.md").exists() and (legacy / "j/b.pdf.txt.ocr-won").exists()
