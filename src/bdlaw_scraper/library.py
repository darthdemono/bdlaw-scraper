r"""Where a converted document belongs in the library: Category / Subtype / Year / title.md, by what the document is and not by the website it came from.

  Gazette                      / <year> / <kind of notification> /
  Rulings                      / <court> / <case type> / <year> /
  Law Reports                  / SCOB / <year>, issue N / <division> /
  Laws                         / Acts and Ordinances | Bangladesh Code | Pakistan Code / <year> /
  Regulatory                   / Bangladesh Bank / <department> / <year> /
  Publications                 / BLAST / <kind> /
Pure functions: the path is derived from the source path, the front matter and the first lines of the text.
"""
from __future__ import annotations

import hashlib
import re

MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
YEAR = re.compile(r"\b(19[0-9]{2}|20[0-4][0-9])\b")
BN = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

GAZETTE_KINDS = [
    ("Acts and Ordinances", re.compile(r"(আইন|অধ্যাদেশ)[ \t]*,[ \t]*[০-৯]{4}[ \t]*\([ \t]*[০-৯]{4}[ \t]*সনের")),
    ("Rules, Regulations and Policies", re.compile(r"বিধিমালা|প্রবিধানমালা|প্রবিধান,|নীতিমালা|নির্দেশিকা|বিধি,")),
    ("Statutory Regulatory Orders (SRO)", re.compile(r"এস[ \t.]*আর[ \t.]*ও|S\.?R\.?O\.?[ \t]*(?:No|নং)")),
    ("Tax and Customs", re.compile(r"শুল্ক|মূসক|আয়কর|রাজস্ব বোর্ড|মূল্য সংযোজন")),
    ("Appointments and Postings", re.compile(r"নিয়োগ|পদোন্নতি|বদলি|পদায়ন|প্রেষণ|অবসর|ছুটি|স্থায়ী|পদে")),
    ("Company and Court Notices", re.compile(r"অবসায়ন|[Ll]iquidat|[Ww]inding|কোম্পানি|কোম্পানী|Company|Limited|Ltd")),
    ("Elections", re.compile(r"নির্বাচন|ভোটার")),
    ("Land and Acquisition", re.compile(r"ভূমি|অধিগ্রহণ|হুকুমদখল|জমি")),
    ("Public Notices", re.compile(r"দরপত্র|নিলাম|বিজ্ঞপ্তি")),
    ("Orders", re.compile(r"আদেশ")),
    ("Notifications", re.compile(r"প্রজ্ঞাপন")),
]
CASE_TYPES = [
    ("Writ Petitions", r"\bwrit petition"),
    ("Civil Petitions for Leave", r"\bcivil petition|\bc\.?p\.?l\.?a\b"),
    ("Review Petitions", r"\breview petition|\bcivil review|\bcriminal review"),
    ("Criminal Appeals", r"\bcriminal appeal|\bjail appeal|\bcrl\.? ?appeal|\bdeath reference"),
    ("Criminal Revisions and Miscellaneous", r"\bcriminal revision|\bcriminal misc|\bcrl\.? ?misc|\bcrl\.? ?rev|\bcriminal rule|\bbail\b"),
    ("Civil Appeals", r"\bcivil appeal|\bfirst appeal|\bsecond appeal|\bfirst misc|\bf\.?a\.? ?no|\btitle appeal|\bmiscellaneous appeal"),
    ("Civil Revisions", r"\bcivil revision|\bcivil rule|\brevision"),
    ("Company, Arbitration and Admiralty", r"\bcompany\b|\barbitration|\badmiralty|\binsolvency"),
    ("Tax and Land Matters", r"\btax\b|\bland\b|\bvat\b|\bcustoms\b"),
    ("Contempt", r"\bcontempt"),
]
BB_DEPT = re.compile(r"/circulars/([a-z0-9]+)/", re.I)


def _year(*texts: str) -> str:
    for t in texts:
        m = YEAR.search(t or "")
        if m:
            return m.group(1)
    return "Undated"


def _act_year(title: str, *fallback: str) -> str:
    """an act is filed under the year in its own name (the last one: "Penal Code, 1860"); the upload year is only a fallback"""
    named = YEAR.findall(re.sub(r"\d{4}-\d\d-\d\d[-\d]*", " ", title.translate(BN)))
    return named[-1] if named else _year(*fallback)


def _fm(fm: str, key: str) -> str:
    m = re.search(rf'^{key}: "?([^"\n]*)"?$', fm, re.M)
    return m.group(1).strip() if m else ""


