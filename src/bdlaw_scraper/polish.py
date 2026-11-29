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

_DROP = "".join(map(chr, [*range(0, 9), 0x0b, 0x0c, *range(0x0e, 0x20), 0x200b, 0xfeff, 0xad, 0xfffd]))
_CTRL = re.compile("[" + re.escape(_DROP) + "]")
_TABLE = re.compile(r"<table>.*?</table>", re.S)
_CELL = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S)
_LEADER = re.compile(r"(?<![|\-])(?:\.[ \t]?){8,}|…{3,}|_{8,}|(?<![|:\-])-{8,}(?![|\-])")
_COLNUM = re.compile(r"^\d+\. <!--n:\([০-৯\d]+\)--> (?:\([০-৯\d]+\)[ \t]*){2,}.*$", re.M)
_BLANK = re.compile(r"\n{3,}")
_GENERIC = re.compile(r"^(?:রেজিস্টার্ড নং.*|†iwR.*|Updated till.*|[\w.\-]+|[\w.\- ]*\d{6,}[\w.\- ]*)$")
_BOILER = re.compile(r"(গেজেট|রেজিস্টার্ড|কর্তৃপক্ষ কর্তৃক|^website|প্রকাশিত|গণপ্রজাতন্ত্রী|Registered|GAZETTE|Authority)", re.I)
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


def gazette_date(body: str) -> str:
    m = _DATE.search(body[:1200])
    return m.group(1) if m else ""


def better_title(title: str, body: str) -> str:
    if not _GENERIC.match(title.strip()):
        return title
    cand = ""
    for line in body.split("\n"):
        t = re.sub(r"[#>*_\[\]|]", " ", line).strip()
        if len(t) < 25 or _BOILER.search(t[:40]) or t.startswith("<"):
            continue
        m = _KEYWORD.search(t)
        cand = t[max(0, m.start() - 40):] if m and m.start() < 400 else t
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
