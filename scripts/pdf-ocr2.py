"""OCR with a quality gate, a per-page store and targeted redo. Replaces pdf-ocr.py.

usage: pdf-ocr2.py HARVEST_ROOT [--sample N] [--workers W]
  Reads OCR_ROOT/config.json (engine settings, thresholds, version). Work unit = a chunk of pages of one PDF.
  Every page is stored with its confidence in OCR_ROOT/<job>/<pdf rel>/<first>-<last>.jsonl (written atomically per chunk), never straight into _text.
  A page under the ok threshold is retried with the retry settings; the better of the two is kept; still under the low threshold = flagged for review.
  Resumable and version-aware: a page stored under an older config version is redone, a page stored under the current one is skipped.
  --sample N : do a stratified sample of N pages first (to inspect before the long run) and stop.
Assembly into _text is a separate step (pdf-ocr-assemble.py), so nothing reaches Markdown unchecked.
"""
import csv, json, os, random, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

root = Path(sys.argv[1])
OCR = root / "_ocr"
CFG = json.loads((OCR / "config.json").read_text())
CHUNK = 10


def tsv_text(tsv):
    lines, confs, cur, last = [], [], [], None
    for row in tsv.splitlines()[1:]:
        f = row.split("\t")
        if len(f) < 12 or f[0] != "5" or not f[11].strip():
            continue
        key = (f[2], f[3], f[4])
        if last is not None and key != last:
            lines.append(" ".join(cur))
            if key[:2] != last[:2]:
                lines.append("")
            cur = []
        cur.append(f[11].strip())
        last = key
        c = float(f[10])
        if c >= 0:
            confs.append(c)
    if cur:
        lines.append(" ".join(cur))
    return "\n".join(lines), confs


def ocr_image(img, s):
    base = img[:-4]
    cmd = ["tesseract"] + (["--tessdata-dir", os.path.expanduser(s["tessdir"])] if s.get("tessdir") else []) + [img, base, "-l", "ben+eng", "--psm", str(s["psm"]), "txt", "tsv"]
    subprocess.run(cmd, env=dict(os.environ, OMP_THREAD_LIMIT="1"), capture_output=True, timeout=900)
    txt, confs = tsv_text(open(base + ".tsv", encoding="utf-8").read())
    mean = sum(confs) / len(confs) if confs else None
    return txt, mean, len(confs)


def render(pdf, page, dpi, d):
    subprocess.run(["pdftoppm", "-r", str(dpi), "-gray", "-png", "-f", str(page), "-l", str(page), str(pdf), d + "/r"], check=True, capture_output=True, timeout=300)
    return str(next(Path(d).glob("r*.png")))


def prep(img):
    from PIL import Image, ImageFilter, ImageOps
    im = ImageOps.autocontrast(Image.open(img).convert("L"), cutoff=1).filter(ImageFilter.MedianFilter(3))
    out = img[:-4] + "-prep.png"
    im.save(out)
    return out


def do_page(pdf, page):
    d = tempfile.mkdtemp(prefix="ocr-", dir=os.environ.get("OCR_TMP", "/tmp"))
    try:
        P, R = CFG["primary"], CFG["retry"]
        img = render(pdf, page, P["dpi"], d)
        txt, conf, n = ocr_image(img, P)
        rec = {"p": page, "text": txt, "conf": conf, "words": n, "cfg": CFG["version"], "pass": 1}
        if n == 0:
            rec["flag"] = "blank"
        elif conf < CFG["ok"]:
            for f in Path(d).glob("*"):
                f.unlink()
            img2 = render(pdf, page, R["dpi"], d)
            if R.get("prep"):
                img2 = prep(img2)
            t2, c2, n2 = ocr_image(img2, R)
            rec["pass1_conf"] = conf
            if c2 is not None and c2 > conf:
                rec.update(text=t2, conf=c2, words=n2, **{"pass": 2})
            if rec["conf"] < CFG["low"]:
                rec["flag"] = "review"
        return rec
    except Exception as e:
        return {"p": page, "text": "", "conf": None, "words": 0, "cfg": CFG["version"], "flag": "error", "err": repr(e)[:100]}
    finally:
        shutil.rmtree(d, ignore_errors=True)


def chunk_task(a):
    job, rel, first, last = a
    dest = OCR / job / rel / f"{first}-{last}.jsonl"
    dest.parent.mkdir(parents=True, exist_ok=True)
    recs = [do_page(root / job / rel, p) for p in range(first, last + 1)]
    tmp = dest.with_suffix(".tmp")
    tmp.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in recs) + "\n", encoding="utf-8")
    tmp.rename(dest)
    return job, rel, first, last, sum(1 for r in recs if r.get("flag") in ("review", "error"))


def current(job, rel):
    """pages already stored under the current config version"""
    have = set()
    d = OCR / job / rel
    if d.is_dir():
        for f in d.glob("*.jsonl"):
            for l in f.read_text(encoding="utf-8").splitlines():
                r = json.loads(l)
                if r.get("cfg") == CFG["version"]:
                    have.add(r["p"])
    return have


def build_tasks():
    rows = [(r[0], r[1], int(r[2])) for r in csv.reader(open(root / "_text" / "triage.csv")) if r and r[4] in ("scan", "garbled")]
    if "--list" in sys.argv:  # only these PDFs (job, pdf, pages)
        rows = []
        with open(sys.argv[sys.argv.index("--list") + 1]) as fh:
            rows = [(r[0], r[1], int(r[2])) for r in csv.reader(fh) if r]
    elif (OCR / "text-defects.csv").exists():  # text layers with visual-order vowel signs and dropped reph: OCR is more faithful
        rows += [(r[0], r[1], int(r[2])) for r in csv.reader(open(OCR / "text-defects.csv")) if r]
    rows.sort(key=lambda r: r[2])  # smallest PDFs first, in order, so whole PDFs complete early and can be assembled
    tasks = []
    for job, rel, pages in rows:
        have = current(job, rel)
        p = 1
        while p <= pages:
            last = min(p + CHUNK - 1, pages)
            if not all(q in have for q in range(p, last + 1)):
                tasks.append((job, rel, p, last))
            p = last + 1
    return tasks


def main():
    workers = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 4
    tasks = build_tasks()
    if "--sample" in sys.argv:
        random.Random(3).shuffle(tasks)
        n = int(sys.argv[sys.argv.index("--sample") + 1])
        tasks = [(j, r, f, min(f + 0, l)) for j, r, f, l in tasks[:n]]  # one page per sampled chunk
    st = OCR / ("status-list.json" if "--list" in sys.argv else "status.json")
    st.write_text(json.dumps({"state": "running", "chunks": len(tasks), "started": time.strftime("%FT%T"), "version": CFG["version"]}))
    done = flagged = 0
    with ProcessPoolExecutor(workers) as ex:
        for r in ex.map(chunk_task, tasks, chunksize=1):
            done += 1
            flagged += r[4]
            if done % 10 == 0:
                st.write_text(json.dumps({"state": "running", "chunks": len(tasks), "done": done, "flagged": flagged, "updated": time.strftime("%FT%T"), "version": CFG["version"]}))
    st.write_text(json.dumps({"state": "done", "chunks": len(tasks), "done": done, "flagged": flagged, "updated": time.strftime("%FT%T"), "version": CFG["version"]}))


if __name__ == "__main__":
    main()
