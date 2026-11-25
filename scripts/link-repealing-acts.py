"""Find which act repealed a repealed act and record it: front matter repealed_by: bdlaws-act-N and a link in the Repealed callout.

The bdlaws banner names the repealing act as "... (২০২৬ সনের ৯৮ নং আইন) দ্বারা রহিত ..."; year, number and kind find it in the vault.
usage: link-repealing-acts.py VAULT_ACTS_DIR [--apply]
"""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bdlaw_scraper.citations import build_index

vault, apply = Path(sys.argv[1]).expanduser(), "--apply" in sys.argv
idx = build_index(vault)
BN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
KIND = {"আইন": "act", "অধ্যাদেশ": "ordinance", "আদেশ": "order"}
RX = re.compile(r"\(\s*([০-৯]{4})\s*সনের\s*([০-৯]+)\s*নং\s*(আইন|অধ্যাদেশ|আদেশ)\s*\)")
found = missing = 0
for f in sorted(vault.rglob("bdlaws-act-[0-9]*.md")):
    t = f.read_text(encoding="utf-8")
    note = re.search(r'^repealed_note: "(.*)"$', t, re.M)
    if not note or "repealed_by:" in t:
        continue
    ms = RX.findall(note.group(1))
    target = None
    for year, num, kind in ms:
        target = idx.get((KIND[kind], int(num.translate(BN)), int(year.translate(BN))))
        if target:
            break
    if not target or target == f.stem:
        missing += 1
        continue
    title = re.search(r'^title: "(.*)"', (next(vault.rglob(target + ".md"))).read_text(encoding="utf-8")[:600], re.M)
    t = re.sub(r'^(repealed_note: .*)$', lambda m: m.group(1) + f'\nrepealed_by: "{target}"', t, count=1, flags=re.M)
    t = t.replace("> [!Warning] Repealed\n", f"> [!Warning] Repealed\n> Repealed by [[{target}\\|{title.group(1) if title else target}]].\n>\n", 1)
    found += 1
    if apply:
        f.write_text(t, encoding="utf-8")
print(f"{'applied' if apply else 'dry run'}: {found} linked to the repealing act, {missing} not found in the vault")
