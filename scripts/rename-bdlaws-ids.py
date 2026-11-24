"""One-off: vault acts act-N.md -> bdlaws-act-N.md, wikilinks follow, the old name stays as an alias so the old address redirects."""
import re, sys
from pathlib import Path

root = Path(sys.argv[1]).expanduser()
apply = "--apply" in sys.argv
files = renamed = links = 0
for p in sorted(root.rglob("*.md")):
    if ".trash" in p.parts or ".reference-map" in p.parts:
        continue
    t = p.read_text(encoding="utf-8")
    n = t
    m = re.fullmatch(r"act-(\d+)\.md", p.name)
    if m and "acts" in p.parts:
        n = re.sub(r"^aliases:\n", f'aliases:\n  - "act-{m.group(1)}"\n', n, count=1, flags=re.M) if re.search(r"^aliases:\n", n, re.M) else n
    n, k = re.subn(r"\[\[act-(\d+)", r"[[bdlaws-act-\1", n)
    n = re.sub(r"^# Act Index$", "# BD Act Index", n, count=1, flags=re.M) if p.name == "index.md" and p.parent == root else n
    links += k
    files += n != t
    if apply:
        if n != t:
            p.write_text(n, encoding="utf-8")
        if m and "acts" in p.parts:
            p.rename(p.with_name(f"bdlaws-act-{m.group(1)}.md"))
    renamed += bool(m and "acts" in p.parts)
print(f"{'applied' if apply else 'dry run'}: {renamed} files renamed, {files} files edited, {links} wikilinks")
