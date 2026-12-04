"""Convert the Bijoy-font ("legacy") PDFs listed in triage.csv to Unicode text, next to the triage .txt files.

usage: pdf-legacy-to-txt.py HARVEST_ROOT OUT_ROOT   (resumable: an existing .txt is skipped; progress in OUT_ROOT/legacy.csv and legacy-status.json)
"""
import csv, json, os, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


def one(a):
    job, rel = a
    from bdlaw_scraper.harvest import bijoy
    dest = out / job / (rel + ".txt")
    if dest.exists() and not os.environ.get("LEGACY_FORCE"):
        return job, rel, "skip", 0
    try:
        raw = subprocess.run(["pdftotext", "-layout", str(root / job / rel), "-"], capture_output=True, text=True, timeout=300).stdout
        xml = subprocess.run(["pdftohtml", "-xml", "-i", "-stdout", "-q", str(root / job / rel)], capture_output=True, text=True, errors="replace", timeout=300).stdout
        txt = bijoy.convert(raw, bijoy.latin_words(xml))  # words printed only in Latin fonts are English, not Bijoy
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(txt, encoding="utf-8")
        return job, rel, "ok", len(txt)
    except Exception as e:
        return job, rel, "error", repr(e)[:80]


def main():
    todo = [(r[0], r[1]) for r in csv.reader(open(out / "triage.csv")) if r and r[4] == "legacy"]
    st = out / "legacy-status.json"
    st.write_text(json.dumps({"state": "running", "todo": len(todo), "started": time.strftime("%FT%T")}))
    n = 0
    with open(out / "legacy.csv", "a", newline="") as fh, ProcessPoolExecutor(2) as ex:
        w = csv.writer(fh)
        for r in ex.map(one, todo, chunksize=16):
            w.writerow(r)
            n += 1
            if n % 500 == 0:
                fh.flush()
                st.write_text(json.dumps({"state": "running", "done": n, "todo": len(todo), "updated": time.strftime("%FT%T")}))
    st.write_text(json.dumps({"state": "done", "done": n, "updated": time.strftime("%FT%T")}))


if __name__ == "__main__":
    main()
