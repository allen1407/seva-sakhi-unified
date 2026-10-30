import pytest

from app import nlu_mr as n

INT_CASES = [
    ("४७", 47), ("47", 47), ("सत्तेचाळीस", 47), ("माझे वय सत्तेचाळीस आहे", 47), ("वय 47 वर्षे", 47),
    ("पंचेचाळीस", 45), ("पंचेचाळिस", 45), ("पंचेचाळीस वर्षे", 45), ("एकुणीस", 19), ("एकोणीस", 19),
    ("चौऱ्याऐंशी", 84), ("सत्तावन्न", 57), ("सहा", 6), ("शून्य", 0), ("०", 0), ("अठरा", 18),
    ("एकवीस", 21), ("बावन्न", 52), ("नव्वद", 90), ("नव्व्याण्णव", 99),
    ("शंभर", 100), ("दोनशे", 200), ("एकशे पाच", 105), ("सव्वाशे", 125), ("दीडशे", 150),
    ("अडीचशे", 250), ("साडेतीनशे", 350), ("नऊशे नव्वद", 990),
    ("हजार", 1000), ("एक हजार पाचशे", 1500), ("दोन हजार पाच", 2005), ("बारा हजार", 12000),
    ("साडेतीन हजार", 3500), ("अडीच हजार", 2500), ("पन्नास हजार रुपये", 50000),
    ("लाख", 100000), ("दीड लाख", 150000), ("सव्वा लाख", 125000), ("पाऊण लाख", 75000),
    ("अडीच लाख", 250000), ("दोन लाख पन्नास हजार", 250000), ("तीन कोटी", 30000000),
    ("साडेदोन लाख", 250000), ("सव्वादोन लाख", 225000), ("पावणेतीन लाख", 275000),
    ("३ लाख", 300000), ("3 लाख", 300000), ("3.5 लाख", 350000), ("2,50,000", 250000),
    ("50,000", 50000), ("50 000", 50000), ("2 50 000", 250000), ("₹1,20,000", 120000),
    ("एकोणीसशे नव्वद", 1990), ("दोनलाख", 200000), ("पाच हजार रुपये आहे", 5000),
    ("दीड", None), ("4 7", None), ("दोन दोन", None), ("माहीत नाही", None), ("", None),
    ("पन्नास आणि साठ", None), ("मी घरी आहे", None),
]


@pytest.mark.parametrize("text,expected", INT_CASES)
def test_parse_int(text, expected):
    assert n.parse_int(text) == expected


def test_amount_same_engine():
    assert n.parse_amount("दोन लाख पन्नास हजार") == 250000
    assert n.parse_amount("अडीच लाख रुपये") == 250000
    assert n.parse_amount("काहीच नाही") is None


YN_CASES = [
    ("हो", True), ("होय", True), ("हां", True), ("हाँ", True), ("बरोबर", True), ("बरोबर आहे", True),
    ("आहे", True), ("केली", True), ("yes", True), ("Yes.", True), ("होय बरोबर आहे", True),
    ("हो, आहे", True), ("ठीक आहे", True),
    ("नाही", False), ("नको", False), ("नाहीये", False), ("चुकीचे", False), ("चूक", False),
    ("no", False), ("नाही नाही", False), ("माझ्याकडे दाखला नाही", False), ("चुकीचे आहे", False),
    ("बरोबर नाही", False), ("नको, पुन्हा सांगते", False), ("नाहीत", False),
    ("हो नाही", None), ("काहीतरी", None), ("", None), ("सत्तेचाळीस", None),
]


@pytest.mark.parametrize("text,expected", YN_CASES)
def test_parse_yesno(text, expected):
    assert n.parse_yesno(text) is expected


CMD_CASES = [
    ("पुन्हा सांगा", "repeat"), ("परत सांगा", "repeat"), ("repeat", "repeat"), ("मागे", "back"),
    ("मागे जा", "back"), ("सोडा", "skip"), ("पुढे", "skip"), ("skip", "skip"), ("थांबा", "stop"),
    ("stop", "stop"), ("ऐकू आले नाही", "repeat"), ("सत्तेचाळीस", None), ("माझे नाव सुनीता", None),
    ("", None),
]


@pytest.mark.parametrize("text,expected", CMD_CASES)
def test_parse_command(text, expected):
    assert n.parse_command(text) == expected


NAME_CASES = [
    ("माझे नाव सुनीता पाटील आहे", "सुनीता पाटील"), ("सुनीता पाटील", "सुनीता पाटील"),
    ("माझं नाव लक्ष्मी आहे.", "लक्ष्मी"), ("नाव आहे गीता शिंदे", "गीता शिंदे"),
    ("my name is sunita patil", "Sunita Patil"), ("मला लोक रेखा म्हणतात", "रेखा"),
    ("आहे", ""), ("  सुनीता,  ", "सुनीता"),
]


@pytest.mark.parametrize("text,expected", NAME_CASES)
def test_clean_name(text, expected):
    assert n.clean_name(text) == expected


DATE_CASES = [
    ("15/03/1990", "1990-03-15"), ("१५-०३-१९९०", "1990-03-15"), ("5.1.2001", "2001-01-05"),
    ("१५ मार्च १९९०", "1990-03-15"), ("पंधरा मार्च एकोणीसशे नव्वद", "1990-03-15"),
    ("बारा ऑगस्ट दोन हजार पाच", "2005-08-12"), ("1990-03-15", "1990-03-15"),
    ("31/02/1990", None), ("15/03/90", None), ("पंधरा मार्च", None), ("", None),
]


@pytest.mark.parametrize("text,expected", DATE_CASES)
def test_parse_date(text, expected):
    assert n.parse_date(text) == expected


def test_table_size():
    assert len(INT_CASES) + len(YN_CASES) + len(CMD_CASES) + len(NAME_CASES) + len(DATE_CASES) >= 100