def slug(title: str, rel: str) -> str:
    s = re.sub(r"[\\/:*?\"<>|#^\[\]]+", " ", title)
    s = re.sub(r"\s+", " ", s).strip(" .")
    if len(s) < 6:
        s = re.sub(r"[_\-.]+", " ", rel.rsplit("/", 1)[-1].removesuffix(".md")).strip()
    while len(s.encode("utf-8")) > 170:  # a file name is limited to 255 bytes and a Bengali letter takes three
        s = s[:-5]
    s = s.rstrip(" .")
    return s


def court_of(head: str) -> str:
    up = head.upper()
    a, h = up.find("APPELLATE DIVISION"), up.find("HIGH COURT DIVISION")
    if a < 0 and h < 0:
        return "Court not stated"
    return "Appellate Division" if h < 0 or 0 <= a < h else "High Court Division"


def case_type(title: str, head: str) -> str:
    for t in (title.lower(), head[:400].lower()):  # the title first: the head also quotes other cases
        for name, rx in CASE_TYPES:
            if re.search(rx, t):
                return name
    return "Other Cases"


def gazette_kind(title: str, body: str) -> str:
    head = title + "\n" + body[:2500]
    for name, rx in GAZETTE_KINDS:
        if rx.search(head):
            return name
    return "Other Gazette Items"


def place(rel: str, fm: str, title: str, body: str) -> tuple[list[str], str]:
    """(folders, file name without extension)"""
    src, low = rel.split("/")[0], rel.lower()
    year = _fm(fm, "year")
    name = slug(title, rel)
    head = body[:3000]
    if src == "dppold" and re.search(r"(?i)\b(?:Act|Ordinance|Order|Code),?\s+(?:No\.?\s*[IVXLC\d]+\s+of\s+)?\d{4}", title) and not re.search(r"[০-৯]", title[:20]):
        return ["Laws", "Acts and Ordinances", _year(year, title)], name
    if src == "dppold":
        from .fixes import body_date

        # the issue date, else a full date in the text; never a bare year from the title or file name: that is an act, case or service number
        gd = (_fm(fm, "gazette_date") or body_date(body)).translate(BN)
        y = _year(gd)
        return ["Gazette", y, gazette_kind(title, body)], name
    if src == "scob":
        issue = (re.search(r"issue(\d+)", low) or [None, "?"])[1]
        div = "Appellate Division" if "_ad_" in low or " AD " in title else ("High Court Division" if "_hd_" in low or " HCD " in title else "Reports")
        return ["Law Reports", "SCOB", f"{_year(year, title)}, issue {issue}", div], name
    if src == "bdpil":
        return ["Rulings", "Public Interest Litigation", _year(year, title)], name
    if src == "bb":
        m = BB_DEPT.search(rel)
        dept = m.group(1).upper() if m else "General"
        fy = re.search(r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\d{2}(\d{4})", low) or re.search(r"(19|20)\d{2}", low)
        y = fy.group(1) if fy and len(fy.groups()) and fy.group(1).isdigit() and len(fy.group(1)) == 4 else _year(year, title)
        return ["Regulatory", "Bangladesh Bank", dept, y], name
    if src == "blast":
        kind = "Press Releases" if "pressrelease" in low else "News" if "/news/" in low else "Other"
        return ["Publications", "BLAST", kind], name
    if src == "pakistancode":
        return ["Laws", "Pakistan Code", _act_year(title, year)], name
    if src == "bdcode":
        return ["Laws", "Bangladesh Code", _act_year(title, year)], name
    if "bdlaws.minlaw.gov.bd/upload/act" in low:
        return ["Laws", "Acts and Ordinances", _act_year(title, year, rel)], name
    # courts, ain.bd and the Supreme Court site: rulings
    court = court_of(head)
    if court == "Court not stated":
        court = court_of(body[:15000])
    if court == "Court not stated":  # the court site files Appellate Division judgments under div1 and High Court Division under div2
        court = "Appellate Division" if "/div1/" in low else "High Court Division" if "/div2/" in low else court
    return ["Rulings", court, case_type(title, head), _year(year, title, rel)], name


def unique(folders: list[str], name: str, rel: str, taken: set) -> str:
    base = "/".join(folders) + "/" + name
    k = base.lower()
    if k in taken:
        base = base + "-" + hashlib.md5(rel.encode()).hexdigest()[:6]
        k = base.lower()
    taken.add(k)
    return base + ".md"
