"""Re-scrape the acts whose section bodies hold real data tables (from the cache, no network) and swap in the new body.

The scraper now keeps clean grids as Markdown or HTML tables instead of flattening them to text. The vault front matter and the
Repealed callout are kept; only the body is replaced. Re-scraping an act with no table reproduces the vault body exactly.

usage: rescrape-tables.py VAULT_ACTS_DIR CACHE_DIR WORK_DIR [--apply]
"""
import glob, re, subprocess, sys
from pathlib import Path
src = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(src))
from bs4 import BeautifulSoup
from bdlaw_scraper import scraper as s

vault, cache, work = (Path(a).expanduser() for a in sys.argv[1:4])
apply = "--apply" in sys.argv
work.mkdir(parents=True, exist_ok=True)
CALLOUT = re.compile(r"\A(> \[!Warning\] Repealed\n(?:> .*\n)*\n)")
n_acts = n_tables = 0
for f in sorted(vault.rglob("bdlaws-act-[0-9]*.md")):
    n = int(re.search(r"-(\d+)\.md$", f.name).group(1))
    pc = cache / f"http___bdlaws_minlaw_gov_bd_act_print_{n}_html.html"
    if not pc.exists():
        continue
    b = pc.read_bytes()
    t = b[: len(b) // 2 * 2].decode("utf-16") if b[:2] in (b"\xff\xfe", b"\xfe\xff") else b.decode("utf-8", "ignore")
    tables = [tb for d in BeautifulSoup(t, "lxml").find_all("div", class_="txt-details") for tb in d.find_all("table") if not tb.find_parents("table") and not s._is_layout_table(tb)]
    if not tables:
        continue
    out = work / f.name
    subprocess.run([sys.executable, "-m", "bdlaw_scraper", "--act", str(n), "-o", str(out), "--cache-dir", str(cache), "-d", "0"], env={"PYTHONPATH": str(src), "PATH": "/usr/bin:/bin"}, capture_output=True, timeout=600)
    if not out.exists():
        print("scrape failed", f.name)
        continue
    old = f.read_text(encoding="utf-8")
    fm_old, body_old = old.split("\n---\n", 1)
    callout = (CALLOUT.match(body_old) or [""])[0]
    body_new = out.read_text(encoding="utf-8").split("\n---\n", 1)[1]
    new = fm_old + "\n---\n" + callout + body_new
    k = body_new.count("<table>") + len(re.findall(r"(?m)^\| ---", body_new))
    n_acts += 1
    n_tables += k
    print(f"{f.name}: {k} tables, body {len(body_old)} -> {len(callout + body_new)} chars")
    if apply:
        f.write_text(new, encoding="utf-8")
print(f"{'applied' if apply else 'dry run'}: {n_tables} tables in {n_acts} acts")
