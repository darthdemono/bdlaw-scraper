import sys
sys.path.insert(0, "src")
from bdlaw_scraper.polish import clean_body, better_title, too_small, other_legacy

ZW = chr(0x200b)
b = "# t\n\nabc" + chr(2) + "def" + ZW + " ghi\n\n<table>\n<tr><td>!&quot;</td><td>#</td><td>$ %&amp;</td></tr>\n</table>\n\n<table>\n<tr><td>Name of party</td><td>Amount due</td></tr>\n</table>\n\nname ............... 5\n\n\n\n\nend"
c = clean_body(b)
assert chr(2) not in c and ZW not in c
assert c.count("<table>") == 1 and "Name of party" in c
assert " … " in c and "......" not in c
assert "\n\n\n" not in c
assert clean_body("a" + chr(0x200c) + "b") == "a" + chr(0x200c) + "b\n"
body = "বাংলাদেশ গেজেট অতিরিক্ত সংখ্যা কর্তৃপক্ষ কর্তৃক প্রকাশিত\n\nশুক্রবার, ডিসেম্বর ২৩, ২০১৫ প্রজ্ঞাপন মুক্তিযুদ্ধ বিষয়ক মন্ত্রণালয় কর্মকর্তাদের তালিকা"
t = better_title("রেজিস্টার্ড নং ডি এ-১", body)
assert "প্রজ্ঞাপন" in t and "ডিসেম্বর ২৩, ২০১৫" in t and len(t) < 160, t
assert better_title("The Penal Code, 1860", body) == "The Penal Code, 1860"
assert better_title("apr072013brpd05", "x") == "apr072013brpd05"
assert too_small("# x\n\nshort") and not too_small("word " * 100)
assert other_legacy(("a" + chr(0xad)) * 200) and not other_legacy("plain english text " * 50)
assert clean_body("pay $5 and \\$6") == "pay \\$5 and \\$6\n", clean_body("pay $5 and \\$6")
print("polish tests ok")
