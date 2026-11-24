"""Fetch bdlaws volume lists and each act's summary page; keep the repealed banner and the volume of every act.

usage: bdlaws-meta.py OUT_DIR   (writes OUT_DIR/meta.jsonl, resumable; one request every 1.5 s, plain http like the scraper)
"""
import json, re, sys, time, urllib.request
from pathlib import Path

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
BASE, UA = "http://bdlaws.minlaw.gov.bd", "Mozilla/5.0 (research crawler)"
last = 0.0


def get(path: str) -> str:
    global last
    for attempt in range(4):
        time.sleep(max(0.0, 1.5 - (time.time() - last)))
        last = time.time()
        try:
            b = urllib.request.urlopen(urllib.request.Request(BASE + path, headers={"User-Agent": UA}), timeout=300).read()
            return (b[: len(b) // 2 * 2].decode("utf-16") if b[:2] in (b"\xff\xfe", b"\xfe\xff") else b.decode("utf-8", "ignore"))
        except Exception as e:
            err = e
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"{path}: {err}")


def strip(h: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h).replace("&nbsp;", " ")).strip()


vols_file = out / "volumes.json"
vols = json.loads(vols_file.read_text()) if vols_file.exists() else {}
for v in range(1, 59):
    if str(v) in vols:
        continue
    html = get(f"/volume-{v}.html")
    vols[str(v)] = sorted({int(n) for n in re.findall(r'href="/act-(?:details-)?(\d+)\.html"', html)})
    vols_file.write_text(json.dumps(vols))
    print("volume", v, len(vols[str(v)]), flush=True)

acts = sorted({n for ns in vols.values() for n in ns})
done = set()
mf = out / "meta.jsonl"
if mf.exists():
    done = {json.loads(l)["act"] for l in mf.open() if l.strip()}
with mf.open("a") as fh:
    for n in acts:
        if n in done:
            continue
        try:
            html = get(f"/act-{n}.html")
        except Exception as e:
            fh.write(json.dumps({"act": n, "error": str(e)[:100]}) + "\n"); fh.flush(); continue
        m = re.search(r'<section class="bt-act-repealed[^"]*">(.*?)</section>', html, re.S)
        fh.write(json.dumps({"act": n, "repealed": bool(m), "note": strip(m.group(1)) if m else ""}, ensure_ascii=False) + "\n")
        fh.flush()
print("done", len(acts))
