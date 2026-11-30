# Known defects and the rule that catches each

Every defect the owner has reported by hand, in chat order, with the lint rule (`src/bdlaw_scraper/lint.py`, `linker.py`, `polish.py`) that finds and repairs it, and the regression case in `tests/test_lint_cases.py`.
A new report is added here and as a case first, then fixed in the rule; the pass is re-run over the whole library, so one report fixes every document.
Status: fixed = repaired automatically, detected = listed in the brief for a decision, open = no rule yet.

## From the vault work (acts, 19 to 26 November 2026)

| # | Defect as reported | Rule | Status |
|---|---|---|---|
| 1 | Original list numbering lost (১ became 1); needs original numbers shown | markers kept as `<!--n:...-->`, see numbering.md | fixed upstream |
| 2 | Footnote and reference duplicates; "Footnote" label in the Markdown display | vellum footnoteLabel, not a lint rule | fixed upstream |
| 3 | Section mentions not all linked ("sections 64, 65, 66, 67, 71 ... and 445") | linker: list of sections after "sections" | fixed |
| 4 | Footnotes name acts that are not linked | linker: act citations and titles | fixed |
| 5 | Names with a stray footnote mark ("1[বাংলাদেশ পেটেন্ট আইন, ২০২২") | polish.better_title / lint title | detected |
| 6 | Penal Code not linked where it is named in an act | linker: kind, number and year, and the title index | fixed |
| 7 | Incomplete definition: the (ক) (খ) items under "ব্যাখ্যা" lost, "#" left in the text | lists (items recovered when the text of the item before holds them); stray "#" has no rule yet | partly fixed |
| 8 | Section number becomes part of the text, list ignored ("১৮। এই আইনের ...") | no rule yet (Bengali "N। text" section lines) | open |
| 9 | Broken HTML in act-114 | tables, table-is-text | fixed where a table is one spaced line |
| 10 | Headline written as `<sup>1</sup>[The Recusant Witnesses Act, 1853]` | title | detected |
| 11 | "-(1)" not detected as a list; schedules as quote blocks, headings or lists; "(see Section 3)" not linked; reference parentheses garbage; "Section 1A: Declaration—(#" stray hash | lists, linker; stray "#" and schedules have no rule yet | partly fixed |
| 12 | Lists with starting gaps; "xxx:" listings should be a bold heading; Urdu shown as "[Urdu script omitted]" with a comment | lists, legacy-spans; a short lead-in as bold line has no rule yet | partly fixed |
| 13 | Table messed up and "(1)" list broken by the quote before it (act-940 section 29) | tables, list-first-item-missing | fixed |

## From the harvest review (29 November 2026)

| # | Defect as reported | Rule | Status |
|---|---|---|---|
| 14 | Library sorted by website and its own links | library.place: Category / Subtype / Year / title | fixed |
| 15 | Tables half or fully wrong after the switch to HTML tables | tables: table-empty, table-is-text; noisy tables dropped in polish | partly fixed |
| 16 | Title wrong, text jumbled, lists wrong (Pakistan Code scan) | title, ocr-noise (queued for OCR), list rules | fixed or queued |
| 17 | Bengali text in an unreadable legacy font inside an English judgment ("No. pj/nª-2 (¢hj¡)...") | legacy-spans: converted when it reads as Bengali, else "[…]" | fixed |
| 18 | A list that ends in ":" must be set in from the margin | list-after-colon | fixed |
| 19 | Numbered court paragraphs turned into lists or Section headings (2-3, 6, 9-11) | judgment-paragraphs, paragraph-anchors | fixed |
| 20 | Formatting anomalies in a writ petition (dot leaders, split paragraphs, repeated title) | separators, paragraph-cut, duplicate-heading | fixed |
| 21 | List starting at "(2)" because "(1)" stayed in the paragraph above after a quote mark | list-first-item-missing | fixed |
| 22 | Garbage in judgments: Bijoy text inside English ("Ò‡gRi †Rbv‡ij ... ÑÑÑ") | legacy-spans, separators | fixed |
| 23 | "Article 96 of the Constitution" not linked | linker.link_articles (also Bengali "সংবিধানের ৯৬ অনুচ্ছেদ") | fixed |
| 24 | Page headers inside paragraphs ("5 SCOB [2015] AD ... 95") | running-headers | fixed |
| 25 | A wrapped line mistaken for a list item ("(7) of Article 96 ...") | list-wrapped-line | fixed |

## Found by the linter itself

- English capitals in Bijoy gazettes converted as Bengali ("ঙঋ ঞঐঊ" for "OF THE"): fixed in `bijoy.convert` (function words and all-caps words next to English words are kept); the files are redone by `legacy-refix.py`.
- Wrong Bijoy glyphs in the court font ("‣", "․"): mapped in the span repair.
- "(Para 14)" references: linked to `^para-14` in judgments.
