r"""Clean one converted Markdown document of the garbage the PDF conversion leaves behind, and give it a usable title.

 - control characters, zero-width space, BOM, soft hyphens and the replacement character are dropped (the zero-width non-joiner and joiner stay: Bengali spelling needs them)
 - HTML tables whose cells are noise (a font that could not be decoded) are removed; real ones stay
 - dot, dash and underscore leaders become one ellipsis; the "(১) (২) (৩) ..." column-number rows of gazette forms are dropped
 - generic titles ("রেজিস্টার্ড নং ডি এ-১", a bare file name) are replaced by the first meaningful words, with the gazette date when one is printed
Pure functions, no file access.
"""
from __future__ import annotations

import html
import re
import unicodedata

_DROP = "".join(map(chr, [*range(0, 9), 0x0b, 0x0c, *range(0x0e, 0x20), 0x200b, 0xfeff, 0xad, 0xfffd]))
_CTRL = re.compile("[" + re.escape(_DROP) + "]")
_TABLE = re.compile(r"<table>.*?</table>", re.S)
_CELL = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S)
_LEADER = re.compile(r"(?<![|\-])(?:\.[ \t]?){8,}|…{3,}|_{8,}|(?<![|:\-])-{8,}(?![|\-])")
_COLNUM = re.compile(r"^\d+\. <!--n:\([০-৯\d]+\)--> (?:\([০-৯\d]+\)[ \t]*){2,}.*$", re.M)
_BLANK = re.compile(r"\n{3,}")
_GENERIC = re.compile(r"^(?:রেজিস্টার্ড নং.*|†iwR.*|Updated till.*|[\w.\-]+|[\w.\- ]*\d{6,}[\w.\- ]*)$")
_BOILER = re.compile(r"(গেজেট|রেজিস্টার্ড|কর্তৃপক্ষ কর্তৃক|^website|প্রকাশিত|গণপ্রজাতন্ত্রী|Registered|GAZETTE|Authority|মুদ্রণালয়|মুদ্রিত|উপপরিচালক|উপসচিব|বাংলাদেশ ফরম)", re.I)
_MONTH = "জানুয়ারি|ফেব্রুয়ারি|মার্চ|এপ্রিল|মে|জুন|জুলাই|আগস্ট|সেপ্টেম্বর|অক্টোবর|নভেম্বর|ডিসেম্বর"
_DATE = re.compile(rf"((?:{_MONTH})[ \t]+[০-৯]{{1,2}},[ \t]*[০-৯]{{4}})")
_KEYWORD = re.compile(r"(প্রজ্ঞাপন|বিজ্ঞপ্তি|অধ্যাদেশ|প্রবিধানমালা|বিধিমালা|আদেশ|আইন)")
_ODD = "".join(map(chr, [0xad, 0xa1, 0xa2, 0xa3, 0xae, 0xb7, 0xd1, 0xbb]))


def strip_ctrl(s: str) -> str:
    return _CTRL.sub("", s)


