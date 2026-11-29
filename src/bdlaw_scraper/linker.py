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
_PRE = r"\b(?i:sections?)[ \t]+(\d+[A-Za-z]{0,2})((?:\([^)\n]{1,4}\))*)[ \t]+(?i:of|under)[ \t]+"
_NAME = r"((?:[^\s,;:()\[\]|\x00]+[ \t]+){0,9}" + KINDS + r",?[ \t]*(?:[০-৯]{4}|\d{4}))(?:[ \t]*(?:এর|র|-এর)?[ \t]*ধারা[ \t]+([০-৯]+[ক-ঘ]?)|[ \t]*(?:এর|-এর)[ \t]*([০-৯]+[ক-ঘ]?)(?:[ \t]*\([^)\n]{1,4}\))*[ \t]*ধারা)?"
_TITLE_SEC = re.compile(_PRE + _NAME)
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
        m2 = re.search(r"(?i)sections?[ \t]+\d+[A-Za-z]{0,2}", pre) if sec_num else None
        if m2 and secs.get(key(sec_num)):
            pre = pre[: m2.start()] + ln.put(_wl(stem, secs[key(sec_num)], m2.group(0))) + pre[m2.end():]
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
    return head + body, total + n
