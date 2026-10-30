import re

import pytest

from app import retrieval
from tools import ingest

GOOD = """शासन निर्णय क्रमांक: नमुना-२०२४. या योजनेसाठी अर्जदार महिलेचे वय २१ ते ६५ वर्षे असावे. कुटुंबाचे वार्षिक उत्पन्न २.५ लाख रुपयांपेक्षा जास्त नसू नये।

अर्जासोबत खालील कागदपत्रे आवश्यक आहेत:
- आधार कार्ड
- उत्पन्नाचा दाखला
- बँक पासबुक

लाभार्थीला दरमहा १५०० रुपये मिळतील. हे पैसे थेट बँक खात्यात जमा होतील। ई-केवायसी करणे बंधनकारक आहे.
"""


def run(tmp_path, text, name="in.txt", **kw):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return ingest.ingest(p, "Test GR, No. 1, 1 Jan 2024", prefix="T-GR", **kw)


def test_roundtrip_through_retrieval_loader(tmp_path):
    out, chunks, prefix = run(tmp_path, GOOD, chunk_chars=200)
    d = tmp_path / "src"
    d.mkdir()
    (d / "gr.txt").write_text(out, encoding="utf-8")
    loaded = retrieval.load_chunks(d)
    assert [c.id for c in loaded] == [f"T-GR-{i:02d}" for i in range(1, len(chunks) + 1)]
    assert all(c.source == "Test GR, No. 1, 1 Jan 2024" for c in loaded)
    assert len(loaded) >= 2


def test_numbers_stay_intact_and_checklist_preserved(tmp_path):
    out, chunks, _ = run(tmp_path, GOOD, chunk_chars=120)
    joined = "\n".join(chunks)
    assert "२.५ लाख" in joined and "१५०० रुपये" in joined and "२१ ते ६५" in joined
    assert "- आधार कार्ड" in joined and "- बँक पासबुक" in joined


def test_chunks_respect_size_and_split_on_sentences(tmp_path):
    _, chunks, _ = run(tmp_path, GOOD, chunk_chars=100)
    for c in chunks:
        assert not c.startswith(("।", "."))
    assert any(c.rstrip().endswith(("।", ".", ":")) or c.split("\n")[-1].startswith("- ") for c in chunks)


def test_decimal_not_split():
    assert ingest.split_sentences("उत्पन्न 2.5 लाख असावे. पुढचे वाक्य.") == ["उत्पन्न 2.5 लाख असावे.", "पुढचे वाक्य."]


def test_html_input(tmp_path):
    html = ("<html><head><style>x{}</style></head><body><h1>शासन निर्णय</h1><p>वय २१ ते ६५ वर्षे असावे।</p>"
            "<ul><li>आधार कार्ड</li><li>रेशन कार्ड</li></ul><script>var a=1</script></body></html>")
    _, chunks, _ = run(tmp_path, html, name="a.html")
    j = "\n".join(chunks)
    assert "var a" not in j and "x{}" not in j
    assert "- आधार कार्ड" in j and "- रेशन कार्ड" in j


def test_stable_ids_deterministic(tmp_path):
    a = run(tmp_path, GOOD)[0]
    b = run(tmp_path, GOOD)[0]
    assert a == b


def test_no_line_starts_with_separator(tmp_path):
    _, chunks, _ = run(tmp_path, "शासन निर्णय आहे. आधार कार्ड आवश्यक आहे.\n---\nपुढील मजकूर येथे आहे आणि तो लांब आहे.")
    assert all(not re.search(r"(?m)^---", c) for c in chunks)


MOJIBAKE_UTF8 = "à¤²à¤¾à¤¡à¤•à¥€ à¤¬à¤¹à¥€à¤£ à¤¯à¥‹à¤œà¤¨à¤¾ à¤…à¤°à¥à¤œ à¤•à¤¸à¤¾ à¤­à¤°à¤¾à¤µà¤¾ " * 5
KRUTI_DEV = ("ykMdh cgh.k ;kstuk ikS: vkèkkj dkMZ] mRiUukpk nk[kyk] cWad ikliqd ¼ykHkkFkhZ½ vtZ Hkjrkuk dkxni=s tksMkohr "
             "vkS: vtZ ernkj;knh orhy ukokP;k ek;uks ukoklkj Lor%P;k cWad [kkR;kr lk.kkjk gksbZy ") * 3
GLYPH_GARBAGE = " �� " * 20


@pytest.mark.parametrize("bad", [MOJIBAKE_UTF8, KRUTI_DEV, GLYPH_GARBAGE])
def test_mojibake_is_rejected(tmp_path, bad):
    with pytest.raises(ingest.IngestError) as e:
        run(tmp_path, bad)
    assert "REFUSING" in str(e.value) and "OCR" in str(e.value)


def test_empty_text_suggests_ocr(tmp_path):
    with pytest.raises(ingest.IngestError) as e:
        run(tmp_path, "   \n  ")
    assert "OCR" in str(e.value)


def test_plain_english_passes(tmp_path):
    eng = ("The applicant shall be a woman resident of the State and the age of the applicant must be between 21 and 65 "
           "years. The annual family income shall not exceed Rs. 2.5 lakh. The documents are to be uploaded for the scheme "
           "and the bank account must be linked to Aadhaar for the purpose of direct benefit transfer.")
    _, chunks, _ = run(tmp_path, eng)
    assert chunks


def test_cli_dry_run_and_refusal(tmp_path, capsys):
    p = tmp_path / "good.txt"
    p.write_text(GOOD, encoding="utf-8")
    assert ingest.main([str(p), "--source", "S", "--dry-run", "--chunk-chars", "150"]) == 0
    assert "| id |" in capsys.readouterr().out
    out = tmp_path / "o" / "x.txt"
    assert not out.exists()
    assert ingest.main([str(p), "--source", "S", "--out", str(out), "--id-prefix", "LB-GR"]) == 0
    assert out.read_text(encoding="utf-8").startswith("SOURCE: S")
    bad = tmp_path / "bad.txt"
    bad.write_text(MOJIBAKE_UTF8, encoding="utf-8")
    out2 = tmp_path / "o" / "y.txt"
    assert ingest.main([str(bad), "--source", "S", "--out", str(out2)]) == 2
    assert not out2.exists()
