import pytest

from app import readback as rb


@pytest.mark.parametrize("n,w", [
    (0, "शून्य"), (7, "सात"), (25, "पंचवीस"), (99, "नव्व्याण्णव"), (100, "शंभर"),
    (105, "एकशे पाच"), (250, "दोनशे पन्नास"), (1000, "एक हजार"),
    (1500, "एक हजार पाचशे"), (250000, "दोन लाख पन्नास हजार"),
    (10000000, "एक कोटी"), (2025, "दोन हजार पंचवीस"),
])
def test_number_to_words(n, w):
    assert rb.number_to_words(n) == w


def test_aadhaar_grouped_digits():
    assert rb.aadhaar("1234 5678 9012") == "एक दोन तीन चार, पाच सहा सात आठ, नऊ शून्य एक दोन"


def test_aadhaar_devanagari_digits():
    assert rb.aadhaar("१२३४५६७८९०१२") == rb.aadhaar("123456789012")


def test_aadhaar_bad_length():
    with pytest.raises(ValueError):
        rb.aadhaar("12345")


def test_amount_with_commas():
    assert rb.amount("2,50,000") == "दोन लाख पन्नास हजार रुपये"


def test_date_formats():
    assert rb.date("15/06/2025") == "पंधरा जून दोन हजार पंचवीस"
    assert rb.date("2025-06-15") == rb.date("15-06-2025")


def test_date_invalid():
    with pytest.raises(ValueError):
        rb.date("32/13/2025")


def test_auto_detect():
    assert rb.readback("auto", "123456789012").count(",") == 2
    assert rb.readback("auto", "250000").endswith("रुपये")
    assert "जून" in rb.readback("auto", "15/06/2025")
