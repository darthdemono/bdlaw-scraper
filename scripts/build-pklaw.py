"""Number the converted nasir acts pklaw-act-N (oldest first), write them by year, and link them to each other and to bdlaws.

usage: build-pklaw.py STAGE_DIR OUT_DIR BDLAWS_ACTS_DIR
Serial: enacted_at, else Jan 1 of the act year, else the year in the title; ties by title. Also writes pklaw-index.csv.
"""
import csv, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bdlaw_scraper.citations import build_index
from bdlaw_scraper.nasir_md import build_stem_titles, link_cites

stage, out, bd = (Path(a).expanduser() for a in sys.argv[1:4])
rows = []
for p in stage.rglob("*.md"):
    t = p.read_text(encoding="utf-8")
    fm = {k: v for k, v in re.findall(r'^(\w+): "?([^"\n]*)"?$', t.split("\n---\n", 1)[0], re.M)}
    year = int(fm.get("year") or (re.search(r"\b(1[6-9]\d\d|20[0-2]\d)\b", fm.get("title", "")) or [0, 0])[1] or 0)
    key = fm.get("enacted_at") or (f"{year:04d}-01-01" if year else "9999-01-01")
    rows.append((key, fm.get("title", p.stem), p, t, year))
rows.sort(key=lambda r: (r[0], r[1].lower()))
out.mkdir(parents=True, exist_ok=True)
index = []
for n, (key, title, p, t, year) in enumerate(rows, 1):
    ident = f"pklaw-act-{n}"
    head, body = t.split("\n---\n", 1)
    head = head.replace("\naliases:\n", f'\nact_id: {n}\ncitation_id: "{ident}"\naliases:\n  - "{ident}"\n', 1) if "\naliases:\n" in head else head + f'\nact_id: {n}\ncitation_id: "{ident}"'
    dest = out / (str(year) if year else "undated") / f"{ident}.md"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(head + "\n---\n" + body, encoding="utf-8")
    src = re.search(r"^source_url: (\S+)", head, re.M)
    index.append([n, ident, year, key, title, src.group(1) if src else ""])
csv.writer(open(out / "pklaw-index.csv", "w", newline="")).writerows([["n", "id", "year", "date", "title", "source_url"]] + index)
# pklaw acts cite each other: link by number and year, name checked against the target's title
cidx = build_index(out, "pklaw-act-[0-9]*.md")
stems = build_stem_titles_pk = {}
for f in out.rglob("pklaw-act-[0-9]*.md"):
    t = re.search(r'^title: "(.*)"', f.read_text(encoding="utf-8")[:800], re.M)
    if t:
        from bdlaw_scraper.nasir_md import norm_title
        stems[f.stem] = norm_title(re.sub(r",?\s*\d{4}\s*$", "", t.group(1)))
done = 0
for f in out.rglob("pklaw-act-[0-9]*.md"):
    t = f.read_text(encoding="utf-8")
    head, body = t.split("\n---\n", 1)
    new = link_cites(body, cidx, stems)
    new = re.sub(r"\[\[(pklaw-act-%s)\\\|[^\]]*\]\]" % f.stem.split("-")[-1], lambda m: m.group(0).split("\\|")[1].rstrip("]"), new)  # no link to itself
    if new != body:
        f.write_text(head + "\n---\n" + new, encoding="utf-8")
        done += 1
print(len(rows), "acts numbered; cross-links added in", done)
