"""Bijoy (SutonnyMJ) ASCII text -> Unicode Bengali, for legacy gazette PDFs whose text layer is Bijoy noise.

Character tables are in bijoy_maps.json, taken from the open-source bijoy2unicode package (tables only; the rearrangement below is a
local port that works per whitespace-delimited word so it stays linear on long documents).
Pure-Latin tokens that are real English words (case-insensitive, /usr/share/dict/words) are left alone, since Bijoy PDFs mix in Times-font English.
"""
import html, json, re
from pathlib import Path

_M = json.loads((Path(__file__).with_name("bijoy_maps.json")).read_text(encoding="utf-8"))
_PRE = [(re.compile(k), v) for k, v in _M["preConversionMap"]]
# the gazette PDFs' font encodes these differently from the stock Bijoy table (checked against 51190_53642.pdf)
_OVER = {chr(0xd0): "ণ্ড", chr(0xcd): "্ত", chr(0xff): "ক্ষ", chr(0xf8): "্ল"}  # 0xf8 is the l-phala glyph in these gazettes (it printed ল্ল and শ্ল as স্ন)
_M["conversionMap"] = [(k, _OVER.get(k, v)) for k, v in _M["conversionMap"]] + [(k, v) for k, v in _OVER.items() if k not in dict(_M["conversionMap"])]
_MAIN = dict(_M["conversionMap"])
_MAIN_RE = re.compile("|".join(k for k, _ in _M["conversionMap"]))
_ESC = [(re.compile(k), v) for k, v in _M["conversionMap"] if k.startswith(chr(92))]
_PRO = _M["proConversionMap"]
_POST = [(re.compile(k), v.replace(chr(92), "")) for k, v in _M["postConversionMap"]]


def _lookup(m):
    s = m.group(0)
    if s in _MAIN:
        return _MAIN[s]
    for rx, v in _ESC:
        if rx.fullmatch(s):
            return v
    return s


_CACHE = {}


def _main(s):
    return _MAIN_RE.sub(_lookup, s)


I_KAR, E_KAR, OI_KAR = chr(0x9bf), chr(0x9c7), chr(0x9c8)
AA_KAR, O_KAR, OU_KAR, OU_LEN = chr(0x9be), chr(0x9cb), chr(0x9cc), chr(0x9d7)
PRE_KAR = {I_KAR, E_KAR, OI_KAR}
POST_KAR = {AA_KAR, O_KAR, OU_KAR, OU_LEN, chr(0x9c1), chr(0x9c2), chr(0x9c0), chr(0x9c3)}
KAR = PRE_KAR | POST_KAR
CONS = set("কখগঘঙচছজঝঞটঠডঢণতথদধনপফবভমযরলশষসহড়ঢ়য়ৎংঃঁ")
HAL = chr(0x9cd)
NUKTA = chr(0x981)
RA = chr(0x9b0)


def _c(s, i):
    return s[i] if 0 <= i < len(s) else ""


def _back(s, i):
    j = 1
    while i - j >= 0:
        if _c(s, i - j) in CONS and _c(s, i - j - 1) == HAL:
            j += 2
        elif j == 1 and _c(s, i - j) in KAR:
            j += 1
        else:
            break
    if _c(s, i - j) in PRE_KAR:
        j += 1
    return j


def _rearrange(s):
    i = 0
    while i < len(s):
        if i > 0 and s[i] == RA and _c(s, i + 1) == HAL and s[i - 1] != HAL:
            j = _back(s, i)
            s = s[: i - j] + s[i] + s[i + 1] + s[i - j : i] + s[i + 2 :]
            i += 1
        i += 1
    for k, v in _PRO:
        s = s.replace(k, v)
    i = 0
    while i < len(s):
        if i > 0 and s[i] == HAL and (_c(s, i - 1) in KAR or _c(s, i - 1) == NUKTA) and i < len(s) - 1:
            s = s[: i - 1] + s[i] + s[i + 1] + s[i - 1] + s[i + 2 :]
        if 0 < i < len(s) - 1 and s[i] == HAL and s[i - 1] == RA and _c(s, i - 2) != HAL and s[i + 1] in KAR:
            s = s[: i - 1] + s[i + 1] + s[i - 1] + s[i] + s[i + 2 :]
        if i < len(s) - 1 and s[i] in PRE_KAR and not s[i + 1].isspace():
            j = 1
            while i + j < len(s) - 1 and s[i + j] in CONS and _c(s, i + j + 1) == HAL:
                j += 2
            t = s[:i] + s[i + 1 : i + j + 1]
            l = 0
            if s[i] == E_KAR and _c(s, i + j + 1) == AA_KAR:
                t += O_KAR
                l = 1
            elif s[i] == E_KAR and _c(s, i + j + 1) == OU_LEN:
                t += OU_KAR
                l = 1
            else:
                t += s[i]
            s = t + s[i + j + l + 1 :]
            i += j
        if i < len(s) - 1 and s[i] == NUKTA and s[i + 1] in POST_KAR:
            s = s[:i] + s[i + 1] + s[i] + s[i + 2 :]
        i += 1
    return s


