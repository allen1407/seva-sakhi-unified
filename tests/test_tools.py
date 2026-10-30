import pytest

from tools import eval_wer, sus


def test_wer_counts_word_errors():
    assert eval_wer.wer("मला पैसे मिळाले", "मला पैसे मिळाले") == (0, 3)
    assert eval_wer.wer("मला पैसे मिळाले", "मला मिळाले") == (1, 3)
    assert eval_wer.wer("a b c d", "a x c") == (2, 4)


def test_cer_ignores_spaces_and_case():
    assert eval_wer.cer("Ab c", "abc")[0] == 0


def test_summary_groups_by_dialect():
    rows = [{"dialect": "Varhadi", "reference": "a b", "hypothesis": "a c"},
            {"dialect": "Standard", "reference": "a b", "hypothesis": "a b"}]
    out = eval_wer.summarise(rows)
    assert "| Varhadi | 1 | 2 | 50.0 |" in out and "| ALL | 2 | 4 | 25.0 |" in out


def test_sus_extremes():
    assert sus.sus_score([5, 1] * 5) == 100
    assert sus.sus_score([1, 5] * 5) == 0
    with pytest.raises(ValueError):
        sus.sus_score([3] * 9)
