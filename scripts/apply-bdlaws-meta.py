"""Put volume, status and the repealed note from bdlaws into the front matter of every vault act (and a callout at the top of a repealed one).

usage: apply-bdlaws-meta.py META_DIR VAULT_ACTS_DIR [--apply]   (META_DIR holds volumes.json and meta.jsonl from bdlaws-meta.py)
Idempotent: the fields and the callout are replaced when they are already there.
"""
import json, re, sys
from pathlib import Path

meta_dir, vault = Path(sys.argv[1]).expanduser(), Path(sys.argv[2]).expanduser()
apply = "--apply" in sys.argv
volume = {n: int(v) for v, ns in json.loads((meta_dir / "volumes.json").read_text()).items() for n in ns}
repealed: dict[int, str] = {}
seen: set[int] = set()
rf = meta_dir / "repealed.json"   # which acts each volume list marks [Repealed]; the banner (who repealed it) comes from meta.jsonl
for v, ns in (json.loads(rf.read_text()) if rf.exists() else {}).items():
    seen.update(json.loads((meta_dir / "volumes.json").read_text())[v])
    repealed.update({n: "" for n in ns})
mf = meta_dir / "meta.jsonl"
for line in (mf.read_text().splitlines() if mf.exists() else []):
    r = json.loads(line)
    if "error" in r:
        continue
    seen.add(r["act"])
    if r["repealed"]:
        repealed[r["act"]] = r["note"]
q = lambda s: s.replace("\\", "\\\\").replace('"', "'")
changed = rep = vol = 0
for f in sorted(vault.rglob("bdlaws-act-[0-9]*.md")):
    n = int(re.search(r"-(\d+)\.md$", f.name).group(1))
    t = f.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", t, re.S)
    if not m:
        continue
    fm, body = m.group(1), t[m.end():]
    fm = re.sub(r"^(?:volume|status|repealed_note): .*\n?", "", fm + "\n", flags=re.M).rstrip("\n")
    add = []
    if n in volume:
        add.append(f"volume: {volume[n]}"); vol += 1
    if n in repealed:
        add += ['status: "Repealed"'] + ([f'repealed_note: "{q(repealed[n])}"'] if repealed[n] else []); rep += 1
    elif n in seen:
        add.append('status: "In force"')
    body = re.sub(r"\A(?:> \[!Warning\] Repealed\n(?:> .*\n)*\n)", "", body)
    if n in repealed:
        body = "> [!Warning] Repealed\n" + (f"> {repealed[n]}\n" if repealed[n] else "") + "\n" + body
    new = "---\n" + fm + ("\n" + "\n".join(add) if add else "") + "\n---\n" + body
    if new != t:
        changed += 1
        if apply:
            f.write_text(new, encoding="utf-8")
print(f"{'applied' if apply else 'dry run'}: {changed} acts changed, {vol} with a volume, {rep} repealed, {len(seen)} pages read")