_WORDS = None


_URL = re.compile(r"(?i)(^www\.|https?|@|\.(gov|com|org|net|bd|pdf|html?|php)\b)")
_EXTRA = {"website", "email", "online", "gazette", "schedule", "section", "chapter", "download", "address", "mobile", "phone", "fax", "tel", "web", "page"}
_ABBR = {"no", "nos", "ltd", "dr", "mr", "mrs", "ms", "md", "bd", "pvt", "co", "inc", "etc", "vs", "tk", "sl", "pdf"}
_SUFFIX = ("ing", "tion", "ment", "ness", "ed", "ly", "es", "s")
_BIJOY_WORDS = {"aviv"}  # Bijoy for ধারা, and also an English word, so the dictionary test would keep it


def _english_word(w):
    w = w.lower()
    if w in _WORDS or w in _EXTRA:
        return True
    return any(w.endswith(x) and (w[: -len(x)] in _WORDS or w[: -len(x)] + "e" in _WORDS) for x in _SUFFIX)


def _english_token(tok):
    """a token that is plainly English or a URL: every alphabetic run of 4+ letters is a dictionary word, and there is at least one such run"""
    if _URL.search(tok):
        return True
    core = re.sub(r"^[^A-Za-z]+|[^A-Za-z]+$", "", tok)
    if re.fullmatch(r"[IVXLCDM]{2,}", core) or core.lower() in _ABBR:  # roman numerals and common abbreviations set in the English font
        return True
    runs = re.findall(r"[A-Za-z]+", tok)
    if any(r.lower() in _BIJOY_WORDS for r in runs):
        return False
    long_ = [r for r in runs if len(r) >= 4]
    if not long_ or re.search(r"[^\x00-\x7f]", tok):
        return False
    _english("x")
    return all(_english_word(r) for r in long_) and all(len(r) >= 4 or r.lower() in _WORDS for r in runs)


def _english(tok):
    global _WORDS
    if _WORDS is None:
        try:
            _WORDS = {w.strip().lower() for w in open("/usr/share/dict/words", encoding="utf-8", errors="ignore")}
        except OSError:
            _WORDS = set()
    return tok.lower() in _WORDS


_FUNC = {"the", "and", "of", "to", "in", "on", "at", "by", "for", "is", "as", "an", "or", "be", "it", "are", "was", "has", "had", "not", "all", "any", "its", "per", "no", "a", "i", "with", "from", "that", "this", "who", "may", "shall", "act", "law", "tax", "fee", "vat", "rule", "ltd", "inc", "co", "bd"}


def _protected(toks):
    """flags per token: plain English or URL, plus short function words that sit next to such a token ("of the Act")"""
    flags = [bool(t) and not t.isspace() and _english_token(t) for t in toks]
    words = [i for i, t in enumerate(toks) if t and not t.isspace()]
    for order in (words, words[::-1]):
        prev = None
        for i in order:
            core = re.sub(r"^[^A-Za-z]+|[^A-Za-z]+$", "", toks[i]).lower()
            if not flags[i] and core in _FUNC and prev is not None and flags[prev] and toks[i].isascii():
                flags[i] = True
            prev = i
    return flags


_LATIN_FONT = re.compile(r"(?i)times|arial|calibri|cambria|verdana|tahoma|garamond|georgia|courier|century|helvetica|book ?antiqua|bookman|trebuchet")


def _core(tok):
    return re.sub(r"^[^A-Za-z0-9]+|[^A-Za-z0-9]+$", "", tok)


def latin_words(xml):
    """from `pdftohtml -xml` output: the words the PDF only ever prints in a Latin font, so they are never Bijoy"""
    latin = {i for i, family in re.findall(r'<fontspec id="(\d+)"[^>]*family="([^"]*)"', xml) if _LATIN_FONT.search(family)}
    seen = (set(), set())
    for font, inner in re.findall(r'<text [^>]*font="(\d+)"[^>]*>(.*?)</text>', xml):
        seen[font in latin].update(map(_core, html.unescape(re.sub(r"<[^>]+>", "", inner)).split()))
    return frozenset(w for w in seen[1] - seen[0] if w and w.isascii())


def convert(text, keep=frozenset()):
    for rx, v in _PRE:
        text = rx.sub(v, text)
    toks = re.split(r"(\s+)", text)
    flags = [f or bool(t) and t.isascii() and _core(t) in keep for t, f in zip(toks, _protected(toks))]
    out = []
    for tok, eng in zip(toks, flags):
        if not tok or tok.isspace():
            out.append(tok)
        elif eng:
            out.append(tok)
        elif tok in _CACHE:
            out.append(_CACHE[tok])
        else:
            r = _rearrange(_main(tok))
            if len(_CACHE) < 500000:
                _CACHE[tok] = r
            out.append(r)
    text = "".join(out)
    for rx, v in _POST:
        text = rx.sub(v, text)
    return text
