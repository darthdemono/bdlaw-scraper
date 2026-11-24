"""Sort every harvested PDF into text-based, garbled-text or scanned; write the text of the good ones to .txt.

usage: pdf-triage.py HARVEST_ROOT OUT_ROOT   (resumable: a PDF already in triage.csv is skipped)
Text-based = pdftotext finds real letters on most pages. Scanned = little or no text layer (OCR later, or never).
Legacy = Bengali typed in a Bijoy/SutonnyMJ font: the text layer is ASCII noise ("evsjv‡`k" for "বাংলাদেশ"), convertible by a Bijoy mapping later.
Garbled = a text layer made of private-use or control characters: treated like a scan.
"""
import csv, json, os, re, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else Path(".")
JOBS = ["ain", "bb", "bdcode", "blast", "dppold", "pakistancode", "scob", "courts", "decision", "bdpil", "nasir", "datagov", "gazette"]
GOOD = re.compile(r"[A-Za-z0-9ঀ-৿؀-ۿ .,;:()'\"‘-”/%\-–—\n]")


def triage(args):
    job, pdf = args
    rel = pdf.relative_to(root / job)
    try:
        pages = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, timeout=60).stdout).group(1))
        txt = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, timeout=300).stdout
    except Exception as e:
        return job, str(rel), 0, 0, "error", 0, repr(e)[:60]
    per_page = txt.split("\f")[:pages] if txt else []
    letters = sum(len(re.findall(r"[^\W\d_]", p)) for p in per_page)
    full = sum(1 for p in per_page if len(re.findall(r"[^\W\d_]", p)) >= 40)
    good = len(GOOD.findall(txt)) / max(len(txt), 1)
    legacy = len(re.findall(r"[\u2020\u2021\u00a8\u00d6\u00d1\u00d3\u00a9\u00a4\u00ce\u203a\u00c5\u00b0\u201e\u00dd\u00d7]", txt)) / max(len(txt), 1)
    if pages and full / pages >= 0.6 and letters / pages >= 150:
        cls = "legacy" if legacy >= 0.012 else ("text" if good >= 0.85 else "garbled")
    else:
        cls = "scan"
    if cls == "text":
        dest = out / job / (str(rel) + ".txt")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(txt, encoding="utf-8")
    return job, str(rel), pages, letters, cls, pdf.stat().st_size, ""


def main():
    out.mkdir(parents=True, exist_ok=True)
    idx = out / "triage.csv"
    done = set()
    if idx.exists():
        done = {(r[0], r[1]) for r in csv.reader(open(idx)) if r}
    todo = [(j, p) for j in JOBS if (root / j).exists() for p in sorted((root / j).rglob("*")) if p.suffix.lower() == ".pdf" and (j, str(p.relative_to(root / j))) not in done]
    status = out / "status.json"
    status.write_text(json.dumps({"state": "running", "todo": len(todo), "started": time.strftime("%FT%T")}))
    n = 0
    with open(idx, "a", newline="") as fh, ProcessPoolExecutor(2) as ex:
        w = csv.writer(fh)
        for r in ex.map(triage, todo, chunksize=8):
            w.writerow(r)
            n += 1
            if n % 200 == 0:
                fh.flush()
                status.write_text(json.dumps({"state": "running", "done": n, "todo": len(todo), "updated": time.strftime("%FT%T")}))
    status.write_text(json.dumps({"state": "done", "done": n, "updated": time.strftime("%FT%T")}))


if __name__ == "__main__":
    main()
