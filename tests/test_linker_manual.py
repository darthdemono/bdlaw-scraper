import sys
from pathlib import Path
sys.path.insert(0, "src")
from bdlaw_scraper.linker import link_document, key, norm_title

acts = {
    "idx": {("act", 45, 1860): "bdlaws-act-11", ("act", 22, 1991): "bdlaws-act-500", ("ordinance", 12, 2008): "bdlaws-act-900"},
    "titles": {norm_title("The Penal Code, 1860"): "bdlaws-act-11", norm_title("মূল্য সংযোজন কর আইন, ১৯৯১"): "bdlaws-act-500", norm_title("Value Added Tax Act, 1991"): "bdlaws-act-500"},
    "sections": {"bdlaws-act-11": {"302": "sec-302", "34": "sec-34"}, "bdlaws-act-500": {"26": "sec-26", "3a": "sec-3a"}},
}
assert key("৩ক") == key("3A") == "3a"
t, n = link_document("section 302 of the Penal Code, 1860 and section 34 of The Penal Code, 1860.", acts)
assert "[[bdlaws-act-11#^sec-302\\|section 302]] of the [[bdlaws-act-11\\|Penal Code, 1860]]" in t, t
t, n = link_document("মূল্য সংযোজন কর আইন, ১৯৯১ এর ধারা ২৬ অনুযায়ী", acts)
assert "[[bdlaws-act-500\\|মূল্য সংযোজন কর আইন, ১৯৯১]] এর [[bdlaws-act-500#^sec-26\\|ধারা ২৬]]" in t, t
t, n = link_document("অধ্যাদেশ (২০০৮ সনের ১২ নং অধ্যাদেশ) দ্বারা", acts)
assert "([[bdlaws-act-900\\|২০০৮ সনের ১২ নং অধ্যাদেশ]])" in t, t
t, n = link_document("see [[x\\|Penal Code, 1860]] and Penal Code, 1860", acts)
assert t.count("[[") == 2, t
t2, n2 = link_document(t, acts)
assert t2 == t
doc = "##### Section 5: X ^sec-5\nSee section 5 of this Act and section 9 of the Evidence Act and section 5 of the Evidence Act.\n"
t, n = link_document(doc, acts)
assert "[[#^sec-5\\|section 5]] of this Act" in t and "section 9 of" in t and t.count("[[#^sec-5") == 1, t
t, n = link_document("মূল্য সংযোজন কর আইন, ১৯৯১ এর ২৬(১) (ক) ধারা অনুযায়ী", acts)
assert "[[bdlaws-act-500#^sec-26\\|২৬]](১) (ক) ধারা" in t and "[[bdlaws-act-500\\|মূল্য সংযোজন কর আইন, ১৯৯১]]" in t, t
print("linker tests ok")
