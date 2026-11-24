"""Turn vault lines that start "First.- text", "Second.- text" into list items marked by the word (the scraper does this for series of two or more)."""
import re, sys
from pathlib import Path

W = "First Second Third Fourth Fifth Sixth Seventh Eighth Ninth Tenth Eleventh Twelfth Thirteenth Fourteenth Fifteenth Sixteenth Seventeenth Eighteenth Nineteenth Twentieth".split()
rx = re.compile(r"^((?:\[\^\d+\])*)(" + "|".join(W) + r")\.\s*-+\s*(\S.*)$")
vault, apply = Path(sys.argv[1]).expanduser(), "--apply" in sys.argv
n = files = 0
for f in sorted(vault.rglob("bdlaws-act-*.md")):
    out, c = [], 0
    for l in f.read_text(encoding="utf-8").split("\n"):
        m = rx.match(l)
        if m:
            l, c = f"1. <!--n:{m.group(2)}--> {m.group(3)}{m.group(1)}", c + 1
        out.append(l)
    if c:
        n, files = n + c, files + 1
        if apply:
            f.write_text("\n".join(out), encoding="utf-8")
print(f"{'applied' if apply else 'dry run'}: {n} lines in {files} acts")
