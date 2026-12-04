r"""Repairs for defect classes found by the library scan (03-12-2026). Pure functions, no file access.

 - the "রু" glyph read as "রম্ন" (ফেব্রম্নয়ারি)
 - English words converted as if they were Bijoy ("ঞযব ধহফ" -> "The and"): reversed only to a dictionary word next to Latin text
 - printed-page furniture inside the text: price line, publisher line, gazette running header, "=12=" and ":3:" page markers
 - stray HTML: table rows with no table (div wrappers are the site's indent blocks and stay)
 - the closing quote read as "চ্"
 - language tag, dates for filing, company name in generic notice titles
"""
from __future__ import annotations

import datetime
import html
import re
import unicodedata

from .harvest import bijoy
from .lint import english_words

_LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
_REV: dict = {}
for _ch in _LETTERS:
    _u = bijoy._main(_ch)
    if _u and all("ঀ" <= c <= "৿" for c in _u):  # a nukta letter may come as one or two code points
        for _form in (_u, unicodedata.normalize("NFD", _u)):
            _REV.setdefault(_form, _ch)
for _one, _two in (("ড়", "ড়"), ("ঢ়", "ঢ়"), ("য়", "য়")):
    for _x, _y in ((_one, _two), (_two, _one)):
        if _x in _REV:
            _REV.setdefault(_y, _REV[_x])
_GLYPH = re.compile("|".join(sorted(map(re.escape, _REV), key=len, reverse=True)))
_BNRUN = re.compile("(?:" + _GLYPH.pattern + "){2,}")
_TOK = re.compile(r"\s+|[^\s]+")
_SHORT = {"up", "of", "to", "in", "on", "at", "by", "is", "as", "an", "or", "be", "it", "no", "the", "and", "for"}


def _latin(tok: str) -> bool:
    return bool(re.search(r"[A-Za-z]{2,}", tok))


def _decode(tok: str) -> str:
    """the English reading of a token made only of letter glyphs, or "" """
    m = re.fullmatch(r"([^ঀ-৿]*)([ঀ-৿]{2,})([^ঀ-৿]*)", tok)
    if not m or not _BNRUN.fullmatch(m.group(2)):
        return ""
    w = "".join(_REV[g] for g in _GLYPH.findall(m.group(2)))
    low = w.lower()
    if not (w.islower() or w.isupper() or w.istitle()) or not (low in _SHORT or len(low) > 2 and low in english_words()):
        return ""
    return m.group(1) + w + m.group(3)


_CAPS = re.compile(r"[^a-z]*[A-Z]{2,}[^a-z]*")


def _name(tok: str) -> str:
    """a proper name in capitals ("ঞঅঐগওগ" -> "TAHMIM"): no dictionary word, so it needs a capital-letter neighbour"""
    m = re.fullmatch(r"([^\u0980-\u09ff]*)([\u0980-\u09ff]{3,})([^\u0980-\u09ff]*)", tok)
    if not m or not _BNRUN.fullmatch(m.group(2)):
        return ""
    w = "".join(_REV[g] for g in _GLYPH.findall(m.group(2)))
    return m.group(1) + w + m.group(3) if w.isupper() else ""


def fix_english_glyphs(body: str) -> str:
    out = []
    for line in body.split("\n"):
        if not re.search(r"[A-Za-z]{2}", line):
            out.append(line)
            continue
        toks = _TOK.findall(line)
        words = [i for i, t in enumerate(toks) if not t.isspace()]
        for _ in range(3):  # a run of garbled words is reached from its English ends
            changed = False
            for k, i in enumerate(words):
                near = [toks[words[j]] for j in (k - 1, k + 1) if 0 <= j < len(words)]
                new = _decode(toks[i])
                if not (new and any(map(_latin, near))):
                    new = _name(toks[i]) if any(map(_CAPS.fullmatch, near)) else ""
                if new:
                    toks[i] = new
                    changed = True
            if not changed:
                break
        out.append(re.sub(r"(?<=[A-Za-z.,] )ধ(?= [A-Z][a-z])", "a", "".join(toks)))
    return "\n".join(out)


