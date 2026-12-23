"""[사용자 규칙 2026-12-23] 장줄 쉼: 같은 색 k장+ 줄 동안 + 끝난 뒤 after장 쉼."""
from services.prediction.line_guard import long_line


def test_line_in_progress():
    r = long_line('RBRBBBBBB', 6, 2)
    assert r and r['kind'] == 'line' and r['n'] == 6 and r['color'] == 'BLACK'


def test_short_line_no_rest():
    assert long_line('RBRBBBBB', 6, 2) is None          # 5장은 아님


def test_after_window_counts_cards_since_end():
    assert long_line('BBBBBBR', 6, 2)['left'] == 2       # 끝난 뒤 1장
    assert long_line('BBBBBBRB', 6, 2)['left'] == 1      # 끝난 뒤 2장 (교차여도)
    assert long_line('BBBBBBRBR', 6, 2) is None          # 3장째부터 다시 걸기
    assert long_line('BBBBBBRR', 6, 2)['kind'] == 'after'


def test_after_zero_and_new_line():
    assert long_line('BBBBBBR', 6, 0) is None
    assert long_line('BBBBBBRRRRRR', 6, 2)['kind'] == 'line'   # 새 장줄


def test_empty_and_bad_k():
    assert long_line('', 6, 2) is None and long_line('BBBBBBB', 0, 2) is None
