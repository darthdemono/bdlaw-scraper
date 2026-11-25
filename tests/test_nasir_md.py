from bdlaw_scraper import nasir_md as n

HTML = b"""<html><head><title>The Test Ordinance, 1971 (Ordinance No. IX of 1971)</title></head><body><div class=Section1>
<p align=center><b>The Test Ordinance, 1971</b></p>
<p><b>1. Short title.</b>\xe2\x80\x94(1) This Ordinance may be cited as the Test Ordinance.</p>
<p>(a) first estab\xc2\xadlished thing;<br>(b) second thing.</p>
<p>(2) It extends to the whole of Pakistan.</p>
</div></body></html>"""


def test_sections_clauses_and_frontmatter():
    text, title = n.convert(HTML, "http://nasirlawsite.com/laws/test.htm", "2026-11-23")
    assert 'act_no: "IX"' in text and "act_year: 1971" in text
    assert "##### Section 1: Short title ^sec-1" in text
    assert "<!--n:(1)-->" in text and "<!--n:(a)-->" in text and "<!--n:(b)-->" in text
    assert "­" not in text and "established" in text


def test_mojibake_is_repaired():
    raw = "<html><body><p>for â€œthe areasâ€\u009d</p></body></html>".encode("cp1252", "c1enc")
    text, _ = n.convert(raw, "http://nasirlawsite.com/laws/x.htm", "2026-11-23")
    assert "“the areas”" in text


WORD_FN = b"""<html><body>
<p align=center><b>The Foot Act, 1950</b></p>
<p align=center>(Act No. V of 1950)</p>
<p align=right>[4<sup>th</sup> March 1950]</p>
<p>An Act to test footnotes.</p>
<p>WHEREAS it is expedient to test;</p>
<p><b>1. Short title.</b> (1) This Act may be called the Foot Act, 1950.<a href="#_ftn1" name="_ftnref1"><sup>[1]</sup></a></p>
<p><b>2. Definitions.</b> In this Act, <a href="#_ftn2" name="_ftnref2"><sup>[2]</sup></a>[the word] means a word.</p>
<div id=ftn1><p><a href="#_ftnref1" name="_ftn1">[1]</a> Inserted by Act II of 1951.</p></div>
<div id=ftn2><p><a href="#_ftnref2" name="_ftn2">[2]</a> Substituted for "term".</p></div>
</body></html>"""


def test_word_footnotes_date_preamble_and_bracket_removal():
    text, _ = n.convert(WORD_FN, "http://nasirlawsite.com/laws/foot.htm", "2026-11-23")
    assert "enacted_at: 1950-03-04" in text
    assert "> [!Preamble]" in text and "An Act to test footnotes." in text
    assert "##### Section 2: Definitions ^sec-2" in text
    assert "[^1]" in text and "[^1]: Inserted by Act II of 1951." in text
    assert "[^2]the word means a word" in text  # the [ ] around amended words is gone, the footnote says it
    assert "ACT No" not in text and "Act No. V of 1950" not in text.split("---", 2)[2]


def test_unbalanced_emphasis_is_dropped_not_left_as_stray_stars():
    assert n._balance("see *ibid. and more") == "see ibid. and more"
    assert n._balance("keep *this* and **that**") == "keep *this* and **that**"


def test_title_loses_footnote_mark_and_brackets():
    from bdlaw_scraper.nasir_md import clean_title
    assert clean_title("<sup>1</sup>[The Recusant Witnesses Act, 1853]") == "The Recusant Witnesses Act, 1853"


def test_inline_notes_become_footnotes_and_unbalanced_note_ends_at_the_last_bracket():
    from bdlaw_scraper.nasir_md import inline_notes
    notes: list[str] = []
    out = inline_notes("[(3A) “Director” means X ;]( Clause (3A) ins. by the Amdt Act, 1950 (84 of 1950), s. 2.);", notes)
    assert out.startswith("⟦I:0⟧[(3A)") and "ins. by" in notes[0]
    out = inline_notes("the manager (Subs. ibid., for the word “trustee.”.) or", notes)
    assert "⟦I:1⟧" in out and "Subs. ibid." in notes[1]


def test_a_sentence_broken_over_paragraphs_with_a_lone_reference_is_joined():
    from bdlaw_scraper.nasir_md import structure
    blocks, _ = structure(["3. Exempt.—The following shall be exempt from clause (a) of sub-section", "(2) of Section 3 and sub-section (1) of Sec. 5, namely:-", "(1) the issue of shares;"])
    text = "\n\n".join(blocks)
    assert "clause (a) of sub-section (2) of Section 3 and sub-section (1) of Sec. 5" in text
    assert "<!--n:(1)--> the issue of shares;" in text


def test_hyphen_inside_a_word_is_not_the_dash_after_a_section_title():
    from bdlaw_scraper.nasir_md import structure
    blocks, _ = structure(["2. Information and Co-ordination.—The Council shall act."])
    assert "##### Section 2: Information and Co-ordination ^sec-2" in "\n".join(blocks)


def test_section_without_a_dash_follows_the_previous_section_number():
    from bdlaw_scraper.nasir_md import structure
    blocks, _ = structure(["36. Delay.—The Court may extend time.", "37. Absence without leave. Any person subject to this Act who,—"])
    assert "##### Section 37: Absence without leave ^sec-37" in "\n".join(blocks)


def test_stars_that_split_the_number_and_the_period_do_not_hide_a_section():
    from bdlaw_scraper.nasir_md import structure
    blocks, _ = structure(["**8*.* Title one***.—*(1)* First.", "**9*.* Levy of cess***.—*(1)* For the purposes of this Ordinance."])
    assert "##### Section 9: Levy of cess ^sec-9" in "\n".join(blocks)
