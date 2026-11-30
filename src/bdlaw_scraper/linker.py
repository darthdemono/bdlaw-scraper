r"""Link a converted document to the acts in the vault, the way the vault links its own acts.

What the vault does, and what this module repeats for the harvested Markdown:
 - an act is named by title ("The Penal Code, 1860") or by kind, number and year ("(XLV of 1860)", "(২০০৮ সনের ১২ নং অধ্যাদেশ)"); the name becomes [[bdlaws-act-N\|name]]
 - a section named next to the act ("section 26 of the Value Added Tax Act, 1991", "মূল্য সংযোজন কর আইন, ১৯৯১ এর ধারা ২৬") links to [[bdlaws-act-N#^sec-26\|section 26]]
 - a document with ^sec-N section headings of its own gets its "section N" references linked to those anchors
Only targets that exist are linked, ambiguous titles are left alone, and a second run changes nothing.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .citations import build_index, link_citations

BN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
BN_SUF = str.maketrans("কখগঘ", "abcd")
KINDS = r"(?:আইন|অধ্যাদেশ|আদেশ|Act|Ordinance|Order|Code|Regulations?|বিধিমালা|প্রবিধানমালা)"
_NUM = r"\d+[A-Za-z]{0,2}(?:\([^)\n]{1,4}\))*"
_PRE = r"\b(?i:sections?)[ \t]+(" + _NUM + r"(?:(?:,|[ \t]+(?:and|or)|&)[ \t]*" + _NUM + r")*)()[ \t]+(?i:of|under)[ \t]+"
_NAME = r"((?:[^\s,;:()\[\]|\x00]+[ \t]+){0,9}" + KINDS + r",?[ \t]*(?:[০-৯]{4}|\d{4}))(?:[ \t]*(?:এর|র|-এর)?[ \t]*ধারা[ \t]+([০-৯]+[ক-ঘ]?)|[ \t]*(?:এর|-এর)[ \t]*([০-৯]+[ক-ঘ]?)(?:[ \t]*\([^)\n]{1,4}\))*[ \t]*ধারা)?"
_TITLE_SEC = re.compile(_PRE + _NAME)
# "section 302 of the Penal Code", "section 115(1) of the Code of Civil Procedure": the name is printed without its year
_SHORT = r"((?:[Tt]he[ \t]+)?(?:[A-Z][\w'’-]*[ \t]+(?:(?:of|and|the|in)[ \t]+)*){0,7}(?:Code|Act|Ordinance|Ain|Procedure|Order)(?:,?[ \t]*\d{4})?)()()"
_SHORT_SEC = re.compile(_PRE + _SHORT)
_TITLE = re.compile("()()" + _NAME)
_BN_PAREN = re.compile(r"\(\s*([০-৯]{4})\s*সনের\s*([০-৯]+)\s*নং\s*(আইন|অধ্যাদেশ|আদেশ)\s*\)")
_KIND = {"আইন": "act", "অধ্যাদেশ": "ordinance", "আদেশ": "order"}
_EN_SELF = re.compile(r"(?i)\b(sections?)[ \t]+(\d+[A-Za-z]{0,2})(?![\w(])(?![ \t]+of[ \t]+(?!this\b))")
_BN_SELF = re.compile(r"(ধারা)[ \t]+([০-৯]+[ক-ঘ]?)(?![\wক-ঘ০-৯])(?![ \t]*(?:এর|র)?[ \t]*(?:[^\s]+[ \t]+){0,3}(?:আইন|অধ্যাদেশ)[ \t]*,?[ \t]*[০-৯]{4})")
_MASK = re.compile(r"\[\[.*?\]\]|\[[^\]\n]*\]\([^)\n]*\)|<!--.*?-->|<[^>\n]+>|\x60[^\x60\n]*\x60")
_FM = re.compile(r"\A---\n.*?\n---\n", re.S)
_HEAD = re.compile(r"^#{2,6} \[?(?:Section|ধারা)[ \t]+([^:\]\n]+?)[:\]].*\^(sec-[\w-]+)[ \t]*$", re.M)
_KEY = re.compile(r"[^0-9a-z]")


def key(label: str) -> str:
    """'3A' / '৩ক' / ' 12 ' -> '3a' / '3a' / '12': one spelling for the number of a section"""
    return _KEY.sub("", label.translate(BN).translate(BN_SUF).lower())


def norm_title(t: str) -> str:
    t = re.sub(r"\s+", " ", t.translate(BN)).strip(" ,.")
    return re.sub(r"^the ", "", t, flags=re.I).casefold()


def build_acts(vault: Path, cache: Path | None = None) -> dict:
    """{'idx': (kind, number, year) -> stem, 'titles': normalised title -> stem or None, 'sections': stem -> {key: anchor}}"""
    if cache and cache.exists():
        d = json.loads(cache.read_text(encoding="utf-8"))
        d["idx"] = {(k.split("|")[0], int(k.split("|")[1]), int(k.split("|")[2])): v for k, v in d["idx"].items()}
        return d
    idx = build_index(vault)
    titles: dict[str, str | None] = {}
    sections: dict[str, dict[str, str]] = {}
    for p in vault.rglob("bdlaws-act-[0-9]*.md"):
        t = p.read_text(encoding="utf-8")
        m = re.search(r'^title: "(.*)"', t[:2000], re.M)
        if m:
            k = norm_title(m.group(1).replace('\\"', '"'))
            titles[k] = None if k in titles else p.stem
            base = re.sub(r"[ ,]*\d{4}$", "", k)  # the same act named without its year
            if base != k:
                titles[base] = None if base in titles else p.stem
        sections[p.stem] = {key(a): b for a, b in _HEAD.findall(t)}
    d = {"idx": idx, "titles": titles, "sections": sections}
    if cache:
        cache.write_text(json.dumps({**d, "idx": {"|".join(map(str, k)): v for k, v in idx.items()}}, ensure_ascii=False), encoding="utf-8")
    return d


def _wl(stem: str, anchor: str, label: str) -> str:
    return f"[[{stem}{'#^' + anchor if anchor else ''}\\|{label}]]"


class _Line:
    """one line with its existing links and tags hidden, so nothing is linked twice or inside a link"""

    def __init__(self, line: str):
        self.m: list[str] = []
        self.s = _MASK.sub(self._hide, line)
        self.n = 0

    def _hide(self, mo: re.Match) -> str:
        return self.put(mo.group(0))

    def put(self, text: str) -> str:
        self.m.append(text)
        return f"\x00{len(self.m) - 1}\x00"

    def out(self) -> str:
        s = self.s
        while "\x00" in s:
            s = re.sub(r"\x00(\d+)\x00", lambda mo: self.m[int(mo.group(1))], s)
        return s


def _titles_in(ln: _Line, acts: dict, self_stem: str) -> None:
    def sub(mo: re.Match) -> str:
        sec_num, _, title_str, bn_sec, bn_num = mo.groups()
        words = re.findall(r"\S+[ \t]*", title_str)
        for i in range(len(words)):
            if words[i].strip().lower() == "the":
                continue
            cand = "".join(words[i:]).rstrip()
            stem = acts["titles"].get(norm_title(cand))
            if stem:
                break
        else:
            return mo.group(0)
        if stem == self_stem:
            return mo.group(0)
        secs = acts["sections"].get(stem, {})
        whole = mo.group(0)
        pre, tail = whole[: mo.start(3) - mo.start(0)], whole[mo.end(3) - mo.start(0):]
        m2 = re.search(r"(?i)sections?[ \t]+", pre) if sec_num else None
        if m2:
            head, lst = pre[: m2.end()], pre[m2.end():]
            nums = list(re.finditer(r"\d+[A-Za-z]{0,2}(?:\([^)\n]{1,4}\))*", sec_num))
            ok = [x for x in nums if key(re.match(r"\d+[A-Za-z]{0,2}", x.group(0)).group(0)) in secs]
            if len(nums) == 1 and ok:
                x = nums[0]
                pre = ln.put(_wl(stem, secs[key(re.match(r"\d+[A-Za-z]{0,2}", x.group(0)).group(0))], pre[m2.start(): m2.end() + x.end()])) + pre[m2.end() + x.end():]
            elif ok:
                def one_num(mm: re.Match) -> str:
                    k = key(re.match(r"\d+[A-Za-z]{0,2}", mm.group(0)).group(0))
                    return ln.put(_wl(stem, secs[k], mm.group(0))) if k in secs else mm.group(0)

                cut = lst.find(" of ") if " of " in lst else lst.find(" under ")
                pre = pre[: m2.end()] + re.sub(r"\d+[A-Za-z]{0,2}(?:\([^)\n]{1,4}\))*", one_num, lst[:cut]) + lst[cut:]
        out = pre + "".join(words[:i]) + ln.put(_wl(stem, "", cand))
        if bn_sec and secs.get(key(bn_sec)):
            k = tail.find("ধারা")
            out += tail[:k] + ln.put(_wl(stem, secs[key(bn_sec)], "ধারা " + bn_sec))
        elif bn_num and secs.get(key(bn_num)):
            k = tail.find(bn_num)
            out += tail[:k] + ln.put(_wl(stem, secs[key(bn_num)], bn_num)) + tail[k + len(bn_num):]
        else:
            out += tail
        ln.n += 1
        return out

    ln.s = _TITLE_SEC.sub(sub, ln.s)
    ln.s = _SHORT_SEC.sub(sub, ln.s)
    ln.s = _TITLE.sub(sub, ln.s)


def _citations_bn(ln: _Line, acts: dict, self_stem: str) -> None:
    def sub(mo: re.Match) -> str:
        stem = acts["idx"].get((_KIND[mo.group(3)], int(mo.group(2).translate(BN)), int(mo.group(1).translate(BN))))
        if not stem or stem == self_stem:
            return mo.group(0)
        ln.n += 1
        return "(" + ln.put(_wl(stem, "", mo.group(0)[1:-1].strip())) + ")"

    ln.s = _BN_PAREN.sub(sub, ln.s)


def _self_refs(ln: _Line, secs: dict[str, str]) -> None:
    def sub(mo: re.Match) -> str:
        a = secs.get(key(mo.group(2)))
        if not a:
            return mo.group(0)
        ln.n += 1
        return ln.put(f"[[#^{a}\\|{mo.group(0)}]]")

    ln.s = _EN_SELF.sub(sub, ln.s)
    ln.s = _BN_SELF.sub(sub, ln.s)


_BN_NAMES = {"দণ্ডবিধি": "penal code", "ফৌজদারী কার্যবিধি": "code of criminal procedure", "ফৌজদারি কার্যবিধি": "code of criminal procedure", "দেওয়ানী কার্যবিধি": "code of civil procedure", "দেওয়ানি কার্যবিধি": "code of civil procedure", "সাক্ষ্য আইন": "evidence act"}
_BN_ALT = "|".join(sorted(_BN_NAMES, key=len, reverse=True))
# "দণ্ডবিধির ৩০২ ধারা", "ফৌজদারী কার্যবিধির ১৪৫ ধারায়", "১৮৬০-এর ৪৯৯ ধারায়" after the act's name
_BN_SHORT = re.compile(rf"({_BN_ALT})(?:[ \t]*(?:এর|র|ির|-এর))?[ \t,]*(?:[০-৯]{{4}}[ \t]*(?:সনের|-এর|এর)?[ \t]*)?([০-৯]+[ক-ঘ]?)((?:\([^)\n]{{1,4}}\))*)[ \t]*(ধারা[^\s,;।.:)]*)")
_BN_SHORT2 = re.compile(rf"(ধারা)[ \t]+([০-৯]+[ক-ঘ]?)((?:\([^)\n]{{1,4}}\))*)[ \t]*,?[ \t]*(?:এর|-এর)?[ \t]*({_BN_ALT})")


def link_bn_short(text: str, acts: dict) -> tuple[str, int]:
    n = 0

    def go(mo: re.Match, num_first: bool) -> str:
        nonlocal n
        if num_first:
            name, num, par, lab = mo.group(1), mo.group(2), mo.group(3), mo.group(4)
        else:
            lab, num, par, name = mo.group(1), mo.group(2), mo.group(3), mo.group(4)
        stem = acts["titles"].get(_BN_NAMES[name])
        if not stem:
            return mo.group(0)
        anchor = acts["sections"].get(stem, {}).get(key(num))
        n += 1
        whole = mo.group(0)
        if num_first:
            cut = whole.index(num)
            tail = whole[cut:]
            return _wl(stem, "", whole[: whole.index(name) + len(name)]) + whole[whole.index(name) + len(name): cut] + (_wl(stem, anchor, tail) if anchor else tail)
        i = whole.index(name)
        head = whole[:i]
        return (_wl(stem, anchor, head.rstrip()) + head[len(head.rstrip()):] if anchor else head) + _wl(stem, "", name)

    out = []
    for piece in re.split(r"(\[\[.*?\]\]|\[[^\]\n]*\]\([^)\n]*\)|<!--.*?-->|<[^>\n]+>)", text):
        if piece.startswith(("[[", "<", "[")) and len(piece) > 1 and re.match(r"\[\[|<|\[[^\]]*\]\(", piece):
            out.append(piece)
            continue
        piece = _BN_SHORT.sub(lambda m: go(m, True), piece)
        piece = _BN_SHORT2.sub(lambda m: go(m, False), piece)
        out.append(piece)
    return "".join(out), n


def link_document(text: str, acts: dict, self_stem: str = "") -> tuple[str, int]:
    """link one document; returns (new text, number of links added)"""
    fm = _FM.match(text)
    head, body = (text[: fm.end()], text[fm.end():]) if fm else ("", text)
    own = {key(a): b for a, b in _HEAD.findall(body)}
    total, out, fence = 0, [], False
    for line in body.split("\n"):
        if line.startswith("\x60\x60\x60"):
            fence = not fence
        if fence or line.startswith("#") or line.startswith("|---") or not line.strip():
            out.append(line)
            continue
        ln = _Line(line)
        _titles_in(ln, acts, self_stem)
        _citations_bn(ln, acts, self_stem)
        if own:
            _self_refs(ln, own)
        total += ln.n
        out.append(ln.out())
    body = "\n".join(out)
    body, n = link_citations(body, acts["idx"], self_stem)
    body, b = link_bn_short(body, acts)
    total += b
    body, a = link_articles(body, acts)
    body, p = link_paragraphs(body)
    body, c = link_clauses(body, self_stem)
    return head + body, total + n + a + p + c


CONST = "the constitution"
_ART = re.compile(
    r"\b(Articles?)[ \t]+(" + _NUM + r"(?:(?:,|[ \t]+(?:and|or)|&)[ \t]*" + _NUM + r")*)[ \t]+(?:of|under)[ \t]+the[ \t]+Constitution\b"
    r"(?:[ \t]+of[ \t]+the[ \t]+People[’']s[ \t]+Republic[ \t]+of[ \t]+Bangladesh)?"
)
_ART_BN = re.compile(r"(সংবিধানের)[ \t]+([০-৯]+[ক-ঘ]?)([ \t]*(?:\([^)\n]{1,4}\))*)[ \t]+(অনুচ্ছেদ\S*)")
_PARA = re.compile(r"(?i)\b(paras?\.?|paragraphs?)[ \t]+(\d{1,3})\b")


def link_articles(text: str, acts: dict) -> tuple[str, int]:
    """"Article 96 of the Constitution" -> a link to the article (the Constitution keeps its articles as sections ^sec-N)"""
    stem = next((s for t, s in acts["titles"].items() if t.startswith("constitution of the people") and s), None)
    if not stem:
        return text, 0
    secs, n = acts["sections"].get(stem, {}), 0

    def one(m: re.Match) -> str:
        nonlocal n
        def num(mm: re.Match) -> str:
            nonlocal n
            k = key(re.match(r"\d+[A-Za-z]{0,2}", mm.group(0)).group(0))
            if k not in secs:
                return mm.group(0)
            n += 1
            return _wl(stem, secs[k], mm.group(0))

        return m.group(1) + " " + re.sub(_NUM, num, m.group(2)) + m.group(0)[m.end(2) - m.start(0):]

    def bn(m: re.Match) -> str:
        nonlocal n
        k = key(m.group(2))
        if k not in secs:
            return m.group(0)
        n += 1
        return m.group(1) + " " + _wl(stem, secs[k], m.group(2)) + m.group(3) + " " + m.group(4)

    out = []
    for line in text.split("\n"):
        if "Constitution" not in line and "সংবিধান" not in line:
            out.append(line)
            continue
        ln = _Line(line)
        ln.s = _ART.sub(lambda m: ln.put(one(m)), ln.s)
        ln.s = _ART_BN.sub(lambda m: ln.put(bn(m)), ln.s)
        out.append(ln.out())
    return "\n".join(out), n


_CLAUSE = re.compile(r"(?i)\b((?:sub-?section|clause|sub-?clause|sub-?rule|proviso to sub-?section)s?)[ \t]*\(([0-9a-zA-Z]{1,4})\)(?![ \t]+(?:of|to)[ \t]+(?:section|rule|article|the|this[ \t]+Act))")
_SEC_ANCHOR = re.compile(r" \^(sec-[\w-]+)\s*$")


def link_clauses(text: str, self_stem: str = "") -> tuple[str, int]:
    """inside one section, "sub-section (2)" and "clause (b)" link to that clause of the same section, as the vault does"""
    lines, n, sec, have = text.split("\n"), 0, "", set()
    anchors = set(re.findall(r" \^(sec-[\w-]+)\s*$", text, re.M))
    out = []
    for ln in lines:
        h = _SEC_ANCHOR.search(ln)
        if ln.startswith("#") and h:
            sec = h.group(1)
            out.append(ln)
            continue
        if not sec or ln.startswith("#") or "[[" in ln and "sec-" in ln:
            out.append(ln)
            continue
        li = _Line(ln)

        def sub(m: re.Match) -> str:
            nonlocal n
            a = f"{sec}-{key(m.group(2))}"
            if a not in anchors:
                return m.group(0)
            n += 1
            return li.put(f"[[#^{a}\\|{m.group(0)}]]")

        li.s = _CLAUSE.sub(sub, li.s)
        out.append(li.out())
    return "\n".join(out), n


def link_paragraphs(text: str) -> tuple[str, int]:
    """"para 14" and "(Para 14)" in a judgment that has ^para-N anchors link to that paragraph"""
    have = set(re.findall(r"\^para-(\d+)", text))
    if not have:
        return text, 0
    n = 0

    def sub(m: re.Match) -> str:
        nonlocal n
        if m.group(2) not in have:
            return m.group(0)
        n += 1
        return f"[[#^para-{m.group(2)}\\|{m.group(0)}]]"

    out = []
    for line in text.split("\n"):
        if line.startswith("#") or "[[" in line and "para" in line.lower() and "^para-" in line:
            out.append(line)
            continue
        ln = _Line(line)
        ln.s = _PARA.sub(sub, ln.s)
        out.append(ln.out())
    return "\n".join(out), n
