"""Clean, repair, link and file the converted Markdown into the library. The source Markdown is never touched.

usage: md-polish.py HARVEST_ROOT [--sources ain,bdcode,...] [--sample N] [--workers W] [--out NAME]
Reads  HARVEST_ROOT/_md/<job>/...
Writes HARVEST_ROOT/<NAME>/<Category>/<Subtype>/<Year>/<title>.md   (NAME defaults to _library; see bdlaw_scraper/library.py)
Report HARVEST_ROOT/_polish/polish.csv (rel, status, links, out path) and _polish/lint-findings.jsonl (rule counts and examples per document)
Per document: clean (polish.py), repair (lint.py: lists, paragraphs, tables, legacy-font text, running headers, titles), link (linker.py), place (library.py).
Skipped, not written: bodies with almost no text, and the second legacy encoding that cannot be converted (those go to the OCR queue).
"""
import csv, hashlib, json, os, random, re, sys, time
from multiprocessing import Pool
from pathlib import Path

root = Path(sys.argv[1])
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from bdlaw_scraper.fixes import body_date, clean_title, fix_ru, fix_text, language, tidy, with_company, url_title
from bdlaw_scraper.library import place, slug
from bdlaw_scraper.lint import repair
from bdlaw_scraper.linker import build_acts, link_document
from bdlaw_scraper.polish import better_title, clean_body, garbled, bad_gazette_title, gazette_date, gazette_title, other_legacy, strip_ctrl, too_small

MD = root / (sys.argv[sys.argv.index("--md") + 1] if "--md" in sys.argv else "_md")
PO = root / "_polish"
OUTNAME = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "_library"
OUT = root / OUTNAME
VAULT = Path.home() / "Documents/Shared/BDLAW/acts"
KIND = {"dppold": "Gazette notification", "ain": "Law document", "bdcode": "Bangladesh Code", "bb": "Bangladesh Bank circular", "blast": "BLAST", "courts": "Court record", "scob": "Law report (SCOB)", "pakistancode": "Pakistan Code", "bdpil": "Public interest litigation"}
FM = re.compile(r"\A---\n(.*?)\n---\n", re.S)
BN0, BN1 = chr(0x980), chr(0x9ff)
ACTS = None


def fix_text_dates(body: str) -> str:
    return fix_ru(body)


def init():
    global ACTS
    ACTS = build_acts(VAULT, PO / "acts-index.json")


def write_unique(rel_out: str, rel: str, text: str) -> str:
    """create the file; a name already taken by another document gets a short suffix (O_EXCL, so parallel workers cannot clash)"""
    for attempt in (rel_out, rel_out[:-3] + "-" + hashlib.md5(rel.encode()).hexdigest()[:6] + ".md"):
        p = OUT / attempt
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError:
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        return attempt
    return ""


