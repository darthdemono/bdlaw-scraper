"""Link "<amended act> ধারা N এর উপ-ধারা (M)" in amending acts to the amended act's section, and stop clause references
inside such a section pointing at the amending act's own items (they name clauses of the amended act).

The amended act is named once as "[[bdlaws-act-N|...]] (...), অতঃপর SHORT বলিয়া উল্লিখিত, এর ধারা X ..." and then by SHORT.
Only section-level targets are used: the amended act's clause numbering is not reliable enough to link deeper.
Idempotent, dry run by default.

usage: link-amended-sections.py VAULT_ACTS_DIR [--only N ...] [--apply]
"""
import re, sys
from pathlib import Path

vault = Path(sys.argv[1]).expanduser()
apply = "--apply" in sys.argv
only = {a for a in sys.argv[2:] if a.isdigit()} if "--only" in sys.argv else None

BN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
HEAD = re.compile(r"^#{2,6} \[ধারা ([^:\]]+):.* \^(sec-[\w-]+)\s*$")
DEF = re.compile(r"\[\[bdlaws-act-(\d+)\\\|[^\]]+\]\][^\n]*?অতঃপর ([^,\n]+?) বলিয়া উল্লিখিত,?")
SEC = r"ধারা [০-৯]+[ক-হ]*(?: এর (?:উপ-ধারা|দফা) \([^()\s]{1,4}\))*"
files = {int(re.search(r"-(\d+)\.md$", p.name).group(1)): p for p in vault.rglob("bdlaws-act-[0-9]*.md")}
heads: dict[int, dict[str, str]] = {}


def heads_of(n: int) -> dict[str, str]:
    if n not in heads:
        h = {}
        if n in files:
            for line in files[n].read_text(encoding="utf-8").split("\n"):
                m = HEAD.match(line)
                if m:
                    h[m.group(1).strip()] = m.group(2)
        heads[n] = h
    return heads[n]


total = 0
for n, f in sorted(files.items()):
    if only and str(n) not in only:
        continue
    text = f.read_text(encoding="utf-8")
    lines = text.split("\n")
    defs: dict[str, int] = {}
    ctx_target = None   # (act, section id) of the amended provision in the current section
    cur_sec = ""
    out, changed = [], 0
    for line in lines:
        m = HEAD.match(line)
        if m:
            cur_sec, ctx_target = m.group(2), None
        for d in DEF.finditer(line):
            defs[d.group(2).strip()] = int(d.group(1))
        new = line
        # 1. the amended act, by its defined short name or right after its definition
        pats = [(re.compile(rf"(?<!\[)({re.escape(s)})(?:ের|এর|র)? ({SEC})"), a) for s, a in defs.items()]
        pats.append((re.compile(rf"বলিয়া উল্লিখিত,? এর ()({SEC})"), max([a for a in defs.values()] or [0])))
        for rx, act in pats:
            if not act:
                continue
            def link(mm: re.Match, act=act) -> str:
                lab = mm.group(2)
                num = re.match(r"ধারা ([০-৯]+[ক-হ]*)", lab).group(1)
                sid = heads_of(act).get(num)
                if not sid:
                    return mm.group(0)
                ctx_set[0] = (act, sid)
                pre = mm.group(0)[: mm.start(2) - mm.start(0)]
                return f"{pre}[[bdlaws-act-{act}#^{sid}\\|{lab}]]"
            ctx_set = [None]
            new = rx.sub(link, new)
            if ctx_set[0]:
                ctx_target = ctx_set[0]
        # 2. clause references in an amending section name clauses of the amended act, not of this act
        if ctx_target and cur_sec:
            new = re.sub(rf"\[\[bdlaws-act-{n}#\^{re.escape(cur_sec)}(?:-[\w]+)?\\\|((?:উপ-ধারা|দফা) \([^()\s]{{1,4}}\))\]\]", r"\1", new)
        # fold the clause words that follow the section link into its label
        new = re.sub(r"\[\[(bdlaws-act-\d+#\^sec-[\w-]+)\\\|(ধারা [০-৯]+[ক-হ]*)\]\]((?: এর (?:উপ-ধারা|দফা) \([^()\s]{1,4}\))+)", r"[[\1\\|\2\3]]", new)
        if new != line:
            changed += 1
        out.append(new)
    if changed:
        total += changed
        print(f"{f.name}: {changed} lines")
        if apply:
            f.write_text("\n".join(out), encoding="utf-8")
print("lines changed:", total, "(applied)" if apply else "(dry run)")
