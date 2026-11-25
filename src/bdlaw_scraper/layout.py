"""Volume folders for the vault: acts/volume-02/bdlaws-act-73.md (the bdlaws volume, 1 to 58; the year when the volume is not known).

Wikilinks resolve by file name, so moving a file never breaks a link between acts. The old flat address
(acts/act-73) stays alive as an alias that the site turns into a redirect.
"""
from __future__ import annotations

import re
from pathlib import Path

_FM = re.compile(r"\A---\n(.*?)\n---\n", re.S)


def _year(fm: str) -> str:
    for key in ("year", "act_year"):
        m = re.search(rf'^{key}: "?(\d{{4}})', fm, re.M)
        if m:
            return m.group(1)
    return "undated"


def _volume(fm: str) -> str | None:
    m = re.search(r"^volume: (\d+)", fm, re.M)
    return f"volume-{int(m.group(1)):02d}" if m else None


def _with_alias(fm: str, alias: str) -> str:
    line = f'  - "{alias}"'
    if line in fm:
        return fm
    if re.search(r"^aliases:\s*$", fm, re.M):
        return re.sub(r"^(aliases:\s*\n(?:  - .*\n?)*)", lambda m: m.group(1).rstrip("\n") + "\n" + line + "\n", fm, count=1, flags=re.M).rstrip("\n")
    return fm + "\naliases:\n" + line


def organize(folder: Path) -> int:
    """Move every bdlaws-act-N.md under folder (flat or already filed) into folder/volume-NN/ and keep its old addresses as aliases."""
    moved = 0
    for p in sorted(folder.rglob("bdlaws-act-[0-9]*.md")):
        text = p.read_text(encoding="utf-8")
        m = _FM.match(text)
        if not m:
            continue
        fm = _with_alias(m.group(1), f"acts/{p.stem}")
        if p.parent != folder:
            fm = _with_alias(fm, f"acts/{p.parent.name}/{p.stem}")  # the year or older volume folder it came from
        dest_dir = _volume(m.group(1)) or _year(m.group(1))
        new = f"---\n{fm}\n---\n" + text[m.end():]
        dest = folder / dest_dir / p.name
        dest.parent.mkdir(exist_ok=True)
        if new != text or dest != p:
            dest.write_text(new, encoding="utf-8")
            if dest != p:
                p.unlink()
                moved += 1
    for d in folder.iterdir():  # folders the move emptied
        if d.is_dir() and not any(d.iterdir()):
            d.rmdir()
    return moved


if __name__ == "__main__":
    import sys
    print(organize(Path(sys.argv[1])))
