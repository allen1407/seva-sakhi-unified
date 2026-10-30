"""Precision test set for app/postprocess.py: MUST_FIX cases are corrected, MUST_KEEP cases are returned unchanged."""
import pytest

from app import postprocess as pp

MUST_FIX = [
    ("लाडकी बहिण योजना", "लाडकी बहीण योजना"),
    ("लाडकी बहिन योजनेसाठी अर्ज करायचा आहे", "लाडकी बहीण योजनेसाठी अर्ज करायचा आहे"),
    ("माझी लाडकि बहीण योजना", "माझी लाडकी बहीण योजना"),
    ("ladki bahin yojana", "लाडकी बहीण yojana"),
    ("लाडली बहन योजना", "लाडकी बहीण योजना"),
    ("मला ekyc करायचे आहे", "मला ई-केवायसी करायचे आहे"),
    ("मला e-kyc करायचे आहे", "मला ई-केवायसी करायचे आहे"),
    ("मला ई केवायसी करायचे आहे", "मला ई-केवायसी करायचे आहे"),
    ("ई केवाईसी कसे करतात", "ई-केवायसी कसे करतात"),
    ("बैंक पासबुक लागते का", "बँक पासबुक लागते का"),
    ("बँक पास बुक आणा", "बँक पासबुक आणा"),
    ("आधारकार्ड लागेल", "आधार कार्ड लागेल"),
    ("aadhaar card लागेल", "आधार कार्ड लागेल"),
    ("आधार कारड आणा", "आधार कार्ड आणा"),
    ("उत्पनाचा दाखला द्या", "उत्पन्नाचा दाखला द्या"),
    ("उत्पन्न दाखला हवा", "उत्पन्नाचा दाखला हवा"),
    ("रहिवाशी दाखला हरवला", "रहिवासी दाखला हरवला"),
    ("अंगनवाडी सेविका भेटल्या", "अंगणवाडी सेविका भेटल्या"),
    ("आंगणवाडी सेविकेला विचारा", "अंगणवाडी सेविकेला विचारा"),
    ("सेतू सेंटर कुठे आहे", "सेतू केंद्र कुठे आहे"),
    ("शासन निर्णे वाचा", "शासन निर्णय वाचा"),
    ("जी आर मध्ये लिहिले आहे", "शासन निर्णय मध्ये लिहिले आहे"),
    ("डी बी टी म्हणजे काय", "डीबीटी म्हणजे काय"),
    ("रेशनकार्ड हरवले", "रेशन कार्ड हरवले"),
    ("राशन कार्ड नाही", "रेशन कार्ड नाही"),
    ("वय मर्यादा किती", "वयोमर्यादा किती"),
    ("वयोमर्याद किती आहे", "वयोमर्यादा किती आहे"),
    ("पात्रत काय आहे", "पात्रता काय आहे"),
    ("लाभार्ति कोण", "लाभार्थी कोण"),
    ("पेंशन मिळते का", "पेन्शन मिळते का"),
    ("संजय गांधी निरधार अनुदान", "संजय गांधी निराधार अनुदान"),
    ("श्रवण बाळ योजना", "श्रावणबाळ योजना"),
    ("तहशीलदार कार्यालयात जा", "तहसीलदार कार्यालयात जा"),
    ("उत्पन्नाचा दाखाला द्या", "उत्पन्नाचा दाखला द्या"),  # fuzzy, 1 edit
    ("अंगणवाडी सेवेका भेटल्या", "अंगणवाडी सेविका भेटल्या"),  # fuzzy
    ("आधार कार्डसाठी अर्ज", "आधार कार्डसाठी अर्ज"),  # already correct with suffix
    ("आदारसाठी नोंदणी", "आधारसाठी नोंदणी"),           # suffix kept
    ("मला otp आला", "मला ओटीपी आला"),
]

MUST_KEEP = [
    "लाडकी बहीण योजना",
    "माझ्या लाडक्या बहिणींना पैसे मिळाले",       # inflected form, not a glossary spelling
    "बहिणीचे नाव सीता आहे",
    "संजय पाटील यांचे नाव लिहा",                  # person name that is a word of a glossary term
    "संजय गांधी निराधार अनुदान",
    "गांधी नगर येथे राहतो",
    "माझे वय २१ वर्षे आहे",
    "वय 45 वर्षे",
    "माझे उत्पन्न दोन लाख पन्नास हजार आहे",
    "आधार क्रमांक १२३४ ५६७८ ९०१२",
    "आधार 1234 5678 9012",
    "मला १५०० रुपये मिळाले",
    "अर्जदार महिलेचे नाव काय",                    # अर्जदार is a different word from अर्ज
    "अर्जाची तारीख सांगा",
    "पेन्शनर आहे",
    "रमेश सुरेश गणेश",
    "पुणे मुंबई नागपूर औरंगाबाद",
    "मी वर्धा जिल्ह्यात राहते",
    "माझ्या घराचा पत्ता सांगा",
    "हो",
    "नाही",
    "पुन्हा सांगा",
    "मला मदत हवी आहे",
    "कृपया हळू बोला",
    "बँक खाते आधार कार्डाशी जोडलेले आहे",
    "अंगणवाडी सेविका",
    "ई-केवायसी करा",
    "रेशन कार्ड आणा",
    "उत्पन्नाचा दाखला लागतो",
    "माझे नाव आधार आहे",                         # glossary word as a name: left as-is (already canonical)
    "कार्ड आणि फोन",
    "शेतात काम करते",
    "मंगला लाडके",                                # name near 'लाडकी'
    "पोस्टमन आला",
    "kyc",                                        # alias only maps to the canonical, covered separately
    "Hello world",
    "",
    "   ",
    "।",
]
# 'kyc' alone IS a glossary alias for the plain term केवायसी, so it is corrected; remove it from the keep list
MUST_KEEP = [t for t in MUST_KEEP if t != "kyc"]


@pytest.mark.parametrize("inp,expected", MUST_FIX)
def test_must_fix(inp, expected):
    out, changes = pp.correct_transcript(inp)
    assert out == expected
    if inp != expected:
        assert changes


@pytest.mark.parametrize("inp", MUST_KEEP)
def test_must_not_touch(inp):
    out, changes = pp.correct_transcript(inp)
    assert out == inp and changes == []


def test_set_size_and_glossary_size():
    assert len(MUST_FIX) + len(MUST_KEEP) >= 40
    g = pp.load_glossary()
    assert len(g.terms) >= 80


def test_changes_are_before_after_pairs_without_extra_text():
    out, ch = pp.correct_transcript("माझे नाव रमेश आहे आणि मला लाडकी बहिण योजना हवी")
    assert out == "माझे नाव रमेश आहे आणि मला लाडकी बहीण योजना हवी"
    assert ch == [("लाडकी बहिण", "लाडकी बहीण")]


def test_digits_and_punctuation_preserved():
    out, _ = pp.correct_transcript("माझे वय ३५ आहे, ekyc, आधार कारड। १२३४")
    assert out == "माझे वय ३५ आहे, ई-केवायसी, आधार कार्ड। १२३४"


def test_idempotent():
    for inp, _ in MUST_FIX:
        once, _ = pp.correct_transcript(inp)
        twice, ch2 = pp.correct_transcript(once)
        assert twice == once and ch2 == []


def test_key_normalisation_variants():
    assert pp.key("बहिण") == pp.key("बहीण") == pp.key("बहीन")
    assert pp.key("बँक") == pp.key("बंक")
    assert pp.key("ई-केवायसी") == pp.key("ई केवायसी")
    assert pp.key("कुटूंब") == pp.key("कुटुंब")
