"""Redo the Bijoy conversion where it is known to be wrong, then rebuild those Markdown files.

usage: legacy-refix.py HARVEST_ROOT AUDIT_CSV
 A. legacy PDFs whose converted text still holds "স্ন" (the l-phala glyph 0xf8 used to print there) or the word "aviv" (Bijoy for ধারা, kept as English): converted again from the PDF
 B. text-layer PDFs whose text is plainly Bijoy ASCII (found by the Markdown audit: Latin-1 noise and 3+ dagger glyphs): their text file is converted in place, the original kept in HARVEST_ROOT/_polish/orig-text
Status in HARVEST_ROOT/_polish/refix-status.json. Resumable: a file already converted is detected by the missing marker and skipped.
"""
import csv, json, os, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

root, audit = Path(sys.argv[1]), Path(sys.argv[2])
T, MD, PO = root / "_text", root / "_md", root / "_polish"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
MARK = chr(0x9b8) + chr(0x9cd) + chr(0x9a8)
# "THE" and "OF" converted as Bengali by the first conversion (English capitals set in a Bijoy font): ঞঐঊ, ওঘ ঞঐঊ, ঙঋ
ENG_AS_BN = [" " + "".join(chr(c) for c in cps) + " " for cps in ((0x99e, 0x990, 0x98a), (0x993, 0x998), (0x999, 0x98b))]
DAG = (chr(0x2020), chr(0x2021))


def md_path(job, rel):
    return MD / job / ((rel[:-4] if rel.endswith(".pdf") else rel) + ".md")


def fixA(a):
    job, rel = a
    from bdlaw_scraper.harvest import bijoy
    dest = T / job / (rel + ".txt")
    try:
        raw = subprocess.run(["pdftotext", "-layout", str(root / job / rel), "-"], capture_output=True, text=True, timeout=300).stdout
        dest.write_text(bijoy.convert(raw), encoding="utf-8")
        md_path(job, rel).unlink(missing_ok=True)
        return job, rel, "A", "ok"
    except Exception as e:
        return job, rel, "A", "error " + repr(e)[:60]


def fixB(a):
    job, rel = a
    from bdlaw_scraper.harvest import bijoy
    src = T / job / (rel + ".txt")
    try:
        t = src.read_text(encoding="utf-8", errors="replace")
        if sum(t.count(d) for d in DAG) < 3:
            return job, rel, "B", "not bijoy"
        keep = PO / "orig-text" / job / (rel + ".txt")
        if not keep.exists():
            keep.parent.mkdir(parents=True, exist_ok=True)
            keep.write_text(t, encoding="utf-8")
        src.write_text(bijoy.convert(t), encoding="utf-8")
        md_path(job, rel).unlink(missing_ok=True)
        return job, rel, "B", "ok"
    except Exception as e:
        return job, rel, "B", "error " + repr(e)[:60]


def has_marker(p):
    try:
        t = p.read_text(encoding="utf-8", errors="replace")
        if os.environ.get("REFIX_ONLY_ENG"):  # second pass: only the English capitals set as Bengali
            return any(w in t for w in ENG_AS_BN)
        return MARK in t or "aviv" in t or any(w in t for w in ENG_AS_BN)
    except OSError:
        return False


def main():
    PO.mkdir(exist_ok=True)
    st = PO / "refix-status.json"
    st.write_text(json.dumps({"state": "scanning", "updated": time.strftime("%FT%T")}))
    legacy = [(r[0], r[1]) for r in csv.reader(open(T / "legacy.csv")) if len(r) > 2 and r[2] == "ok"]
    A = [a for a in legacy if has_marker(T / a[0] / (a[1] + ".txt"))]
    B = []
    for r in ([] if os.environ.get("REFIX_ONLY_ENG") else csv.reader(open(audit))):
        if len(r) >= 8 and float(r[4]) > 0.02 and float(r[2]) < 0.25:
            parts = r[0].split("/", 1)
            B.append((parts[0], parts[1][:-3] + ".pdf"))
    st.write_text(json.dumps({"state": "running", "A": len(A), "B": len(B), "updated": time.strftime("%FT%T")}))
    log = open(PO / "refix.csv", "a", newline="")
    w = csv.writer(log)
    n = 0
    with ProcessPoolExecutor(2) as ex:
        for res in (r for f, L in ((fixA, A), (fixB, B)) for r in ex.map(f, L, chunksize=8)):
            w.writerow(res)
            n += 1
            if n % 500 == 0:
                log.flush()
                st.write_text(json.dumps({"state": "running", "done": n, "A": len(A), "B": len(B), "updated": time.strftime("%FT%T")}))
    log.close()
    st.write_text(json.dumps({"state": "md", "A": len(A), "B": len(B), "updated": time.strftime("%FT%T")}))
    here = Path(__file__).resolve().parent
    rc = subprocess.run(["python3", str(here / "pdf-txt-to-md.py"), str(T), str(MD), str(Path.home() / "Documents/Shared/BDLAW/acts")], stdout=open(PO / "refix-md.log", "a"), stderr=subprocess.STDOUT, env=dict(os.environ, PYTHONPATH=str(here.parent / "src"))).returncode
    st.write_text(json.dumps({"state": "done" if rc == 0 else "failed", "rc": rc, "A": len(A), "B": len(B), "updated": time.strftime("%FT%T")}))


if __name__ == "__main__":
    main()
