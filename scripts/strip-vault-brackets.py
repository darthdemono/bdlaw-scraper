"""Drop the [ ] round amended words that follow a footnote mark in every vault act: "[^3][except [^4][a Metropolitan Area]]" -> "[^3]except [^4]a Metropolitan Area"."""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from bdlaw_scraper.nasir_md import _strip_amendment_brackets as strip

vault, apply = Path(sys.argv[1]).expanduser(), "--apply" in sys.argv
files = lines = 0
for f in sorted(vault.rglob("bdlaws-act-*.md")):
    out, n = [], 0
    for l in f.read_text(encoding="utf-8").split("\n"):
        if re.search(r"\[\^\d+\]\s*\[(?!\^|\[)", l) and not re.match(r"\[\^\d+\]:", l):
            new = strip(l)
            n += new != l
            l = new
        out.append(l)
    if n:
        files += 1
        lines += n
        if apply:
            f.write_text("\n".join(out), encoding="utf-8")
print(f"{'applied' if apply else 'dry run'}: {lines} lines in {files} acts")