def fix_ru(s: str) -> str:
    return s.replace("রম্ন", "রু")


_PRICE = re.compile(r"(?:\([ \t]*[০-৯0-9][০-৯0-9, ]{0,8}\)[ \t]*)?মূল্য[ \t]*:[ \t]*টাকা[ \t]*[০-৯0-9]+(?:[.,/][০-৯0-9]{0,2}[-=]?)?(?:[ \t]*পয়সা)?")
_PUBLISHER = re.compile(r"(?:(?:[^\s।]+[ \t]+){0,4}উপ-?(?:পরিচালক|নিয়ন্ত্রক)[^\n]{0,200}?)?(?:ফরম\S* ও (?:বিন )?প্রকাশনা অফিস[^\n]{0,60}?প্রকাশিত।?[ \t]*)?(?:বিন )?(?:web)?site[ \t]*:[ \t]*www\.bgpress\.gov\.bd\.?")
_RUNHEAD = re.compile(r"(?:[০-৯]{1,6}[ \t]+)?বাংলাদেশ গেজেট,[ \t]*(?:অতিরিক্ত|অতিঃ)(?:[ \t]*সংখ্যা)?,[ \t]*[^\s,\d০-৯]{2,14}[ \t]+[০-৯0-9]{1,2},[ \t]*[০-৯0-9]{4}(?:[ \t]+[০-৯]{1,6}(?![০-৯.।)]))?")
_PAGEMARK = re.compile(r"(?m)^[ \t]*=[ \t]*[০-৯0-9]{1,3}[ \t]*=[ \t]*$")
_PAGECOLON = re.compile(r"(?<=[A-Za-z,;]) :\d{1,3}:(?= [A-Za-z])")


def strip_furniture(body: str) -> str:
    body = _PUBLISHER.sub("", body)
    body = _PRICE.sub("", body)
    body = _RUNHEAD.sub(" ", body)
    body = _PAGEMARK.sub("", body)
    body = _PAGECOLON.sub("", body)
    return re.sub(r"(?<=\S)[ \t]{2,}", " ", body)


def fix_html(body: str) -> str:
    out, i = [], 0
    lines = body.split("\n")
    inside = False
    while i < len(lines):
        ln = lines[i]
        if not inside and ln.lstrip().startswith("<tr") and "<table" not in ln:
            run = []
            while i < len(lines) and (lines[i].lstrip().startswith("<tr") or not lines[i].strip() and i + 1 < len(lines) and lines[i + 1].lstrip().startswith("<tr")):
                if lines[i].strip():
                    run.append(lines[i])
                i += 1
            if i < len(lines) and lines[i].strip() in ("<table>", "</table>"):  # a misplaced tag that belonged before the rows
                i += 1
            out += ["<table>", *run, "</table>"]
            continue
        inside = (inside or "<table" in ln) and "</table>" not in ln
        out.append(ln)
        i += 1
    return "\n".join(out)


def fix_quote(body: str) -> str:
    return re.sub(r'(["“])([^"“”\n]{1,90}?)চ্(?=[\s,।;)])', r'\1\2”', body)


def fix_text(body: str) -> str:
    body = fix_ru(body)
    body = fix_english_glyphs(body)
    body = fix_quote(body)
    body = fix_html(body)
    body = strip_furniture(body)
    return re.sub(r"\n{3,}", "\n\n", body)


def language(body: str) -> str:
    bn = len(re.findall(r"[ঀ-৿]", body))
    en = len(re.findall(r"[A-Za-z]", body))
    return "bn" if bn > en else "en"


