"""Regression cases: each one is a defect reported by hand (docs/known-defects.md) written as a small document and the result it must give.
Run: python3 tests/test_lint_cases.py
"""
import sys

sys.path.insert(0, "src")
from bdlaw_scraper.lint import repair
from bdlaw_scraper.linker import link_document, norm_title

FM = '---\ntitle: "T"\n---\n'
J = "courts/pdf/div2/2013/x.md"
A = "bdcode/pdf/x.md"


def body(text, rel=J):
    out, f = repair(FM + text, rel)
    return out.split("---\n", 2)[2], f


# 21: "(1)" stayed in the paragraph above a list that starts at "(2)", after a quote mark
b, _ = body('“(1) Subject to the other provisions, a Judge shall hold office.\n\n1. <!--n:(2)--> A Judge shall not be removed.\n1. <!--n:(3)--> There shall be a Council.\n')
assert "1. <!--n:(1)--> “Subject to the other provisions" in b, b
# 25: a wrapped line that starts with "(7) of Article 96" is text, and is joined to the paragraph it belongs to
b, _ = body("this Court has restored clauses (2), (3), (4), (5), (6) and\n\n1. <!--n:(7)--> of Article 96 in its order\n")
assert "(6) and (7) of Article 96" in b.replace("\n", " "), b
# 16: "(a) ...; and (b) ..." in one item is two items
b, f = body("1. <!--n:(a)--> to prescribe a Code of Conduct; and (b) to inquire into the capacity of a Judge.\n1. <!--n:(5)--> Where the President has reason.\n")
assert "<!--n:(b)--> to inquire into the capacity" in b, b
# 19: numbered court paragraphs are paragraphs with an anchor, not Section headings or lists; a cut date is joined
b, _ = body("##### Section 1: This appeal is directed against the decision dated 11 ^sec-1\n\n02.2010 passed by the Tribunal.\n\n2. The facts are as follows.\n")
assert "**1.** This appeal is directed against the decision dated 11.02.2010 passed by the Tribunal." in b and "^para-1" in b and "**2.** The facts" in b, b
# 22: Bijoy text inside English is converted, the glyphs the PDF prints under other code points too
b, _ = body("The learned Judge stated, Ò‡gRi †Rbv‡ij wRqvDi ingvb evK evKzg K‡i ÿgZv wb‡q wb‡jb|Ó and then held that\n")
import unicodedata

assert unicodedata.normalize("NFD", "রহমান") in unicodedata.normalize("NFD", b) and "†" not in b and "learned Judge stated" in b, b
# 17: unreadable text of the other legacy font is marked, not left as noise
b, _ = body("under Memo No. pj/nª-2 (¢hj¡)-23/95/233 a¡¢lM10/7/1993, awarding punishment\n")
assert "¢" not in b and "awarding punishment" in b, b
# 18: a list after a colon is set in from the margin
b, _ = body("The Council shall do the following:\n\n1. <!--n:(a)--> prescribe a code;\n1. <!--n:(b)--> inquire.\n\nNext paragraph.\n")
assert '<div class="indent">' in b and b.index("indent") < b.index("(a)"), b
# 20: dot leaders become an ellipsis, a repeated title is dropped
b, _ = body("# Writ Petition No. 1 of 2006\n\nBJMAS ...... the petitioner\n\n# Writ Petition No. 1 of 2006\n")
assert b.count("# Writ Petition") == 1 and "......" not in b, b
# 24: a running page header inside a paragraph is removed
b, _ = body("The facts are 5 SCOB [2015] AD Bangladesh Vs. S.M. Raiz Uddin Ahmed (Syed Mahmud Hossain, J) 95 as follows.\n", "scob/x.md")
assert "SCOB" not in b and "The facts are" in b, b
# 15: a table that is one spaced-out line is text
b, _ = body("<table>\n<tr><td>M/S Green</td><td>Valley</td><td>Tourists</td><td>. . . Appellant</td></tr>\n</table>\n")
assert "<table>" not in b and "M/S Green Valley Tourists" in b, b
# 16: the title is the case caption, not a case it cites
out, _ = repair('---\ntitle: "Civil Appeal No.06 of 2017"\n---\nIN THE SUPREME COURT\n\nCIVIL REVIEW PETITION NO.751 OF 2017\n\n(From the judgment in Civil Appeal No.06 of 2017).\n', J)
assert "Civil Review Petition No.751 Of 2017" in out.split("\n")[1], out[:120]
# 23: Article of the Constitution and sections of an act
acts = {"idx": {}, "titles": {norm_title("The Constitution of the People’s Republic of Bangladesh"): "bdlaws-act-367", norm_title("The Penal Code, 1860"): "bdlaws-act-11"}, "sections": {"bdlaws-act-367": {"96": "sec-96"}, "bdlaws-act-11": {"64": "sec-64", "65": "sec-65"}}}
t, n = link_document("under Article 96 of the Constitution and sections 64 and 65 of the Penal Code, 1860", acts)
assert "[[bdlaws-act-367#^sec-96\\|96]]" in t and "[[bdlaws-act-11#^sec-64\\|64]]" in t and "[[bdlaws-act-11#^sec-65\\|65]]" in t, t
# clause anchors in an act, and a reference to a clause of the same section
b, _ = body("##### Section 5: X ^sec-5\n\n1. <!--n:(1)--> First.\n1. <!--n:(2)--> As in sub-section (1) it is so.\n", A)
assert "^sec-5-1" in b and "^sec-5-2" in b, b
t, n = link_document(b, acts)
assert "[[#^sec-5-1\\|sub-section (1)]]" in t, t
print("lint cases ok")
