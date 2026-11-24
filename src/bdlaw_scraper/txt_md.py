"""Text taken from a text-based PDF (pdftotext -layout) to bdlaws-style Markdown.

Page furniture (page numbers, repeated running heads), the table of contents and hyphenated line breaks are dropped; lines are joined
into paragraphs; runs of lines laid out in columns become tables (Markdown when every row has the same width, HTML when not);
the paragraphs then go through the same structure pass as the nasir pages: section headings with anchors, nested clause lists,
Preamble callout, schedules, links between clauses and to other acts.

usage: python -m bdlaw_scraper.txt_md IN.txt|DIR OUT_DIR [--acts VAULT_ACTS_DIR]
"""
from __future__ import annotations

import html
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from bdlaw_scraper import nasir_md as nm

PAGE_NO = re.compile(r"^\s*(?:Page\s+)?\d{1,4}\s*(?:of\s+\d{1,4})?\s*$|^\s*-\s*\d{1,4}\s*-\s*$", re.I)
TOC_HEAD = re.compile(r"^\s*(?:CONTENTS|ARRANGEMENT OF SECTIONS|TABLE OF CONTENTS|SECTIONS)\s*$", re.I)
TOC_LINE = re.compile(r"^\s*(?:\d+[A-Z]{0,2}|[IVX]+)\.?\s{1,12}\S")
COLS = re.compile(r"\S(?:\s{3,}\S)+")


def _pages(txt: str) -> list[list[str]]:
    return [p.split("\n") for p in txt.replace("\r", "").split("\f") if p.strip()]


