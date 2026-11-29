"""Finish the harvest without a babysitter: waits for each stage, then runs the next.

usage: harvest-chain.py HARVEST_ROOT
 0. (CHAIN_SKIP_LEGACY=1 skips step 1) waits for the running OCR unit (CHAIN_OCR_UNIT) to end, then runs the OCR once more so PDFs queued meanwhile are done too
 1. waits for the Bijoy conversion (_text/legacy-status.json state done), removes the Markdown of every legacy file, runs pdf-txt-to-md.py
 2. waits for the OCR (_ocr/status.json state done), runs pdf-ocr-assemble.py with INCLUDE_FLAGGED=1 (low-confidence pages stay listed in _ocr/review.csv), runs pdf-txt-to-md.py again
 Progress and terminal state in HARVEST_ROOT/chain-status.json. Re-running it is safe; each stage is resumable.
"""
import csv, json, os, subprocess, sys, time
from pathlib import Path

root = Path(sys.argv[1])
here = Path(__file__).resolve().parent
ENV = dict(os.environ, PYTHONPATH=str(here.parent / "src"))
ACTS = str(Path.home() / "Documents/Shared/BDLAW/acts")
st = root / "chain-status.json"


def put(stage, state, **kw):
    st.write_text(json.dumps({"stage": stage, "state": state, "updated": time.strftime("%FT%T"), **kw}))


def js(p):
    try:
        return json.loads(Path(p).read_text())
    except Exception:
        return {}


def wait(path, what):
    while js(path).get("state") != "done":
        put("waiting for " + what, "waiting")
        time.sleep(120)


def run(cmd, log, **env):
    with open(log, "a") as fh:
        return subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, env=dict(ENV, **env)).returncode


def md(tag):
    put("markdown " + tag, "running")
    rc = run(["python3", str(here / "pdf-txt-to-md.py"), str(root / "_text"), str(root / "_md"), ACTS], root / "_md" / ("chain-md-%s.log" % tag))
    if rc:
        put("markdown " + tag, "failed", rc=rc)
        sys.exit(rc)


def unit_active(unit):
    return subprocess.run(["systemctl", "--user", "is-active", unit], capture_output=True, text=True).stdout.strip() == "active"


def main():
    n = 0
    if not os.environ.get("CHAIN_SKIP_LEGACY"):  # the first run rebuilt the legacy Markdown; later runs only continue with the OCR
        wait(root / "_text" / "legacy-status.json", "legacy conversion")
        for r in csv.reader(open(root / "_text" / "legacy.csv")):
            if len(r) > 2 and r[2] == "ok":
                p = root / "_md" / r[0] / ((r[1][:-4] if r[1].endswith(".pdf") else r[1]) + ".md")
                if p.exists():
                    p.unlink()
                    n += 1
        md("legacy")
    while unit_active(os.environ.get("CHAIN_OCR_UNIT", "bdlaw-harvest-ocr3")):
        put("waiting for the running OCR unit", "waiting")
        time.sleep(120)
    put("OCR pass for the PDFs added since (resumable, the rest is skipped)", "running")
    rc = run(["nice", "-n", "8", "python3", str(here / "pdf-ocr2.py"), str(root), "--workers", "4"], root / "_ocr" / "chain-ocr-extra.log", OCR_TMP=str(root / "_ocrtmp"))
    if rc:
        put("OCR extra pass", "failed", rc=rc)
        sys.exit(rc)
    wait(root / "_ocr" / "status.json", "OCR")
    put("assemble", "running")
    rc = run(["python3", str(here / "pdf-ocr-assemble.py"), str(root)], root / "_ocr" / "chain-assemble.log", INCLUDE_FLAGGED="1")
    if rc:
        put("assemble", "failed", rc=rc)
        sys.exit(rc)
    md("ocr")
    put("all", "done", legacy_md_rebuilt=n, report=js(root / "_ocr" / "report.json"))


if __name__ == "__main__":
    main()
