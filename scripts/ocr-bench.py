"""Benchmark OCR settings against pages whose text layer is known: render a text PDF page, degrade it like a scan, OCR it, measure character error rate.

usage: ocr-bench.py HARVEST_ROOT OUT_JSON [N_PAGES]
Ground truth = the triage .txt (pdftotext of a Unicode text PDF). Column order can differ from OCR order, so absolute error is pessimistic; the comparison between settings is what matters.
"""
import csv, io, json, os, random, re, subprocess, sys, tempfile, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image, ImageFilter
import numpy as np
from rapidfuzz.distance import Levenshtein

root, outp = Path(sys.argv[1]), Path(sys.argv[2])
N = int(sys.argv[3]) if len(sys.argv) > 3 else 24
BEST = str(Path.home() / "ocr-models" / "best")
CONFIGS = [  # name, tessdata dir or None, dpi, psm
    ("fast-200-p3", None, 200, 3), ("fast-300-p3", None, 300, 3),
    ("best-200-p3", BEST, 200, 3), ("best-300-p3", BEST, 300, 3), ("best-200-p4", BEST, 200, 4),
]
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from bdlaw_scraper.harvest import bijoy

norm = lambda s: re.sub(r"\s+", "", s)
# these text layers store vowel signs in visual order (the sign before its consonant); put them in logical order so the truth is real Bengali
fix = lambda s: " ".join(bijoy._rearrange(w) for w in s.split())
BN = re.compile("[ঀ-৿]")


def pick():
    rnd = random.Random(7)
    rows = [r for r in csv.reader(open(root / "_text" / "triage.csv")) if r and r[4] == "text" and r[0] in ("dppold", "ain", "bdcode", "courts") and 1 <= int(r[2]) <= 40]
    rnd.shuffle(rows)
    out = []
    for r in rows:
        txt = root / "_text" / r[0] / (r[1] + ".txt")
        try:
            pages = txt.read_text(encoding="utf-8").split("\f")
        except OSError:
            continue
        toks = " ".join(pages).split()
        if not toks or sum(1 for x in toks if chr(0x9be) <= x[0] <= chr(0x9cc)) / len(toks) > 0.0003:
            continue  # clean text layers only: the truth must be real Bengali
        ok = [i for i, p in enumerate(pages) if len(BN.findall(p)) >= 500]
        if ok:
            i = rnd.choice(ok)
            out.append((str(root / r[0] / r[1]), i + 1, norm(fix(pages[i]))))
        if len(out) >= N:
            break
    return out


def degrade(png, dpi):
    im = Image.open(png).convert("L")
    w, h = im.size
    s = dpi / 300
    im = im.resize((int(w * s), int(h * s)), Image.LANCZOS).rotate(0.4, expand=True, fillcolor=255)
    a = np.asarray(im, dtype=np.float32) + np.random.default_rng(1).normal(0, 10, (im.size[1], im.size[0]))
    im = Image.fromarray(np.clip(a, 0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(0.6))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=50)
    return Image.open(io.BytesIO(b.getvalue()))


def task(a):
    (pdf, page, truth), (name, tdir, dpi, psm) = a
    tmp = tempfile.mkdtemp(prefix="bench-")
    subprocess.run(["pdftoppm", "-r", "300", "-gray", "-png", "-f", str(page), "-l", str(page), pdf, tmp + "/p"], check=True, capture_output=True)
    src = next(Path(tmp).glob("p*.png"))
    img = tmp + "/in.png"
    degrade(src, dpi).save(img)
    base = tmp + "/o"
    cmd = ["tesseract"] + (["--tessdata-dir", tdir] if tdir else []) + [img, base, "-l", "ben+eng", "--psm", str(psm), "txt", "tsv"]
    t = time.time()
    subprocess.run(cmd, env=dict(os.environ, OMP_THREAD_LIMIT="1"), capture_output=True, timeout=900)
    dt = time.time() - t
    txt = open(base + ".txt", encoding="utf-8").read()
    cf = [float(l.split("\t")[10]) for l in open(base + ".tsv", encoding="utf-8").read().splitlines()[1:] if l.split("\t")[0] == "5" and float(l.split("\t")[10]) >= 0]
    conf = sum(cf) / len(cf) if cf else 0
    got = norm(txt)
    cer = Levenshtein.distance(truth, got) / max(len(truth), 1)
    return name, Path(pdf).name, page, round(cer, 4), round(dt, 1), round(conf, 1)


if __name__ == "__main__":
    pages = pick()
    jobs = [(p, c) for c in CONFIGS for p in pages]
    res = []
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(task, jobs, chunksize=1):
            res.append(r)
    outp.write_text(json.dumps(res))
    for name, *_ in CONFIGS:
        rs = [r for r in res if r[0] == name]
        print(f"{name:14s} pages {len(rs)}  mean CER {sum(r[3] for r in rs) / len(rs):.3f}  median {sorted(r[3] for r in rs)[len(rs) // 2]:.3f}  s/page {sum(r[4] for r in rs) / len(rs):.1f}  conf {sum(r[5] for r in rs) / len(rs):.1f}")
