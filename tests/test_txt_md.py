from bdlaw_scraper.txt_md import clean_lines, convert_text, blocks_from

TXT = """THE KARACHI RENT RESTRICTION ACT, 1953

CONTENTS
1.    Short title, extent and commencement

2.    Definitions

3.    Rent Controller

                       Page 1 of 3
THE KARACHI RENT RESTRICTION ACT, 1953
                  ACT NO. VIII OF 1953

An Act to make provisions regarding accommodation.
WHEREAS it is expedient to make provisions;

1. Short title and extent.-(1) This Act may be called the Rent Act, 1953.
(2) It extends to the 2[Karachi Division].

2. Definitions.-In this Act,-
(a) "tenant" means any person by
whom rent is payable;
(b) "landlord" means any person entitled to rent.
______________________________________________________________________________
2
    Subs. by F.A.O., 1975, Art. 2 and Table.
\f"""


def test_page_furniture_and_contents_go_and_footnotes_come_back_as_notes():
    lines, notes = clean_lines(TXT)
    joined = "\n".join(lines)
    assert "CONTENTS" not in joined and "Page 1 of 3" not in joined
    assert notes == ["Subs. by F.A.O., 1975, Art. 2 and Table."]
    assert "⟦I:0⟧[Karachi Division]" in joined


def test_sections_clauses_notes_and_lists_come_out_like_a_nasir_page():
    md, title = convert_text(TXT, "krra", "2026-01-01")
    assert title == "The Karachi Rent Restriction Act, 1953"
    assert "##### Section 1: Short title and extent ^sec-1" in md
    assert "<!--n:(2)--> It extends to the [^1]Karachi Division." in md
    assert "<!--n:(a)-->" in md and "<!--n:(b)-->" in md
    assert "[^1]: Subs. by F.A.O., 1975, Art. 2 and Table." in md


def test_columns_become_a_markdown_table_and_ragged_columns_an_html_table():
    even = blocks_from(["Name     Amount", "Rent     10", "Tax      5"])
    assert even[0].startswith("| Name | Amount |")
    ragged = blocks_from(["Name     Amount     Note", "Rent     10", "Tax      5     x"])
    assert ragged[0].startswith("<table>")
