"""Convert the text-based PDFs' .txt files (from pdf-triage.py) to structured Markdown with bdlaw_scraper.txt_md.

usage: pdf-txt-to-md.py TEXT_ROOT MD_ROOT VAULT_ACTS_DIR   (resumable: an existing .md is skipped; failures go to MD_ROOT/failed.csv)
"""
import csv, json, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

src, out, acts = (Path(a).expanduser() for a in sys.argv[1:4]) if len(sys.argv) > 3 else (None, None, None)
_ctx = {}


def init():
    sys.path.insert(0, "/home/darthdemono/Code/penalcode/src")
    from bdlaw_scraper import txt_md, nasir_md
    from bdlaw_scraper.citations import build_index
    _ctx["m"], _ctx["cidx"], _ctx["stems"] = txt_md, build_index(acts), nasir_md.build_stem_titles(acts)


def one(f: Path):
    rel = f.relative_to(src)
    dest = out / str(rel).removesuffix(".pdf.txt").removesuffix(".txt")
    dest = dest.with_name(dest.name + ".md")
    if dest.exists():
        return str(rel), "skip", ""
    try:
        text, _ = _ctx["m"].convert_text(f.read_text(encoding="utf-8", errors="ignore"), str(rel).removesuffix(".txt"), time.strftime("%Y-%m-%d"), _ctx["cidx"], _ctx["stems"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        return str(rel), "ok", ""
    except Exception as e:
        return str(rel), "failed", repr(e)[:120]


def main():
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(src.rglob("*.txt"))
    st = out / "status.json"
    st.write_text(json.dumps({"state": "running", "todo": len(files), "started": time.strftime("%FT%T")}))
    done = bad = 0
    with open(out / "failed.csv", "a", newline="") as fh, ProcessPoolExecutor(2, initializer=init) as ex:
        w = csv.writer(fh)
        for rel, state, err in ex.map(one, files, chunksize=16):
            done += 1
            if state == "failed":
                bad += 1
                w.writerow([rel, err])
            if done % 250 == 0:
                fh.flush()
                st.write_text(json.dumps({"state": "running", "done": done, "failed": bad, "todo": len(files), "updated": time.strftime("%FT%T")}))
    st.write_text(json.dumps({"state": "done", "done": done, "failed": bad, "updated": time.strftime("%FT%T")}))


if __name__ == "__main__":
    main()
