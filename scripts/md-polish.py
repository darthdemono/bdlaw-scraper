"""Clean and link the converted Markdown, writing a copy; the source Markdown is never touched.

usage: md-polish.py HARVEST_ROOT [--sources ain,bdcode,...] [--sample N] [--workers W]
Reads  HARVEST_ROOT/_md/<job>/..., writes HARVEST_ROOT/_md-linked/<job>/..., report in HARVEST_ROOT/_polish/polish.csv (rel, status, links, title_changed)
Skipped (not written, listed in the report): bodies with almost no text, and the second legacy encoding that cannot be converted.
Links go to the acts of the vault (~/Documents/Shared/BDLAW/acts): see bdlaw_scraper/linker.py.
"""
import csv, hashlib, json, random, re, sys, time
from multiprocessing import Pool
from pathlib import Path

root = Path(sys.argv[1])
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from bdlaw_scraper.linker import build_acts, link_document
from bdlaw_scraper.polish import better_title, clean_body, gazette_date, other_legacy, strip_ctrl, too_small

MD, OUT, PO = root / "_md", root / "_md-linked", root / "_polish"
VAULT = Path.home() / "Documents/Shared/BDLAW/acts"
KIND = {"dppold": "Gazette notification", "ain": "Law document", "bdcode": "Bangladesh Code", "bb": "Bangladesh Bank circular", "blast": "BLAST", "courts": "Court record", "scob": "Law report (SCOB)", "pakistancode": "Pakistan Code", "bdpil": "Public interest litigation"}
FM = re.compile(r"\A---\n(.*?)\n---\n", re.S)
ACTS = None


def init():
    global ACTS
    ACTS = build_acts(VAULT, PO / "acts-index.json")


def one(arg):
    rel, outrel = arg
    try:
        t = (MD / rel).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return rel, "missing", 0, 0
    m = FM.match(t)
    fm, body = (strip_ctrl(m.group(1)), t[m.end():]) if m else ("", t)
    body = clean_body(body)
    if too_small(body):
        return rel, "skip-small", 0, 0
    if other_legacy(body):
        return rel, "skip-other-encoding", 0, 0
    tm = re.search(r'^title: "(.*)"$', fm, re.M)
    old = tm.group(1).replace('\\"', '"') if tm else ""
    title = better_title(old, body)
    job = rel.split("/")[0]
    if tm:
        fm = fm.replace(tm.group(0), "title: " + json.dumps(title, ensure_ascii=False))
    else:
        fm = "title: " + json.dumps(title, ensure_ascii=False) + "\n" + fm
    extra = [f'source: "{job}"', f'kind: "{KIND.get(job, job)}"']
    gd = gazette_date(body) if job == "dppold" else ""
    if gd:
        extra.append(f'gazette_date: "{gd}"')
    linked, n = link_document(body, ACTS)
    fm = fm.rstrip() + "\n" + "\n".join(x for x in extra if x.split(":")[0] + ":" not in fm)
    dest = OUT / outrel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("---\n" + fm + "\n---\n" + linked, encoding="utf-8")
    return rel, "ok", n, int(title != old)


def main():
    args = sys.argv[2:]
    srcs = args[args.index("--sources") + 1].split(",") if "--sources" in args else [d.name for d in MD.iterdir() if d.is_dir()]
    sample = int(args[args.index("--sample") + 1]) if "--sample" in args else 0
    workers = int(args[args.index("--workers") + 1]) if "--workers" in args else 2
    PO.mkdir(exist_ok=True)
    st = PO / "polish-status.json"
    st.write_text(json.dumps({"state": "listing", "updated": time.strftime("%FT%T")}))
    rels = sorted(str(p.relative_to(MD)) for s in srcs for p in (MD / s).rglob("*.md") if not p.name.startswith("chain-"))
    if sample:
        random.seed(11)
        rels = random.sample(rels, min(sample, len(rels)))
    seen, jobs = set(), []
    for rel in rels:  # the site lowercases addresses: names that differ only by case get a short suffix
        out = rel if rel.lower() not in seen else rel[:-3] + "-" + hashlib.md5(rel.encode()).hexdigest()[:6] + ".md"
        seen.add(rel.lower())
        jobs.append((rel, out))
    build_acts(VAULT, PO / "acts-index.json")
    n = ok = links = 0
    st.write_text(json.dumps({"state": "running", "total": len(rels), "updated": time.strftime("%FT%T")}))
    rep = PO / ("polish-sample.csv" if sample else "polish.csv")
    with Pool(workers, initializer=init) as pool, open(rep, "w", newline="") as fh:
        w = csv.writer(fh)
        for r in pool.imap(one, jobs, chunksize=50):
            w.writerow(r)
            n += 1
            ok += r[1] == "ok"
            links += r[2]
            if n % 2000 == 0:
                fh.flush()
                st.write_text(json.dumps({"state": "running", "done": n, "total": len(rels), "written": ok, "links": links, "updated": time.strftime("%FT%T")}))
    st.write_text(json.dumps({"state": "done", "done": n, "total": len(rels), "written": ok, "links": links, "updated": time.strftime("%FT%T")}))
    print(json.dumps({"done": n, "written": ok, "links": links}))


if __name__ == "__main__":
    main()
