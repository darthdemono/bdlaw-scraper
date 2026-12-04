from bdlaw_scraper.fixes import cut_title, tidy, body_date, clean_title, fix_english_glyphs, fix_html, fix_quote, fix_ru, strip_furniture, with_company
from bdlaw_scraper.library import place


def test_ru():
    assert fix_ru("ফেব্রম্নয়ারি নিম্ন") == "ফেব্রুয়ারি নিম্ন"


def test_english_glyphs():
    assert fix_english_glyphs("Representation ড়ভ ঞযব People") == "Representation of The People"
    assert fix_english_glyphs("ধহফ কথা বলে") == "ধহফ কথা বলে"  # no English neighbour: left alone


def test_furniture():
    s = strip_furniture("কথা। ( ১৭৩১৫ ) মূল্য : টাকা ৪.০০\n৯৯৪৬ বাংলাদেশ গেজেট, অতিরিক্ত, অক্টোবর ৮, ২০২০ ক্রম\n=12=\n")
    assert "মূল্য" not in s and "বাংলাদেশ গেজেট" not in s and "=12=" not in s and "ক্রম" in s


def test_html_and_quote():
    assert fix_html("<tr><td>a</td></tr>\n<table>\nb").split() == ["<table>", "<tr><td>a</td></tr>", "</table>", "b"]
    assert fix_html("<table>\n<tr><td>a</td></tr>\n</table>") == "<table>\n<tr><td>a</td></tr>\n</table>"
    assert fix_quote('"একচ্যুয়ারিচ্ অর্থ') == '"একচ্যুয়ারি” অর্থ'


def test_titles():
    assert clean_title("1. <!--n:(২৬)--> মঞ্জুরী কমিশন") == "মঞ্জুরী কমিশন"
    assert clean_title("া সে র পরিপন্থি") == "সে র পরিপন্থি"
    assert with_company("NOTICE UNDER SECTION 289", "of ACME TRADING LIMITED are").endswith("ACME TRADING LIMITED")


def test_filing_not_by_act_year():
    assert body_date("অংশীদারি আইন, ১৯৩২ তারিখ ২৫ মার্চ ২০২১") == "মার্চ ২৫, ২০২১"
    assert place("dppold/x/1_2.md", "", "অংশীদারি আইন, ১৯৩২ এর অধীন বিজ্ঞপ্তি", "বিজ্ঞপ্তি")[0][1] == "Undated"
    assert place("dppold/x/1_2.md", "", "অংশীদারি আইন, ১৯৩২ এর অধীন বিজ্ঞপ্তি", "তারিখ ২৫ মার্চ ২০২১")[0][1] == "2021"
    assert place("bdcode/2024-01-x.md", "year: 2024", "The Foreign Marriage Act, 1903", "")[0][2] == "1903"


def test_furniture_never_joins_lines():
    s = strip_furniture("# রেজিস্টার্ড নং ডি এ-১\n\nবাংলাদেশ গেজেট, অতিরিক্ত, ফেব্রুয়ারি ২১, ২০১৪ সারসংক্ষেপ")
    assert s.split("\n")[0] == "# রেজিস্টার্ড নং ডি এ-১" and "সারসংক্ষেপ" in s


def test_imprint_keeps_text_before_the_name():
    s = strip_furniture("সর্বমোট ভোটার সংখ্যা: ৬৩৩২৮৯ জন মোঃ নজরুল ইসলাম (উপসচিব), উপপরিচালক, বাংলাদেশ সরকারি মুদ্রণালয় কর্তৃক মুদ্রিত। website: www.bgpress.gov.bd")
    assert "৬৩৩২৮৯ জন" in s and "bgpress" not in s and "নজরুল" not in s


def test_capital_names_and_article():
    assert fix_english_glyphs("up of ঞঅঐগওগ FOOD, ধ Private Limited") == "up of TAHMIM FOOD, a Private Limited"