_BM = "জানুয়ারি|জানুয়ারী|ফেব্রুয়ারি|ফেব্রুয়ারী|মার্চ|এপ্রিল|মে|জুন|জুলাই|আগস্ট|আগষ্ট|সেপ্টেম্বর|অক্টোবর|নভেম্বর|ডিসেম্বর"
_ISSUE = re.compile(rf"(?<![ঀ-৿])(?:([০-৯0-9]{{1,2}})\s*(?:{_BM}),?\s*|(?:{_BM})\s+[০-৯0-9]{{1,2}},\s*)((?:১৯|২০|19|20)[০-৯0-9]{{2}})(?![০-৯0-9])")
_DIG = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


_EM = "January|February|March|April|May|June|July|August|September|October|November|December"
_OTHER = (re.compile(r"(?<![0-9০-৯])[০-৯0-9]{1,2}\s?[-./]\s?(?:0?[1-9]|1[0-2]|০?[১-৯]|১[০-২])\s?[-./]\s?((?:১৯|২০|19|20)[০-৯0-9]{2})(?![0-9০-৯])"),
          re.compile(rf"(?i)(?:\b[0-9]{{1,2}}(?:\s?(?:st|nd|rd|th))?\s+(?:{_EM}),?|\b(?:{_EM})\s+[0-9]{{1,2}},)\s*((?:19|20)[0-9]{{2}})\b"))


_MONTHS = ("জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর")
_MONTHNO = {**{n.lower(): i for i, n in enumerate(_EM.split("|"), 1)}, **{n: i for i, n in enumerate(_MONTHS, 1)}, "জানুয়ারী": 1, "ফেব্রুয়ারী": 2, "আগষ্ট": 8}
_TOBN = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def _masthead_date(raw: str) -> str:
    """any full date -> the form the mastheads use ("মে ২০, ২০২০"); "" when no such day exists"""
    t = raw.translate(_DIG)
    nums = [int(n) for n in re.findall(r"\d+", t)]
    month = next((no for name, no in _MONTHNO.items() if re.search(rf"(?<![\wঀ-৿]){name}(?![\wঀ-৿])", t.lower())), None)
    day, year = nums[0], nums[-1]
    month = month or nums[1]  # numeric dates are day first here
    try:
        datetime.date(year, month, day)
    except ValueError:
        return ""
    return f"{_MONTHS[month - 1]} {day}, {year}".translate(_TOBN)


def body_date(body: str) -> str:
    """the first full date printed near the top: used to file a notice that has no masthead date (never a year taken from an act's name)"""
    head = body[:5000]
    for rx in (_ISSUE, *_OTHER):
        for m in rx.finditer(head):
            if 1947 <= int(m.groups()[-1].translate(_DIG)) <= 2026 and (d := _masthead_date(m.group(0))):
                return d
    return ""


_SUBJECT = re.compile(r"(?m)(?:^|।)\s*(?:(?:বিষয়|Subject|Sub)\s*[:ঃ-]+\s*)?([^।\n]{15,}?(?:প্রসঙ্গে|প্রসংগে))|(?:Subject|Sub)\s*:\s*([^\n]{15,}?)(?=[.।]\s|$)")


def url_title(title: str, body: str, rel: str) -> str:
    """a letterhead's web address is not a title: use the letter's subject, else the department and file name"""
    if not re.match(r"(?i)\s*(?:www\.|https?://)", title):
        return title
    m = _SUBJECT.search(body[:4000])
    if m:
        s = " ".join((m.group(1) or m.group(2)).split())
        return s if len(s) <= 110 else "… " + s[-110:].split(" ", 1)[-1]
    parts = rel.split("/")
    return f"{parts[-2].upper()} circular {parts[-1].removesuffix('.md')}"


_COMPANY = re.compile(r"\b((?:[A-Z][A-Za-z0-9&.'()\-]*\s+){1,7}(?:LIMITED|Limited|LTD\.?|Ltd\.?|PLC))\b")