def one(rel):
    try:
        t = (MD / rel).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return rel, "missing", 0, "", {}
    m = FM.match(t)
    fm, body = (strip_ctrl(m.group(1)), t[m.end():]) if m else ("", t)
    body = clean_body(body)
    if too_small(body):
        return rel, "skip-small", 0, "", {}
    if other_legacy(body):
        return rel, "skip-other-encoding", 0, "", {}
    if rel.startswith("dppold/") and garbled(body):
        return rel, "skip-garbled", 0, "", {}
    printed = gazette_date(fix_text_dates(body)) if rel.startswith("dppold/") else ""  # read before the running headers that carry it are removed
    fixed, findings = repair("---\n" + fm + "\n---\n" + fix_text(body), rel)
    m2 = FM.match(fixed)
    fm, body = m2.group(1), fixed[m2.end():]
    tm = re.search(r'^title: (.*)$', fm, re.M)
    title = json.loads(tm.group(1)) if tm and tm.group(1).startswith('"') else (tm.group(1) if tm else "")
    job = rel.split("/")[0]
    new_title = (gazette_title(body) if job == "dppold" else "") or better_title("x" if job == "dppold" and bad_gazette_title(title) else title, body)
    new_title = url_title(new_title, re.sub(r"\A\s*# [^\n]*\n", "", body), rel)
    h1 = re.match(r"\A\s*# ([^\n]*)\n", body)
    if new_title != title and h1 and (job == "dppold" or h1.group(1).strip().casefold() == title.strip().casefold() or sum(c.isalpha() for c in h1.group(1)) < 0.5 * max(len(h1.group(1)), 1)):  # the masthead or court heading is replaced by the real title
        body = re.sub(r"\A\s*# [^\n]*\n", lambda _m: "# " + new_title.replace("\\", "") + "\n", body, count=1)
    gd = (gazette_date(body) or printed or body_date(body)) if job == "dppold" else ""  # the date that files the notice is also recorded on it
    new_title = with_company(clean_title(new_title), body) or new_title
    extra = [f'source: "{job}"', f'kind: "{KIND.get(job, job)}"'] + ([f'gazette_date: "{gd}"'] if gd else [])
    fm = re.sub(r"^title: .*$", lambda _m: "title: " + json.dumps(new_title, ensure_ascii=False), fm, count=1, flags=re.M) if tm else "title: " + json.dumps(new_title, ensure_ascii=False) + "\n" + fm
    folders, name = place(rel, fm + "\n" + "\n".join(extra), new_title, body)
    if job == "dppold" and folders[0] == "Gazette" and (not new_title or new_title.startswith(("তারিখ", "Date")) or sum(BN0 <= c <= BN1 or c.isascii() and c.isalpha() for c in new_title) < 0.6 * len(new_title) or re.match(r"^[0-9_\-]+$", new_title)):
        new_title = f"{folders[-1]} {gd or folders[1]} [{Path(rel).stem}]"
        fm = re.sub(r"^title: .*$", lambda _m: "title: " + json.dumps(new_title, ensure_ascii=False), fm, count=1, flags=re.M)
        name = slug(new_title, rel)
    elif job == "dppold" and folders[0] == "Gazette" and re.search(r"[A-Za-z]{3}", new_title) and len(re.findall(rf"(?<![{BN0}-{BN1}])[{BN0}-{BN1}]{{1,3}}(?![{BN0}-{BN1}])", new_title)) >= 3:  # English capitals read as Bengali letters
        new_title = f"{folders[-1]} {gd or folders[1]} [{Path(rel).stem}]"
        fm = re.sub(r"^title: .*$", lambda _m: "title: " + json.dumps(new_title, ensure_ascii=False), fm, count=1, flags=re.M)
        name = slug(new_title, rel)
    extra += [f'category: "{folders[0]}"', f'subtype: "{" / ".join(folders[1:-1]) if len(folders) > 2 else folders[-1]}"']
    fm = fm.rstrip() + "\n" + "\n".join(x for x in extra if x.split(":")[0] + ":" not in fm)
    lang = "language: " + language(body)
    fm = re.sub(r"^language: .*$", lang, fm, count=1, flags=re.M) if re.search(r"^language: ", fm, re.M) else fm + "\n" + lang
    h = re.match(r"\A\s*# ([^\n]*)\n", body)
    if h and re.search(r"\.pdf$|^\d{2}-\d{2}-\d{4}-|^\d{4}-\d\d-\d\d-|^\d{5,}[_ ]|^[a-z]{3}\d{6}|রেজিস্টার্ড নং|Registered No|<!--", h.group(1)):  # a file name or the masthead as heading
        body = "# " + new_title.replace("\\", "") + "\n" + body[h.end():]
    linked, n = link_document(tidy(body), ACTS)
    out = write_unique("/".join(folders) + "/" + name + ".md", rel, "---\n" + fm + "\n---\n" + linked)
    agg: dict = {}
    for f in findings:
        a = agg.setdefault(f["rule"], {"n": 0, "fixed": 0, "ex": []})
        a["n"] += 1
        a["fixed"] += f["fixed"]
        if len(a["ex"]) < 2:
            a["ex"].append(f["text"])
    return rel, "ok", n, out, agg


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
    build_acts(VAULT, PO / "acts-index.json")
    n = ok = links = 0
    st.write_text(json.dumps({"state": "running", "total": len(rels), "updated": time.strftime("%FT%T")}))
    tag = "-sample" if sample else ""
    with Pool(workers, initializer=init) as pool, open(PO / f"polish{tag}.csv", "w", newline="") as fh, open(PO / f"lint-findings{tag}.jsonl", "w") as lf:
        w = csv.writer(fh)
        for rel, status, nl, out, agg in pool.imap(one, rels, chunksize=40):
            w.writerow([rel, status, nl, out])
            if agg:
                lf.write(json.dumps({"rel": rel, "out": out, "rules": agg}, ensure_ascii=False) + "\n")
            n += 1
            ok += status == "ok"
            links += nl
            if n % 2000 == 0:
                fh.flush()
                lf.flush()
                st.write_text(json.dumps({"state": "running", "done": n, "total": len(rels), "written": ok, "links": links, "updated": time.strftime("%FT%T")}))
    st.write_text(json.dumps({"state": "done", "done": n, "total": len(rels), "written": ok, "links": links, "updated": time.strftime("%FT%T")}))
    print(json.dumps({"done": n, "written": ok, "links": links}))


if __name__ == "__main__":
    main()
