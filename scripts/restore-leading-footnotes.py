"""Put footnote marks back where bdlaws has them: before the text they annotate.

The scraper moved a mark that opens a section's text to the end of its paragraph. The cached page says which marks opened a section
(a span.footnote before any text); the note's own text finds that mark in the vault act, and the mark moves to the paragraph start.

usage: restore-leading-footnotes.py VAULT_ACTS_DIR CACHE_DIR [--apply]
"""
import re, sys
from pathlib import Path
from bs4 import BeautifulSoup
from bs4.element import NavigableString, Tag

vault, cache = Path(sys.argv[1]).expanduser(), Path(sys.argv[2]).expanduser()
apply = "--apply" in sys.argv


def dec(b: bytes) -> str:
    for e in ("utf-8", "utf-16"):
        try:
            return b.decode(e)
        except UnicodeDecodeError:
            pass
    return b.decode("latin1")


def norm(s: str) -> str:
    s = re.sub(r"\[\[[^\]|]*\\?\|([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return re.sub(r"[\W_]+", "", s.lower())[:60]


def leading_titles(html: str) -> list[str]:
    out = []
    for div in BeautifulSoup(html, "lxml").find_all("div", class_="txt-details"):
        for ch in div.children:
            if isinstance(ch, NavigableString):
                if re.sub(r"[\s\[\]]", "", str(ch)):
                    break
                continue
            if isinstance(ch, Tag) and "footnote" in (ch.get("class") or []) and ch.get("title"):
                out.append(ch["title"])
            elif isinstance(ch, Tag) and ch.get_text(strip=True):
                break
    return out


def move(lines: list[str], n: str) -> bool:
    mark = f"[^{n}]"
    for i, l in enumerate(lines):
        if mark not in l or re.match(r"\[\^\d+\]:", l) or l.startswith("#"):
            continue
        if not re.search(re.escape(mark) + r"(?:\[\^\d+\])*\s*$", l):
            continue  # not at the end of its line: it is where the site has it
        j = i
        while j > 0 and lines[j - 1].strip() and not lines[j - 1].startswith(("#", ">", "|", "<")) and not re.match(r"\s*\d+\. <!--n:", lines[j]):
            j -= 1
        lines[i] = re.sub(re.escape(mark) + r"(?=(?:\[\^\d+\])*\s*$)", "", l, count=1)
        m = re.match(r"^(\s*\d+\. <!--n:[^>]*-->\s*)", lines[j])
        lines[j] = (m.group(1) + mark + lines[j][m.end():]) if m else mark + lines[j]
        return True
    return False


moved = acts = missing = 0
for f in sorted(vault.rglob("bdlaws-act-[0-9]*.md")):
    n_act = re.search(r"-(\d+)\.md$", f.name).group(1)
    src = next((c for c in (cache / f"http___bdlaws_minlaw_gov_bd_act_print_{n_act}_html.html", cache / f"http___bdlaws_minlaw_gov_bd_act_{n_act}_html.html") if c.exists()), None)
    if not src:
        continue
    titles = leading_titles(dec(src.read_bytes()))
    if not titles:
        continue
    lines = f.read_text(encoding="utf-8").split("\n")
    defs: dict[str, list[str]] = {}
    for l in lines:
        if m := re.match(r"\[\^(\d+)\]: (.*)$", l):
            defs.setdefault(norm(m.group(2)), []).append(m.group(1))
    did = 0
    for t in titles:
        if any(move(lines, k) for k in defs.get(norm(t), [])):  # the same note text can carry several numbers
            did += 1
        else:
            missing += 1
    if did:
        acts += 1
        moved += did
        if apply:
            f.write_text("\n".join(lines), encoding="utf-8")
print(f"{'applied' if apply else 'dry run'}: {moved} marks moved to the start in {acts} acts, {missing} not found or already in place")
