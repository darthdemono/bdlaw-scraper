"""OCR the scanned and garbled PDFs listed in triage.csv (Bengali + English) to .txt, smallest first.

usage: pdf-ocr.py HARVEST_ROOT OUT_ROOT   (resumable: an existing .txt is skipped; progress in OUT_ROOT/ocr.csv and ocr-status.json)
Each page: pdftoppm 200 dpi -> tesseract -l ben+eng, one thread per worker. Output pages are joined with a form feed like pdftotext.
"""
import csv, json, os, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
WORKERS = int(os.environ.get("OCR_WORKERS", "3"))


def one(a):
    job, rel, pages = a
    dest = out / job / (rel + ".txt")
    if dest.exists():
        return job, rel, "skip", 0
    tmp = tempfile.mkdtemp(prefix="ocr-", dir=os.environ.get("OCR_TMP", "/tmp"))
    try:
        env = dict(os.environ, OMP_THREAD_LIMIT="1")
        subprocess.run(["pdftoppm", "-r", "200", "-gray", "-png", str(root / job / rel), tmp + "/p"], check=True, timeout=900, capture_output=True)
        texts = []
        for png in sorted(Path(tmp).glob("p*.png")):
            texts.append(subprocess.run(["tesseract", str(png), "-", "-l", "ben+eng"], env=env, capture_output=True, text=True, timeout=600).stdout)
            png.unlink()
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text("\f".join(texts), encoding="utf-8")
        return job, rel, "ok", len(texts)
    except Exception as e:
        return job, rel, "error", repr(e)[:80]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    done = set()
    log = out / "ocr.csv"
    if log.exists():
        done = {(r[0], r[1]) for r in csv.reader(open(log)) if r and r[2] in ("ok", "skip")}
    rows = [(r[0], r[1], int(r[2])) for r in csv.reader(open(out / "triage.csv")) if r and r[4] in ("scan", "garbled")]
    todo = sorted((r for r in rows if (r[0], r[1]) not in done), key=lambda r: r[2])
    st = out / "ocr-status.json"
    st.write_text(json.dumps({"state": "running", "todo": len(todo), "started": time.strftime("%FT%T")}))
    n = 0
    with open(log, "a", newline="") as fh, ProcessPoolExecutor(WORKERS) as ex:
        w = csv.writer(fh)
        for r in ex.map(one, todo, chunksize=1):
            w.writerow(r)
            fh.flush()
            n += 1
            if n % 20 == 0:
                st.write_text(json.dumps({"state": "running", "done": n, "todo": len(todo), "updated": time.strftime("%FT%T")}))
    st.write_text(json.dumps({"state": "done", "done": n, "updated": time.strftime("%FT%T")}))


if __name__ == "__main__":
    main()
