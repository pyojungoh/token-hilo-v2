"""실행: python -m pytest tests/test_grade_calib.py -q"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.grade_calib import bucket_key, grade  # noqa: E402


def _row(method='color_line', red=10, black=6, hit=True, actual='RED', grade_prev=None):
    return {
        'method': method,
        'pick_method': method,
        'tally': {'RED': red, 'BLACK': black},
        'hit': hit,
        'actual': actual,
        'grade': grade_prev,
    }


def test_bucket_key_margin_bands():
    assert bucket_key({'method': 'wave', 'tally': {'RED': 5, 'BLACK': 5}}) == 'wave|0'
    assert bucket_key({'method': 'wave', 'tally': {'RED': 6, 'BLACK': 4}}) == 'wave|1-2'
    assert bucket_key({'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}}) == 'color_line|3-5'
    assert bucket_key({'method': 'wave', 'tally': {'RED': 12, 'BLACK': 4}}) == 'wave|6+'


def test_strong_when_bucket_hot():
    # reversed 기준 최근 300 = 리스트 끝 → 맞은 170을 뒤에
    past = [_row(hit=False) for _ in range(130)] + [_row(hit=True) for _ in range(170)]
    got = grade({'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}}, past)
    assert got['grade'] == '강'
    assert got['n'] == 300
    assert got['rate'] == round(170 / 300, 4)


def test_weak_when_bucket_cold():
    past = [_row(hit=True) for _ in range(130)] + [_row(hit=False) for _ in range(170)]
    got = grade({'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}}, past)
    assert got['grade'] == '하'
    assert got['rate'] == round(130 / 300, 4)


def test_mid_when_too_few():
    past = [_row(hit=True) for _ in range(49)]
    got = grade({'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}}, past)
    assert got['grade'] == '중'
    assert '표본 부족' in got['why']
    assert got['n'] == 49


def test_method_fallback():
    # 표차 3-5 키는 10판뿐, 같은 method 만으로 60판 58.3%
    sparse = [_row(red=10, black=6, hit=True) for _ in range(10)]
    wide = [_row(red=5, black=5, hit=False) for _ in range(25)] + [_row(red=5, black=5, hit=True) for _ in range(25)]
    past = sparse + wide
    got = grade({'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}}, past)
    assert got['grade'] == '강'
    assert got['n'] == 60
    assert got['key'] == 'color_line'
    assert got['rate'] == round(35 / 60, 4)


def test_hysteresis():
    # 최근 300 적중 162 → 54%, 직전 등급 강 → 강 유지
    past_keep = [_row(hit=False) for _ in range(138)] + [_row(hit=True) for _ in range(162)]
    past_keep[-1]['grade'] = '강'
    keep = grade({'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}}, past_keep)
    assert abs(keep['rate'] - 0.54) < 1e-9
    assert keep['grade'] == '강'

    # 156/300 = 52% → 중
    past_drop = [_row(hit=False) for _ in range(144)] + [_row(hit=True) for _ in range(156)]
    past_drop[-1]['grade'] = '강'
    drop = grade({'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}}, past_drop)
    assert abs(drop['rate'] - 0.52) < 1e-9
    assert drop['grade'] == '중'


def test_joker_excluded():
    jokers = [_row(hit=False, actual='JOKER') for _ in range(200)]
    color = [_row(hit=True) for _ in range(50)]
    past = jokers + color
    got = grade({'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}}, past)
    assert got['n'] == 50
    assert got['rate'] == 1.0
