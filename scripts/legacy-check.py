"""Check the Bijoy conversion against OCR of the same pages: the OCR is the oracle.

usage: legacy-check.py HARVEST_ROOT [N_PAGES] [best]
Samples N pages from legacy PDFs, OCRs them, and reports the character error rate of the converted text against the OCR plus the converted words
that most often have no match in the OCR (systematic converter mistakes show up as the same word again and again).
"""
import csv, os, random, re, subprocess, sys, tempfile
from collections import Counter
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from rapidfuzz.distance import Levenshtein

root = Path(sys.argv[1])
N = int(sys.argv[2]) if len(sys.argv) > 2 else 40
TDIR = [str(Path.home() / "ocr-models" / "best")] if "best" in sys.argv else None
norm = lambda s: re.sub(r"\s+", "", s)


def job(a):
    pdf, page, conv = a
    d = tempfile.mkdtemp(prefix="lc-")
    subprocess.run(["pdftoppm", "-r", "200", "-gray", "-png", "-f", str(page), "-l", str(page), pdf, d + "/p"], check=True, capture_output=True)
    img = next(Path(d).glob("p*.png"))
    cmd = ["tesseract", str(img), "-", "-l", "ben+eng", "--psm", "3"] + (["--tessdata-dir", TDIR[0]] if TDIR else [])
    ocr = subprocess.run(cmd, env=dict(os.environ, OMP_THREAD_LIMIT="1"), capture_output=True, text=True).stdout
    return pdf, page, conv, ocr


if __name__ == "__main__":
    rnd = random.Random(11)
    rows = [r for r in csv.reader(open(root / "_text" / "triage.csv")) if r and r[4] == "legacy" and int(r[2]) >= 1]
    rnd.shuffle(rows)
    work = []
    for r in rows:
        try:
            pages = (root / "_text" / r[0] / (r[1] + ".txt")).read_text(encoding="utf-8").split("\f")
        except OSError:
            continue
        ok = [i for i, p in enumerate(pages) if len(re.findall("[ঀ-৿]", p)) >= 300]
        if ok:
            i = rnd.choice(ok)
            work.append((str(root / r[0] / r[1]), i + 1, pages[i]))
        if len(work) >= N:
            break
    cers, miss = [], Counter()
    with ProcessPoolExecutor(4) as ex:
        for pdf, page, conv, ocr in ex.map(job, work):
            cers.append(Levenshtein.distance(norm(conv), norm(ocr)) / max(len(norm(ocr)), 1))
            ow = set(ocr.split())
            for w in conv.split():
                if len(w) > 2 and w not in ow and re.search("[ঀ-৿]", w):
                    miss[w] += 1
    cers.sort()
    print(f"pages {len(cers)}  mean CER {sum(cers) / len(cers):.3f}  median {cers[len(cers) // 2]:.3f}  p90 {cers[int(len(cers) * 0.9)]:.3f}")
    print("most common converted words absent from the OCR:")
    for w, c in miss.most_common(40):
        print(c, w)