def with_company(title: str, body: str) -> str:
    """"NOTICE UNDER SECTION 289 ..." is the title of thousands of notices: the company tells them apart"""
    if not re.match(r"(?i)\W*(?:advertisement of )?notice\b", title) or _COMPANY.search(title):
        return title
    m = _COMPANY.search(body[:4000])
    return f"{title.rstrip(' …')}: {' '.join(m.group(1).split())}" if m else title


def clean_title(title: str) -> str:
    t = fix_ru(re.sub(r"<!--.*?(?:-->|$)|<sup>.*?</sup>|</?sup>", "", title))
    t = re.sub(r"^\s*(?:\d+\.\s+)+|^\d{0,2}\[", "", t)
    t = re.sub(r"^[ঁ-ঃা-্ৗ]+\S*\s*", "", t)  # starts in the middle of a word
    return " ".join(t.split()).strip(" -:,")


def cut_title(t: str, n: int = 100) -> str:
    """shorten at a word boundary and say so with an ellipsis"""
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(" ,;:-") + " …"


_ENTITY = re.compile(r"&(?:nbsp|quot|amp(?= )|#[0-9]{2,5});")
_SENTENCE = re.compile(r"(?<=।) |(?<=[a-z\)\]]{2}\.) (?=[A-Z(\"“])|(?<=;) (?=\([a-z0-9ivx]{1,4}\) )")


def _entity(m: re.Match) -> str:
    c = " " if m.group(0) == "&nbsp;" else html.unescape(m.group(0))
    return m.group(0) if c in "<>|#*_[]`" else c  # these would turn into markup


def _paragraphs(line: str, step: int = 900) -> list[str]:
    """one line of several thousand characters, cut into paragraphs at sentence ends"""
    out, start = [], 0
    for m in _SENTENCE.finditer(line):
        if m.start() - start >= step and len(line) - m.end() >= step // 3:
            out.append(line[start:m.start()])
            start = m.end()
    return [*out, line[start:]]


def tidy(body: str) -> str:
    """last pass over a repaired page: encoding leftovers, empty or skipping headings and walls of text"""
    body = _ENTITY.sub(_entity, body.replace("\x0c", "\n"))
    body = re.sub(r"[\x00-\x08\x0b\x0e-\x1f\x7f​⁠﻿­‪-‮⸻]", "", body)  # the zero width joiners Bengali needs stay
    body = re.sub(r"(?<![\d.])(\d{1,2}) (st|nd|rd|th)\b", r"\1\2", body)
    out, last = [], 0
    for line in body.split("\n"):
        if re.fullmatch(r"#{1,6}[ \t]*", line):
            continue
        h = re.match(r"(#{1,6}) ", line)
        if h:
            last = min(len(h.group(1)), last + 1) if last else len(h.group(1))
            line = "#" * last + line[len(h.group(1)):]
        elif len(line) > 3000 and not line.lstrip().startswith(("|", "<", ">", "[^")):
            out.append("\n\n".join(_paragraphs(line)))
            continue
        out.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out))


_BAD_WORD = re.compile(r"^[ঁ-ঃা-ৌ্]|[া-ৌ]{3}|্[।,;:.)]?$|[া-ী][ি-ৈ]|^[^\w।(\[\"'“‘\-–—…]+$")


def garble(text: str) -> float:
    """share of words that cannot be read: a vowel sign at the start, a dangling hasanta, stacked vowel signs, or symbols only"""
    words = re.sub(r"<[^>]*>|\[\[[^\]|]*\||\]\]|^[#>|*\-\d. ]+", " ", text, flags=re.M).split()
    return sum(bool(_BAD_WORD.search(w)) for w in words) / len(words) if words else 1.0


def better_reading(old: str, new: str) -> bool:
    """OCR replaces a text layer only when it reads clearly better and has not lost the page"""
    return len(new) >= 0.6 * len(old) and garble(new) <= 0.6 * garble(old)
