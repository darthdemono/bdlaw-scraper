r"""Lint and repair converted Markdown: one registry of rules, each with a detector and, where possible, an automatic fix.

Every defect reported by hand so far is a rule here, so a run finds the same defect in every document and fixes it in every document:
 lists that start at "(2)" because "(1)" stayed in the paragraph above, items missing from "1 to x" (recovered from the text of the item before),
 wrapped lines mistaken for list items, numbered court paragraphs turned into "Section N" headings or one-item lists, running page headers inside
 paragraphs, Bijoy text inside English judgments, dot leaders, paragraphs cut at a line wrap, tables that are one spaced-out line, wrong titles.
Findings (rule, line, excerpt, fixed) go to the report; whatever a rule detects but cannot fix is listed for the one-time read of the brief.

  repair(text, rel) -> (new_text, findings)
Pure functions: no file access, no network.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

FM = re.compile(r"\A---\n(.*?)\n---\n", re.S)
BN0, BN1 = chr(0x980), chr(0x9ff)

# glyphs that mean "a legacy Bengali font was read as Latin": Bijoy (SutonnyMJ), and the second legacy font of the court PDFs
BIJOY_MARK = set("†‡ˆ‰ŠÒÓ¯ÿ¨ª¬´µ¸¹º¿ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÐÑØÙÚÛÜÝÞßøùúûüýþ‣․")
OTHER_MARK = set("¢¡£¤¥¦" + chr(0xad) + "®")
GLYPH_FIX = {"‣": "ˆ", "․": "Š"}  # pdftotext prints these two Bijoy glyphs under other code points
ABBREV = re.compile(r"(?:\b(?:Mr|Mrs|Ms|Dr|Md|Mst|Nos?|Ltd|vs|Vs|Hon|Sri|Shri|Prof|Adv|St|Rs|Sec|Art|cl|ss|Co|Inc|J|CJ|C\.J|Sd)\.)$")
TERMINAL = (".", ":", ";", "?", "!", "”", '"', ")", "]", "’", "'", "।", "|", ">", "…", "-")
LI = re.compile(r"^( *)\d+\. <!--n:(.*?)-->[ ]?(.*)$")
HEAD = re.compile(r"^(#{1,6}) (.*)$")
SEC_HEAD = re.compile(r"^#{2,6} (?:\[)?(?:Section|ধারা) ([^:\]\n]+?)[:\]] ?(.*?)(?: \^sec-[\w-]+)?$")


@dataclass
class Doc:
    fm: str
    body: str
    rel: str = ""
    kind: str = "other"
    findings: list = field(default_factory=list)
    title: str = ""

    def note(self, rule: str, line: int, text: str, fixed: bool) -> None:
        self.findings.append({"rule": rule, "line": line, "text": text[:140], "fixed": fixed})


def doc_kind(rel: str, fm: str) -> str:
    src, low = rel.split("/")[0], rel.lower()
    if src in ("courts", "scob", "bdpil") or "supremecourt.gov.bd" in low or "ain.bd/wp-content" in low:
        return "judgment"
    if src == "dppold":
        return "gazette"
    if src == "bb":
        return "circular"
    if src in ("bdcode", "pakistancode") or "act_citation:" in fm or "bdlaws.minlaw.gov.bd/upload/act" in low:
        return "act"
    return "other"


_dict: set | None = None


def english_words() -> set:
    global _dict
    if _dict is None:
        try:
            _dict = {w.strip().lower() for w in open("/usr/share/dict/words", encoding="utf-8", errors="ignore")}
        except OSError:
            _dict = set()
    return _dict


def is_english_word(tok: str) -> bool:
    w = re.sub(r"^[^A-Za-z]+|[^A-Za-z]+$", "", tok).lower()
    d = english_words()
    return bool(w) and (w in d or any(w.endswith(x) and (w[: -len(x)] in d or w[: -len(x)] + "e" in d) for x in ("s", "es", "ed", "ing", "ly", "d", "er")))


def _has_mark(s: str) -> bool:
    return any(c in BIJOY_MARK or c in OTHER_MARK for c in s)


# ---- 1. legacy-font text inside English documents --------------------------------------------------------------------------------------
STOP = {"the", "and", "of", "to", "in", "on", "at", "by", "for", "is", "as", "an", "or", "be", "it", "are", "was", "has", "had", "not", "all", "any", "its", "per", "no", "a", "i", "with", "from", "that", "this", "who", "may", "shall", "vs", "mr", "mrs", "dr", "md", "j", "he", "she", "we", "us", "if", "so", "do", "my", "me", "his", "her", "our", "but", "can", "did", "one", "two"}


def _extends(tok: str) -> bool:
    """a plain-Latin token that sits inside a Bijoy run: short, or not an English word"""
    core = re.sub(r"[^A-Za-z]", "", tok)
    if not core or re.search(r"[\d@/]|https?|www", tok) or len(tok) > 16 or any(BN0 <= c <= BN1 for c in tok):
        return False
    low = core.lower()
    if low in STOP:
        return False
    return len(core) <= 3 or low not in english_words()


VOWEL_SIGNS = "".join(map(chr, range(0x9be, 0x9cd)))


def _plausible_bengali(s: str) -> bool:
    """converted Bijoy reads as words: few words that start with a vowel sign, end in a hasanta or carry two vowel signs in a row"""
    words = [w for w in re.split(r"\s+", s) if any(BN0 <= c <= BN1 for c in w)]
    if not words:
        return False
    two = re.compile("[" + VOWEL_SIGNS + "]{2}")
    bad = sum(1 for w in words if w[0] in VOWEL_SIGNS or w.rstrip("।,;:.)\"”’").endswith(chr(0x9cd)) or two.search(w))
    return bad <= max(1, len(words) // 6)


def r_legacy_spans(doc: Doc) -> None:
    from .harvest import bijoy

    out = []
    for n, line in enumerate(doc.body.split("\n"), 1):
        if not _has_mark(line):
            out.append(line)
            continue
        toks = re.findall(r"\s+|\S+", line)
        w = [i for i, t in enumerate(toks) if not t.isspace()]
        marked = [_has_mark(toks[i]) and not any(BN0 <= c <= BN1 for c in toks[i]) for i in w]
        keep = list(marked)
        for k in range(len(w)):
            if marked[k]:
                for step in (-1, 1):
                    j = k + step
                    while 0 <= j < len(w) and not keep[j] and _extends(toks[w[j]]):
                        keep[j] = True
                        j += step
        flag = {w[k]: keep[k] for k in range(len(w))}
        res, i = [], 0
        while i < len(toks):
            if toks[i].isspace() or not flag[i]:
                res.append(toks[i])
                i += 1
                continue
            j, seg = i, []
            while j < len(toks) and (flag.get(j) or (toks[j].isspace() and flag.get(j + 1))):
                seg.append(toks[j])
                j += 1
            run = "".join(seg)
            if run.count(chr(0xad)) + run.count("®") >= 2:
                res.append("[…]")
                doc.note("legacy-other-font", n, run, True)
            else:
                for a, b in GLYPH_FIX.items():
                    run = run.replace(a, b)
                conv = bijoy.convert(run)
                if any(c in BIJOY_MARK for c in conv) or not _plausible_bengali(conv):
                    res.append("[…]")
                    doc.note("legacy-unconverted", n, run, True)
                else:
                    res.append(conv)
                    doc.note("legacy-bijoy-span", n, run, True)
            i = j
        out.append("".join(res))
    doc.body = "\n".join(out)


# ---- 2. separators and leaders -------------------------------------------------------------------------------------------------------
def r_separators(doc: Doc) -> None:
    body = re.sub(r"(?<![|\-:])(?:[-–—−_=]\s?){6,}(?![|\-:])", " — ", doc.body)
    body = re.sub(r"(?<!\.)(?:\.[ \t]?){4,}(?!\.)", " … ", body)
    body = re.sub(r"[ \t]{2,}", " ", body) if "|" not in body else re.sub(r"(?<=\S)[ \t]{2,}(?=\S)", " ", body)
    if body != doc.body:
        doc.note("separator-run", 0, "dot, dash or underscore runs", True)
    doc.body = body


# ---- 3. running page headers and page numbers inside paragraphs ----------------------------------------------------------------------
SCOB_HEAD = re.compile(r"\b\d{1,2} SCOB \[\d{4}\] (?:AD|HCD|HC|App)\b[^\n]{0,160}?\(([^)]{3,80}), (?:J|CJ|C\.J)\)\s*\d{1,3}\b")
TITLE_FOOT = re.compile(r"(?m)^[ \t]*\d{1,3}[ \t]*$")


def r_running_headers(doc: Doc) -> None:
    n = 0

    def drop(m: re.Match) -> str:
        nonlocal n
        n += 1
        return " "

    body = "\n".join(ln if ln.startswith("#") else SCOB_HEAD.sub(drop, ln) for ln in doc.body.split("\n"))
    # a long line repeated three or more times is a page header
    seen: dict[str, int] = {}
    for p in re.split(r"\n\s*\n", body):
        for s in re.findall(r"[A-Za-z][^.\n]{30,110}", p):
            seen[s.strip()] = seen.get(s.strip(), 0) + 1
    for s, c in seen.items():
        if c >= 4 and re.search(r"\d{1,3}\s*$", s + " 0") and s.count(" ") >= 4 and re.search(r"(?i)\bvs?\.?\b|\bversus\b|court|bulletin|dlr|bls", s):
            body = body.replace(s, " ")
            n += c
    if n:
        doc.note("running-header", 0, f"{n} page headers removed", True)
    doc.body = body


# ---- 4. repeated title heading ------------------------------------------------------------------------------------------------------
def r_dup_heading(doc: Doc) -> None:
    seen, out = set(), []
    for ln in doc.body.split("\n"):
        m = HEAD.match(ln)
        if m and m.group(1) == "#":
            k = re.sub(r"\W+", "", m.group(2).lower())
            if k in seen:
                doc.note("duplicate-heading", 0, ln, True)
                continue
            seen.add(k)
        out.append(ln)
    doc.body = "\n".join(out)


# ---- 5. numbered paragraphs of judgments: "Section N" headings and one-item lists become paragraphs with an anchor -----------------------
PARA = re.compile(r"^(\d{1,3})\.[ \t]+(?=[A-Z“\"‘'(\[])(.+)$")


def r_judgment_paragraphs(doc: Doc) -> None:
    if doc.kind not in ("judgment", "circular", "other"):
        return
    last, out = 0, []
    lines = doc.body.split("\n")
    for n, ln in enumerate(lines, 1):
        m = SEC_HEAD.match(ln)
        if m and m.group(1).strip().isdigit():
            num = int(m.group(1))
            out.append(f"**{num}.** {m.group(2).strip()}")
            last = num
            doc.note("section-heading-in-judgment", n, ln, True)
            continue
        m = PARA.match(ln)
        if m and 0 < int(m.group(1)) <= max(last + 12, 12) and int(m.group(1)) >= last:
            num = int(m.group(1))
            out.append(f"**{num}.** {m.group(2)}" if num != last or last == 0 else ln)
            last = max(last, num)
            continue
        out.append(ln)
    doc.body = "\n".join(out)


def r_para_anchors(doc: Doc) -> None:
    """every numbered court paragraph gets an anchor, so "paragraph 14" can link to it"""
    if doc.kind not in ("judgment", "circular", "other"):
        return
    seen: set = set()

    def add(m: re.Match) -> str:
        n = int(m.group(1))
        if n in seen or " ^para-" in m.group(0):
            return m.group(0)
        seen.add(n)
        return m.group(0) + f" ^para-{n}"

    doc.body = re.sub(r"(?m)^\*\*(\d{1,3})\.\*\* .+$", add, doc.body)


def r_headings_too_long(doc: Doc) -> None:
    """a section heading that is really a sentence of the text (the converter promoted the first numbered line)"""
    out = []
    for n, ln in enumerate(doc.body.split("\n"), 1):
        m = SEC_HEAD.match(ln)
        if m and (len(m.group(2)) > 140 or m.group(2).rstrip().endswith((",", ";"))) and doc.kind == "act":
            out.append(f"{m.group(1).strip()}. {m.group(2).strip()}")
            doc.note("heading-is-sentence", n, ln, True)
        else:
            out.append(ln)
    doc.body = "\n".join(out)


# ---- 6. paragraphs cut at a line wrap or a page break ---------------------------------------------------------------------------------
def _plain(block: str) -> bool:
    s = block.lstrip()
    return bool(s) and not s.startswith(("#", "|", "<", ">", "- ", "* ", "!", "[^", "1. <!--", "=", "---")) and not LI.match(block.split("\n")[0])


def r_join_broken(doc: Doc) -> None:
    blocks = re.split(r"\n{2,}", doc.body)
    out: list[str] = []
    joined = 0
    for b in blocks:
        if out and _plain(out[-1]) and _plain(b) and "\n" not in out[-1].strip():
            prev, cur = out[-1].rstrip(), b.lstrip()
            cut = not prev.endswith(TERMINAL) or ABBREV.search(prev)
            lower = cur[:1].islower() or re.match(r"\(\w{1,4}\)\s+[a-z]", cur) is not None
            dotless = re.search(r"\b(?:Mr|Mrs|Ms|Dr|Md|Mst|No|Nos|Hon|Prof|Sri|Shri|St)\s*$", prev) is not None
            date_cut = re.search(r"\d{1,2}\s*$", prev) and re.match(r"\d{2}\.\d{4}", cur)
            if cut and (lower or dotless or ABBREV.search(prev) or date_cut) and len(prev) > 3:
                sep = "." if date_cut else (". " if dotless and cur[:1].isupper() else ("." if dotless else " "))
                out[-1] = prev + sep + cur
                joined += 1
                continue
        out.append(b)
    if joined:
        doc.note("paragraph-cut", 0, f"{joined} paragraphs joined", True)
    doc.body = "\n\n".join(out)


# ---- 7. lists ---------------------------------------------------------------------------------------------------------------------------
def _norm_marker(m: str) -> str:
    return m.strip().strip("().").strip()


def _marker_kind(m: str):
    s = _norm_marker(m)
    if s.isdigit():
        return "dec", int(s)
    if len(s) == 1 and s.isalpha() and s.islower() and s.isascii():
        return "lalpha", ord(s) - 96
    if len(s) == 1 and s.isalpha() and s.isupper() and s.isascii():
        return "ualpha", ord(s) - 64
    bn = s.translate(str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789"))
    if bn.isdigit():
        return "bdec", int(bn)
    return None, 0


def _marker_str(kind: str, n: int, like: str) -> str:
    core = {"dec": str(n), "lalpha": chr(96 + n), "ualpha": chr(64 + n), "bdec": str(n).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))}[kind]
    return like.replace(_norm_marker(like), core, 1)


def r_lists(doc: Doc) -> None:
    lines = doc.body.split("\n")
    # 7a. a wrapped line that starts with "(7) of Article ..." is not an item: write it back as text
    for i, ln in enumerate(lines):
        m = LI.match(ln)
        if not m or m.group(1):
            continue
        kind, v = _marker_kind(m.group(2))
        if kind not in ("dec", "lalpha") or not m.group(3)[:1].islower():
            continue
        before = next((lines[j] for j in range(i - 1, -1, -1) if lines[j].strip()), "")
        if kind == "lalpha" and (v != 1 or not before or before.rstrip().endswith((".", ":", ";", "?", "!", "—", "–", "-", "”", '"')) or LI.match(before)):
            continue
        prev = next((LI.match(lines[j]) for j in range(i - 1, max(i - 3, -1), -1) if lines[j].strip()), None)
        nxt = next((LI.match(lines[j]) for j in range(i + 1, min(i + 3, len(lines))) if lines[j].strip()), None)
        pk = _marker_kind(prev.group(2)) if prev and not prev.group(1) else (None, -9)
        nk = _marker_kind(nxt.group(2)) if nxt and not nxt.group(1) else (None, -9)
        if pk != (kind, v - 1) and nk != (kind, v + 1):
            lines[i] = f"({_norm_marker(m.group(2))}) {m.group(3)}"
            doc.note("list-wrapped-line", i + 1, ln, True)
    # 7b. "(1)" left in the paragraph above a list that starts at "(2)"
    for i, ln in enumerate(lines):
        m = LI.match(ln)
        if not m or (i and LI.match(lines[i - 1])):
            continue
        kind, v = _marker_kind(m.group(2))
        if kind not in ("dec", "lalpha", "ualpha") or v != 2:
            continue
        j = i - 1
        while j >= 0 and not lines[j].strip():
            j -= 1
        first = {"dec": "1", "lalpha": "a", "ualpha": "A"}[kind]
        p = re.match(rf"^([“\"‘']?)\(({first})\)[ \t]+(.*)$", lines[j]) if j >= 0 else None
        if p and not LI.match(lines[j]):
            like = m.group(2)
            lines[j] = f"{m.group(1)}1. <!--n:{_marker_str(kind, 1, like)}--> {p.group(1)}{p.group(3)}"
            if j + 1 < i:
                del lines[j + 1 : i]
            doc.note("list-first-item-missing", j + 1, lines[j], True)
            break
    # 7c. an item that holds the next markers in its text: "(a) to prescribe ...; and (b) to inquire ..."
    i = 0
    while i < len(lines):
        m = LI.match(lines[i])
        if m:
            kind, v = _marker_kind(m.group(2))
            if kind:
                want = _marker_str(kind, v + 1, m.group(2))
                nxt = next((LI.match(lines[j]) for j in range(i + 1, min(i + 4, len(lines))) if lines[j].strip()), None)
                has_next = nxt is not None and len(nxt.group(1)) == len(m.group(1)) and _marker_kind(nxt.group(2)) == (kind, v + 1)
                cut = re.search(rf"(?:^|[\s;,])(\({re.escape(_norm_marker(want))}\))[ \t]+(?=\S)", m.group(3)) if not has_next else None
                if cut and cut.start(1) > 8:
                    left, right = m.group(3)[: cut.start(1)].rstrip(), m.group(3)[cut.end(1):].lstrip()
                    left = re.sub(r"[ ,;]*(and|or)$", r"\g<0>", left)
                    lines[i] = f"{m.group(1)}1. <!--n:{m.group(2)}--> {left}"
                    lines.insert(i + 1, f"{m.group(1)}1. <!--n:{want}--> {right}")
                    doc.note("list-item-missing", i + 1, want, True)
        i += 1
    doc.body = "\n".join(lines)
    # 7d. what is still out of order is reported, not guessed at
    prev: dict[int, tuple] = {}
    for n, ln in enumerate(doc.body.split("\n"), 1):
        m = LI.match(ln)
        if not m:
            continue
        d, k = len(m.group(1)), _marker_kind(m.group(2))
        if k[0] in ("dec", "bdec") and d in prev and prev[d][0] == k[0] and k[1] > prev[d][1] + 1 and k[1] - prev[d][1] < 8:
            doc.note("list-gap", n, f"{_norm_marker(m.group(2))} follows {prev[d][1]}", False)
        prev[d] = k
        for dd in [x for x in prev if x > d]:
            del prev[dd]


# ---- 7e. the vault's clause anchors: ^sec-<section>-<clause>-<subclause>, so a reference can land on the clause --------------------------
def r_clause_anchors(doc: Doc) -> None:
    if doc.kind != "act":
        return
    sec, stack, out, n = "", {}, [], 0
    for ln in doc.body.split("\n"):
        h = re.search(r" \^(sec-[\w-]+)\s*$", ln)
        if ln.startswith("#") and h:
            sec, stack = h.group(1), {}
            out.append(ln)
            continue
        m = LI.match(ln)
        if m and sec:
            d = len(m.group(1)) // 3
            stack[d] = re.sub(r"[^0-9a-z]", "", _norm_marker(m.group(2)).lower()) or "x"
            for dd in [x for x in stack if x > d]:
                del stack[dd]
            if not re.search(r" \^sec-[\w-]+\s*$", ln):
                path = "-".join(stack[i] for i in sorted(stack) if i <= d)
                ln = f"{ln} ^{sec}-{path}"
                n += 1
        out.append(ln)
    if n:
        doc.note("clause-anchors", 0, f"{n} clauses anchored", True)
    doc.body = "\n".join(out)


# ---- 8. a list after a line ending in ":" is set in from the margin ---------------------------------------------------------------------
def r_colon_indent(doc: Doc) -> None:
    lines, out, i = doc.body.split("\n"), [], 0
    while i < len(lines):
        ln = lines[i]
        out.append(ln)
        if ln.rstrip().endswith(":") and _plain(ln) and not LI.match(ln):
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and LI.match(lines[j]) and not LI.match(lines[j]).group(1):
                k = j
                while k < len(lines) and (LI.match(lines[k]) or lines[k].startswith("   ") or not lines[k].strip()) and not (not lines[k].strip() and (k + 1 >= len(lines) or not (LI.match(lines[k + 1]) or lines[k + 1].startswith("   ")))):
                    k += 1
                out.extend(["", '<div class="indent">', ""] + lines[j:k] + ["", "</div>"])
                doc.note("list-after-colon", i + 1, ln, True)
                i = k
                continue
        i += 1
    doc.body = "\n".join(out)


# ---- 9. tables -------------------------------------------------------------------------------------------------------------------------
TABLE = re.compile(r"<table>(.*?)</table>", re.S)
ROW = re.compile(r"<tr>(.*?)</tr>", re.S)
CELL = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S)


def _cells(block: str) -> list[list[str]]:
    return [[html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in CELL.findall(r)] for r in ROW.findall(block)]


def r_tables(doc: Doc) -> None:
    def fix(m: re.Match) -> str:
        rows = [[c for c in r if c] for r in _cells(m.group(0))]
        rows = [r for r in rows if r]
        if not rows:
            doc.note("table-empty", 0, "", True)
            return ""
        wide = max(len(r) for r in rows)
        sentences = sum(1 for r in rows for c in r if re.search(r"[.;:]\s", c) and len(c) > 60)
        if wide == 1 or len(rows) == 1 or (len(rows) == 2 and wide <= 2 and not sentences) or (sentences and wide == 2 and len(rows) <= 2):
            doc.note("table-is-text", 0, " | ".join(rows[0])[:100], True)
            return "\n\n".join(" ".join(r) for r in rows)
        return m.group(0)

    doc.body = TABLE.sub(fix, doc.body)


# ---- 10. document quality: text that is OCR noise --------------------------------------------------------------------------------------
_SYM = re.compile(r"[A-Za-z][~·•|\\^{}<>=+*\x60][A-Za-z]|[A-Za-z]{2,}[~·•\\^{}<>\x60]|[~·•\\^{}\x60][A-Za-z]{2,}")
_MIX = re.compile(r"(?=.*\d)(?=.*[A-Za-z])(?!(?:\d+(?:st|nd|rd|th)|\d+[A-Za-z]|[A-Za-z]\d+|\d+(?:am|pm|AD|BC|kg|km|cm|mm|ml|mg|lb|ft|in|sq))$)[A-Za-z0-9]{4,}$")


def quality(body: str) -> float:
    """share of tokens with symbols or digits inside a word, the signature of a bad OCR layer (median document 0.0, a bad scan 0.07)"""
    toks = body[:80000].split()
    if len(toks) < 60:
        return 0.0
    return sum(1 for t in toks if _SYM.search(t) or _MIX.match(t)) / len(toks)


def r_quality(doc: Doc) -> None:
    letters = sum(c.isalpha() for c in doc.body[:20000]) or 1
    latin = sum(c.isascii() and c.isalpha() for c in doc.body[:20000])
    q = quality(doc.body)
    if latin / letters > 0.6 and q > 0.06 and doc.kind in ("act", "judgment", "other"):
        doc.note("ocr-noise", 0, f"noise ratio {q:.3f}", False)


# ---- 11. title ---------------------------------------------------------------------------------------------------------------------------
CASE = re.compile(
    r"\b((?:CIVIL|CRIMINAL|WRIT|FIRST|SECOND|COMPANY|ADMIRALTY|ARBITRATION|REVIEW|DEATH|JAIL|SPECIAL|MISC(?:ELLANEOUS)?|TAX|LAND|HABEAS|CONTEMPT|"
    r"Civil|Criminal|Writ|First|Second|Company|Admiralty|Arbitration|Review|Death|Jail|Special|Misc(?:ellaneous)?|Tax|Land|Contempt)"
    r"(?:\s+[A-Za-z]{2,14}){0,5}?\s+(?:NO\.?|No\.?|Nos\.?|NOS\.?)\s*[\d()/,&\-A-Za-z ]{1,24}?\s+(?:OF|of)\s+\d{4})"
)
PARTIES = re.compile(r"([^\n]{4,90}?)[\s.…,]*(?:[\w-]+[- ])?(?:Petitioners?|Appellants?|Applicants?|Plaintiffs?)\s*[-–]*\s*(?:VERSUS|Versus|vs\.?|V/S)\s*[-–]*\s*([^\n]{3,80}?)[\s.…,]*(?:Respondents?|Opposite|Defendants?|Opp\.?)")
BAD_TITLE = re.compile(r"^[\W\d_]*$")


def _titleish(t: str) -> str:
    return re.sub(r"\s+", " ", t.title() if t.isupper() else t).strip()


def derive_title(body: str, old: str, rel: str) -> str:
    letters = sum(c.isalpha() for c in old)
    good = len(old) >= 6 and letters >= 0.5 * len(old) and not BAD_TITLE.match(old)
    head = body[:4000]
    if doc_kind(rel, "") == "judgment":
        m = CASE.search(head)
        if m:
            cand = _titleish(m.group(1)).replace("No.", "No.").strip()
            if not re.search(r"\d", old):  # a court heading, a bench line or a bare word, not a title
                pm = PARTIES.search(head)
                if pm:
                    a, b = (re.sub(r"[\s.…,\-]+$", "", re.sub(r"\s+", " ", x)).strip() for x in pm.groups())
                    if len(a) > 3 and len(b) > 2:
                        return (f"{a[:70].rstrip()} v {b[:50].rstrip()}, {cand}")[:170]
                return cand
            if not good or (cand.lower() != old.lower() and old.lower() not in cand.lower() and CASE.search(old) and CASE.search(old).group(1).lower() != m.group(1).lower()):
                return cand
    if good:
        return old
    m = re.search(r"(?m)^[ \t]*(?:THE\s+)?([A-Z][A-Za-z ,'()&-]{6,100}\b(?:ACT|ORDINANCE|CODE|ORDER|REGULATIONS?)[ ,]*(?:\d{4})?)", head)
    if m:
        return _titleish(m.group(1))
    m = re.search(r"((?:[A-Z][\w'&-]*\s+){1,8}(?:Act|Ordinance|Code|Order),?\s+\d{4})", head)
    if m:
        return m.group(1).strip()
    for ln in body.split("\n"):
        t = re.sub(r"[#>*_\[\]|]", " ", ln).strip()
        if len(t) > 25 and sum(c.isalpha() for c in t) > 0.6 * len(t):
            from .fixes import cut_title

            return cut_title(re.sub(r"\s+", " ", t))
    return old


RULES = [
    ("legacy-spans", "Bijoy or other legacy-font text inside a document", r_legacy_spans),
    ("separators", "dot, dash and underscore runs", r_separators),
    ("running-headers", "page headers repeated inside paragraphs", r_running_headers),
    ("duplicate-heading", "title heading repeated in the body", r_dup_heading),
    ("heading-is-sentence", "section heading that is a sentence of the text", r_headings_too_long),
    ("judgment-paragraphs", "numbered court paragraphs written as Section headings or one-item lists", r_judgment_paragraphs),
    ("lists", "lists: missing first item, wrapped lines, items missing from the sequence", r_lists),
    ("paragraph-cut", "paragraph cut at a line wrap", r_join_broken),
    ("paragraph-anchors", "anchor on every numbered court paragraph", r_para_anchors),
    ("clause-anchors", "anchor on every clause of an act", r_clause_anchors),
    ("list-after-colon", "list after a colon set in from the margin", r_colon_indent),
    ("tables", "tables that are really one spaced-out line, and empty tables", r_tables),
    ("quality", "text that is OCR noise (queue for OCR)", r_quality),
]


def repair(text: str, rel: str = "") -> tuple[str, list]:
    m = FM.match(text)
    fm, body = (m.group(1), text[m.end():]) if m else ("", text)
    doc = Doc(fm=fm, body=body, rel=rel, kind=doc_kind(rel, fm))
    for _id, _d, fn in RULES:
        fn(doc)
    body = re.sub(r"\n{3,}", "\n\n", doc.body).strip() + "\n"
    old = (re.search(r'^title: (.*)$', fm, re.M) or [None, '""'])[1].strip().strip('"')
    new = derive_title(body, old, rel)
    if new != old:
        import json

        fm = re.sub(r"^title: .*$", lambda _m: "title: " + json.dumps(new, ensure_ascii=False), fm, count=1, flags=re.M) if old or "title:" in fm else fm
        doc.note("title", 0, f"{old[:50]} -> {new[:60]}", True)
    return ("---\n" + fm + "\n---\n" if m else "") + body, doc.findings