def _furniture(pages: list[list[str]]) -> set[str]:
    """Lines (digits ignored) that open or close at least a third of the pages: running heads and foots."""
    seen: Counter = Counter()
    for pg in pages:
        lines = [re.sub(r"\d+", "#", l.strip()) for l in pg if l.strip()]
        for l in set(lines[:3] + lines[-3:]):
            seen[l] += 1
    need = max(3, len(pages) // 3)
    return {l for l, n in seen.items() if n >= need and len(l) > 3}


SEP = re.compile(r"^\s*[_\-\u2014=]{8,}\s*$")
NOTE = re.compile(r"^\s*(\d{1,3})\s+(?=\S)")


def clean_lines(txt: str) -> tuple[list[str], list[str]]:
    """Body lines with ⟦I:k⟧ marks where a footnote was cited, and the footnote texts (k = index)."""
    pages = _pages(txt)
    furn = _furniture(pages) if len(pages) > 3 else set()
    out: list[str] = []
    notes: list[str] = []
    glob: dict[str, int] = {}
    held: list[tuple[str, dict]] = []
    for pg in pages:
        pg = [l for l in pg if re.sub(r"\d+", "#", l.strip()) not in furn and not re.match(r"^\s*Page\s+\d+\s+of\s+\d+\s*$", l, re.I)]
        cut = next((i for i in range(len(pg) - 1, -1, -1) if SEP.match(pg[i])), None)
        body, foot = (pg[:cut], pg[cut + 1:]) if cut is not None else (pg, [])
        body = [l for l in body if not PAGE_NO.match(l)]
        page_notes: dict[str, int] = {}
        cur, pending = None, None
        for l in foot:
            lone = re.match(r"^\s*(\d{1,3})\s*$", l)  # the number sits on a line of its own, the note text under it
            if lone:
                pending = lone.group(1)
                continue
            if pending is not None and l.strip():
                notes.append(l.strip())
                cur = len(notes) - 1
                page_notes[pending] = glob[pending] = cur
                pending = None
                continue
            m = NOTE.match(l)
            if m and (cur is None or re.match(r"^\s*\d{1,3}\s+(?:Ins|Subs|Omit|Added|Rep|The|Sub|Sec|Clause|Proviso|See|Now|Words|Figures|Expl|Entry|Item|Para)", l, re.I)):
                notes.append(l.strip()[len(m.group(1)):].strip())
                cur = len(notes) - 1
                page_notes[m.group(1)] = glob[m.group(1)] = cur
            elif cur is not None and l.strip():
                notes[cur] += " " + l.strip()
        held.append(("\n".join(body), page_notes))
    out: list[str] = []
    for text, page_notes in held:  # a note may sit at the end of the document and not on the page that cites it
        text = re.sub(r"(?<![\w.])(\d{1,3})(?=\s*\[)", lambda m: f"\u27e6I:{page_notes.get(m.group(1), glob.get(m.group(1)))}\u27e7" if (m.group(1) in page_notes or m.group(1) in glob) else m.group(0), text)
        text = re.sub(r"_{3,}", "\u2014", text)
        out.extend(l.rstrip() for l in text.split("\n"))
        out.append("")
    lines, i = [], 0
    while i < len(out):  # the table of contents repeats the headings that follow
        if TOC_HEAD.match(out[i]):
            j = i + 1
            while j < len(out) and (not out[j].strip() or TOC_LINE.match(out[j]) or re.match(r"^\s{4,}\S", out[j]) or re.match(r"^\s*\[.*\]\s*$", out[j])):
                j += 1
            if j - i > 4:
                i = j
                continue
        lines.append(out[i])
        i += 1
    return lines, notes


def _cell_html(s: str) -> str:
    return html.escape(s.strip())


def _table(rows: list[list[str]]) -> str:
    widths = {len(r) for r in rows}
    if len(widths) == 1:
        w = widths.pop()
        esc = [[c.replace("|", "\\|") for c in r] for r in rows]
        return "\n".join(["| " + " | ".join(esc[0]) + " |", "|" + "---|" * w] + ["| " + " | ".join(r) + " |" for r in esc[1:]])
    return "<table>\n" + "\n".join("<tr>" + "".join(f"<td>{_cell_html(c)}</td>" for c in r) + "</tr>" for r in rows) + "\n</table>"


def blocks_from(lines: list[str]) -> list[str]:
    """Paragraphs, tables and headings from layout lines."""
    blocks: list[str] = []
    para: list[str] = []
    rows: list[list[str]] = []

    def flush_para():
        if para:
            text = ""
            for l in para:
                text = (text[:-1] + l if text.endswith("-") and l[:1].islower() else (text + " " + l if text else l))
            blocks.append(re.sub(r"\s+", " ", text).strip())
            para.clear()

    def flush_rows():
        if len(rows) >= 2:
            blocks.append(_table(rows))
        else:
            for r in rows:
                para.append(" ".join(r))
        rows.clear()

    for l in lines:
        if not l.strip():
            flush_rows()
            flush_para()
            continue
        if COLS.search(l.strip()) and not re.match(r"^\s*\(?\w{1,4}[.)]\s", l) or (rows and COLS.search(l.strip())):
            flush_para()
            rows.append(re.split(r"\s{3,}", l.strip()))
            continue
        flush_rows()
        caps = l.strip().isupper() and len(l.strip()) < 100 and re.search(r"[A-Z]{3}", l)
        opener = re.match(r"^\s*(?:\(\w{1,4}\)|[a-z]\)|\d+[A-Z]{0,2}\.\s*[-\u2014\u2013]?\s*[A-Z(\[\u201c\"'])", l)
        if para and (caps or opener or (para[-1].strip().isupper() and len(para[-1].strip()) < 100)):
            flush_para()
        para.append(l.strip())
    flush_rows()
    flush_para()
    return _join_broken([b for b in blocks if b])


TERMINAL = re.compile(r"[.:;?!\u2014\u2013)\]\"\u201d\u2019]\s*$")


def _join_broken(blocks: list[str]) -> list[str]:
    """A PDF line wraps in the middle of a sentence and the blank line after it splits the paragraph: join when the first part has no sentence end."""
    out: list[str] = []
    for b in blocks:
        prev = out[-1] if out else ""
        plain = lambda x: not x.startswith(("#", ">", "|", "<")) and not re.match(r"^\s*(\(\w{1,4}\)|\d+[A-Z]{0,2}\.\s)", x)
        if prev and plain(prev) and plain(b) and not TERMINAL.search(prev) and len(prev) > 25 and not (prev.isupper() or b.isupper()):
            out[-1] = prev + " " + b
        else:
            out.append(b)
    return out


def convert_text(txt: str, source: str, scraped: str, cidx=None, stems=None, tidx=None) -> tuple[str, str]:
    lines, seed = clean_lines(txt)
    blocks = blocks_from(lines)
    blocks, defs = nm.resolve_footnotes(blocks, {}, seed)
    first = next((b for b in blocks if not b.startswith(("|", "<"))), "")
    case = re.search(r"\b((?:Civil|Criminal|Writ|Company|Admiralty|Tax|Income Tax)[\w .,&/()-]{0,50}?\bNo\.?\s*\d+[\w ,&/()-]{0,20}?\bof\s+\d{4})", "\n".join(blocks[:12]))
    if case and not re.search(r"\b(Act|Ordinance|Order|Regulation|Code)\b", first) and len(first) < 90:
        first = case.group(1).strip(" .,")  # a judgment is named by its case number
    title = nm.clean_title(re.sub(r"\b([A-Z][A-Z'’]+)\b", lambda m: m.group(1).capitalize() if len(blocks) and first.isupper() else m.group(1), first)) if first and len(first) < 160 else Path(source).stem
    blocks, meta = nm.structure(blocks)
    blocks = nm._title_block(blocks, title)
    body = "\n\n".join(blocks)
    cite = re.search(r"(Act|Ordinance|Order|Regulation)\s+(?:No\.?\s*)?([IVXLCDM]+|\d+)\s+of\s+(\d{4})", first + " " + body[:1500], re.I)
    from bdlaw_scraper.citations import roman
    fm = ["---", f'title: "{nm._q(title)}"']
    if meta.get("description"):
        fm.append(f'description: "{nm._q(meta["description"])}"')
    fm += ["tags:", "  - Legal", f"source_file: {source}", "source_kind: pdf"]
    year = re.search(r"\b(1[6-9]\d\d|20[0-2]\d)\b", title)
    if cite:
        kind, no, yr = cite.group(1).title(), cite.group(2).upper(), int(cite.group(3))
        fm += [f"year: {yr}", f'act_kind: "{kind}"', f'act_no: "{no}"', f"act_no_value: {roman(no)}", f"act_year: {yr}", f'act_citation: "{kind} No. {no} of {yr}"']
    elif year:
        fm.append(f"year: {year.group(1)}")
    if meta.get("enacted_at"):
        fm.append(f"enacted_at: {meta['enacted_at']}")
    fm += [f"scraped_at: {scraped}", "language: en", "---", ""]

    def linked(b: str) -> str:
        if b.startswith(("#", ">", "|", "<")) or re.match(r"^\s*1\. <!--n:", b):
            return b
        if cidx is not None:
            b = nm.link_cites(b, cidx, stems or {})
        return nm.link_titles(b, tidx, "") if tidx else b

    from bdlaw_scraper.clauses import anchor_and_link
    body = nm.link_sections("\n\n".join(linked(b) for b in body.split("\n\n")), "")
    if not body.lstrip().startswith("# "):
        body = f"# {title}\n\n" + body
    if defs:
        body += "\n\n## Footnotes\n\n" + "\n".join(defs)
    body = re.sub(r"(<!--n:\([^)]*\)-->)[^\S\n]{2,}", r"\1 ", anchor_and_link(body, "0").replace("[[bdlaws-act-0#", "[[#"))
    return "\n".join(fm) + "\n" + body.rstrip() + "\n", title


def run(src: Path, out: Path, acts: Path | None = None) -> None:
    cidx = stems = None
    if acts:
        from bdlaw_scraper.citations import build_index
        cidx, stems = build_index(acts), nm.build_stem_titles(acts)
    files = [src] if src.is_file() else sorted(src.rglob("*.txt"))
    base = src.parent if src.is_file() else src
    n = 0
    for f in files:
        text, _ = convert_text(f.read_text(encoding="utf-8", errors="ignore"), str(f.relative_to(base)).removesuffix(".txt"), date.today().isoformat(), cidx, stems)
        dest = out / (str(f.relative_to(base)).removesuffix(".pdf.txt").removesuffix(".txt") + ".md")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        n += 1
    print(f"converted {n}")


if __name__ == "__main__":
    a = sys.argv[1:]
    run(Path(a[0]).expanduser(), Path(a[1]).expanduser(), Path(a[a.index("--acts") + 1]).expanduser() if "--acts" in a else None)
