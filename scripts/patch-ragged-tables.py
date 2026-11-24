"""Swap Markdown tables for HTML tables in vault acts whose source table has merged cells or rows of different widths."""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bs4 import BeautifulSoup
from bdlaw_scraper.scraper import _table_grid_ragged, _table_to_html

vault, cache = Path(sys.argv[1]).expanduser(), Path(sys.argv[2]).expanduser()
apply = "--apply" in sys.argv
changed = tables = skipped = 0
for f in sorted(vault.rglob("bdlaws-act-[0-9]*.md")):
    n = re.search(r"-(\d+)\.md$", f.name).group(1)
    src = next((c for c in (cache / f"http___bdlaws_minlaw_gov_bd_act_print_{n}_html.html", cache / f"http___bdlaws_minlaw_gov_bd_act_{n}_html.html") if c.exists()), None)
    if not src:
        continue
    soup = BeautifulSoup(src.read_bytes(), "lxml")
    html_tables = [t for t in soup.find_all("table") if not t.find_parent("table") and any(tr.find_all(["td", "th"], recursive=False) for tr in t.find_all("tr"))]
    if not any(_table_grid_ragged(t) for t in html_tables):
        continue
    lines = f.read_text(encoding="utf-8").split("\n")
    blocks, i = [], 0
    while i < len(lines):
        if lines[i].startswith("|") and (i == 0 or not lines[i - 1].startswith("|")):
            j = i
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            blocks.append((i, j))
            i = j
        else:
            i += 1
    def toks(text: str) -> set:
        return set(re.findall(r"\w+", text.lower()))

    used = set()
    for t in html_tables:
        if not _table_grid_ragged(t):
            continue
        want = toks(t.get_text(" "))
        best, score = None, 0.0
        for k, blk in enumerate(blocks):
            a, b = blk[0], blk[1]
            have = toks(" ".join(l.replace("|", " ").replace("---", " ") for l in lines[a:b]))
            sim = len(want & have) / max(len(want | have), 1)
            if k not in used and sim > score:
                best, score = k, sim
        if best is None or score < 0.6:
            skipped += 1
            print("skip (no table matches)", f.name, round(score, 2))
            continue
        used.add(best)
        blocks[best] = (blocks[best][0], blocks[best][1], _table_to_html(t))
        tables += 1
    for blk in sorted((x for x in blocks if len(x) == 3), reverse=True):
        lines[blk[0]:blk[1]] = blk[2].split("\n")
    changed += 1
    if apply:
        f.write_text("\n".join(lines), encoding="utf-8")
print(f"{'applied' if apply else 'dry run'}: {tables} tables in {changed} acts, {skipped} skipped")