def noisy_table(block: str) -> bool:
    cells = [html.unescape(c).strip() for c in _CELL.findall(block)]
    text = " ".join(cells)
    letters = sum(ch.isalpha() for ch in text)
    words = re.findall(r"[^\W\d_]{3,}", text)
    return not text or letters < 0.5 * max(len(text.replace(" ", "")), 1) or len(words) < max(1, len(cells) // 4)


def clean_body(body: str) -> str:
    body = _CTRL.sub("", body)
    body = re.sub(r"(?<!\\)\$", r"\\$", body)  # the site reads $...$ as maths; in these documents a dollar sign is a currency sign
    body = _TABLE.sub(lambda m: "" if noisy_table(m.group(0)) else m.group(0), body)
    body = _COLNUM.sub("", body)
    out = []
    for line in body.split("\n"):
        if not line.lstrip().startswith("|"):
            line = _LEADER.sub(" … ", line)
        out.append(line.rstrip())
    return _BLANK.sub("\n\n", "\n".join(out)).strip() + "\n"


_BNDIG = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
_HEADDATE = re.compile(r"প্রকাশিত\s+(?:[^\s,]+,)?\s*([^\s,\d০-৯]{2,14})\s+([০-৯0-9]{1,2}),?\s*([০-৯0-9]{4})")
_ENMONTH = {"january": "জানুয়ারি", "february": "ফেব্রুয়ারি", "march": "মার্চ", "april": "এপ্রিল", "may": "মে", "june": "জুন", "july": "জুলাই", "august": "আগস্ট", "september": "সেপ্টেম্বর", "october": "অক্টোবর", "november": "নভেম্বর", "december": "ডিসেম্বর"}
_FOOTDATE = re.compile(r"গেজেট,?\s*(?:অতিরিক্ত,?\s*)?([^\s,\d০-৯]{2,14})\s+([০-৯0-9]{1,2}),\s*([০-৯0-9]{4})")

def bad_gazette_title(t: str) -> bool:
    return not t or "!--n" in t or bool(re.match(r"^(?:[\d০-৯]+[.\s]+)+", t)) or unicodedata.category(t[0]).startswith("M")


def gazette_date(body: str) -> str:
    """the issue date printed in the masthead ("প্রকাশিত বুধবার, মে ২০, ২০২০"), digits in Bengali; "" when none"""
    m = _HEADDATE.search(body[:2500])
    if m:
        mon = m.group(1)
        mon = _ENMONTH.get(mon.lower(), mon)
        return f"{mon} {m.group(2).translate(_BNDIG)}, {m.group(3).translate(_BNDIG)}"
    m = _FOOTDATE.search(body)
    if m:
        return f"{_ENMONTH.get(m.group(1).lower(), m.group(1))} {m.group(2).translate(_BNDIG)}, {m.group(3).translate(_BNDIG)}"
    m = _DATE.search(body[:1200])
    return m.group(1) if m else ""


_REF = re.compile(r"নং\s*[০-৯0-9][০-৯0-9.\-/ ]{6,}[০-৯0-9]")


def _from_word(text: str, at: int) -> str:
    """text from about `at`, starting at a sentence or word boundary and never inside a word"""
    if at <= 0:
        return text
    cut = text.rfind("। ", 0, at + 40)
    if cut >= at:
        return text[cut + 2:]
    space = text.find(" ", at - 1)
    return text[space + 1:] if space >= 0 else text


def gazette_title(body: str) -> str:
    """title of a gazette notice from its first lines: the subject after the file number, else the issuing office and the kind of notice; "" when nothing usable"""
    text = re.sub(r"\s+", " ", re.sub(r"^#.*$|[#>*_\[\]|]", " ", body[:3500], flags=re.M)).strip()
    m = _HEADDATE.search(text)
    if not m:
        return ""
    rest = text[m.end():].lstrip(" ]")
    rest = re.sub(r"^(?:গণপ্রজাতন্ত্রী\s+বাংলাদেশ\s+সরকার\s*)", "", rest)
    r = _REF.search(rest[:600])
    if r:
        cand = rest[r.end():].strip(" :-")
    else:
        k = _KEYWORD.search(rest[:500])
        cand = _from_word(rest, k.start() - 60) if k else rest
    cand = re.sub(r"^[\d০-৯)(.\-/\s]+", "", re.sub(r"^[^\w]+", "", cand)).strip()
    if len(cand) < 12:
        return ""
    if len(cand) > 100:
        cand = cand[:100].rsplit(" ", 1)[0] + " …"
    d = gazette_date(body)
    return f"{cand} ({d})" if d else cand


def garbled(body: str) -> bool:
    """a text layer that is mostly symbols or Latin look-alikes of Bengali: unreadable, goes to the OCR queue instead of the library"""
    from .lint import quality
    s = body[:20000]
    letters = sum(c.isalpha() for c in s) or 1
    bn = sum(chr(0x980) <= c <= chr(0x9ff) for c in s)
    return quality(body) > 0.12 or (bn / letters < 0.1 and quality(body) > 0.06 and sum(c.isascii() and c.isalpha() for c in s) / letters > 0.6 and "<!--n" in s)


def better_title(title: str, body: str) -> str:
    if not _GENERIC.match(title.strip()):
        return title
    cand = ""
    for line in body.split("\n"):
        t = re.sub(r"[#>*_\[\]|]", " ", re.sub(r"<!--n:[^>]*-->|^\s*\d+\.\s+", " ", line)).strip()
        if len(t) < 25 or _BOILER.search(t[:40]) or t.startswith("<"):
            continue
        m = _KEYWORD.search(t)
        cand = _from_word(t, m.start() - 40) if m and m.start() < 400 else t
        break
    cand = re.sub(r"\s+", " ", cand).strip()
    if len(cand) > 100:
        cand = cand[:100].rsplit(" ", 1)[0] + " …"
    d = gazette_date(body)
    return (cand + (f" ({d})" if d and d not in cand else "")) if cand else title


def too_small(body: str) -> bool:
    return len(re.sub(r"\s+", "", re.sub(r"<[^>]+>|[#>*_|\-]", "", body))) < 250


def other_legacy(body: str) -> bool:
    """the second legacy encoding seen in court PDFs (soft hyphen, Latin-1 punctuation as letters): not Bijoy, cannot be converted here"""
    n = len(body) or 1
    odd = sum(body.count(c) for c in _ODD)
    bn = sum(chr(0x980) <= c <= chr(0x9ff) for c in body)
    return odd / n > 0.01 and bn / n < 0.1