def test_numeric_date():
    assert body_date("তারিখ ২০-৬-২০০৫ অনুযায়ী") == "জুন ২০, ২০০৫"
    assert body_date("dated 14th May, 2019") == "মে ১৪, ২০১৯"


def test_tidy_and_title_cut():
    assert cut_title("word " * 30).endswith("word …") and cut_title("short") == "short"
    b = tidy("# A\n\n### B\n\n##\n\nthe 21 st day&nbsp;of&#8217;s &lt;b&gt; ক্‍\n")
    assert b == "# A\n\n## B\n\nthe 21st day of’s &lt;b&gt; ক্‍\n", repr(b)
    wall = "This is a sentence of the wall. " * 200
    cut = tidy(wall)
    assert max(map(len, cut.split("\n"))) < 1500 and cut.replace("\n\n", " ") == wall


def test_latin_font_words_are_not_converted():
    from bdlaw_scraper.harvest import bijoy

    xml = '<fontspec id="0" size="9" family="ABC+TimesNewRomanPSMT"/><fontspec id="1" size="9" family="XYZ+SutonnyMJ"/><text top="1" font="0"><b>Mr. Irfan Sheikh, 2026</b></text><text top="2" font="1">evsjv‡`k</text>'
    keep = bijoy.latin_words(xml)
    assert {"Irfan", "Sheikh", "2026"} <= keep
    assert bijoy.convert("evsjv‡`k Irfan Sheikh, 2026", keep).endswith("Irfan Sheikh, 2026")


def test_title_never_starts_inside_a_word():
    from bdlaw_scraper.polish import _from_word

    assert _from_word("শেরে বাংলা নগর, ঢাকা। ফরম বিধিমালা", 8) == "ফরম বিধিমালা"
    assert _from_word("alpha bravo charlie", 8) == "charlie" and _from_word("alpha bravo", 0) == "alpha bravo" and _from_word("alpha bravo", 6) == "bravo"


def test_garble_score_and_ocr_gate():
    from bdlaw_scraper.fixes import better_reading, garble

    good = "গণপ্রজাতন্ত্রী বাংলাদেশ সরকার কৃষি মন্ত্রণালয় উপকরণ শাখা প্রজ্ঞাপন তারিখ। " * 20
    bad = '! " # $% \' (! ): ্‌ ( -, ্থ ু*+ ৭ ( ): ! অ্ ' * 20
    assert garble(good) < 0.02 and garble(bad) > 0.5
    assert better_reading(bad, good) and not better_reading(good, bad) and not better_reading(bad, "শাখা")


def test_body_date_is_written_like_a_masthead_date():
    from bdlaw_scraper.fixes import body_date
    assert body_date("তারিখ: ১৯-১১-২০০৭") == "নভেম্বর ১৯, ২০০৭"
    assert body_date("Dated 3rd March, 2007") == "মার্চ ৩, ২০০৭"
    assert body_date("১৯ নভেম্বর, ২০০৭") == "নভেম্বর ১৯, ২০০৭"
    assert body_date("31-02-2007 then 01/03/2007") == "মার্চ ১, ২০০৭"


def test_web_address_is_never_a_title():
    from bdlaw_scraper.fixes import url_title
    body = "বাংলাদেশ ব্যাংক প্রধান কার্যালয়।\nনির্বাচন উপলক্ষে আর্থিক প্রতিষ্ঠান বন্ধ রাখা প্রসঙ্গে | বাকি"
    assert url_title("www.bangladeshbank.org.bd", body, "bb/c/fid/may07.md") == "নির্বাচন উপলক্ষে আর্থিক প্রতিষ্ঠান বন্ধ রাখা প্রসঙ্গে"
    assert url_title("www.bb.org.bd", "nothing here", "bb/c/fid/may07.md") == "FID circular may07"
    assert url_title("Real Act", body, "x/y.md") == "Real Act"
