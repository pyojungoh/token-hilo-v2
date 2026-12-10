"""실행: python -m pytest tests/test_grade_calib.py -q"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.grade_calib import bucket_key, grade, pong20_ratio  # noqa: E402
import pytest  # noqa: E402
from services.prediction import grade_calib as _gc  # noqa: E402


@pytest.fixture(autouse=True)
def _fixed_thresholds(monkeypatch):
    """로직만 검증하도록 등급 문턱을 예전 값(표본 50·강 0.55)으로 고정한다. 기본 설정과 분리."""
    monkeypatch.setattr(_gc, 'GRADE_MIN_N', 50)
    monkeypatch.setattr(_gc, 'GRADE_STRONG', 0.55)
    monkeypatch.setattr(_gc, 'GRADE_WEAK', 0.45)
    monkeypatch.setattr(_gc, 'GRADE_REBOUND_STRONG', 0.53)
    monkeypatch.setattr(_gc, 'DEEP_COLD_MAX', 0.0)   # 버킷 테스트엔 깊은바닥 끔


def _row(method='color_line', red=10, black=6, hit=True, actual='RED', grade_prev=None, pong20=None, lose_streak=None):
    return {
        'method': method,
        'pick_method': method,
        'tally': {'RED': red, 'BLACK': black},
        'hit': hit,
        'actual': actual,
        'grade': grade_prev,
        'pong20': pong20,
        'lose_streak': lose_streak,
    }


def test_bucket_key_margin_bands():
    assert bucket_key({'method': 'wave', 'tally': {'RED': 5, 'BLACK': 5}}) == 'wave|0|-'
    assert bucket_key({'method': 'wave', 'tally': {'RED': 6, 'BLACK': 4}}) == 'wave|1-2|-'
    assert bucket_key({'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}}) == 'color_line|3-5|-'
    assert bucket_key({'method': 'wave', 'tally': {'RED': 12, 'BLACK': 4}}) == 'wave|6+|-'


def test_pong_band_splits_bucket_key():
    base = {'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}}
    assert bucket_key({**base, 'pong20': 0.7}) != bucket_key({**base, 'pong20': 0.2})
    assert bucket_key({**base, 'pong20': 0.7}).endswith('|P')
    assert bucket_key({**base, 'pong20': 0.2}).endswith('|p')


def test_pong_fallback_before_method_only():
    # 풀 키(표차 3-5·퐁당많음)는 10판뿐.
    # 방식|퐁당(P) 은 60판 58% → 방식만 폴백보다 먼저 쓰여야 한다.
    sparse = [_row(red=10, black=6, hit=True, pong20=0.7) for _ in range(10)]
    same_pong = (
        [_row(red=5, black=5, hit=False, pong20=0.7) for _ in range(25)]
        + [_row(red=5, black=5, hit=True, pong20=0.7) for _ in range(25)]
    )
    # 방식만 보면 더 많지만 퐁당 다른 판 — 방식|퐁당이 먼저면 key 는 color_line|P
    other = [_row(red=8, black=2, hit=True, pong20=0.1) for _ in range(80)]
    past = sparse + same_pong + other
    got = grade({'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}, 'pong20': 0.7}, past)
    assert got['key'] == 'color_line|P'
    assert got['n'] == 60
    assert got['grade'] == '중'
    assert '퐁당많음' in got['why']


def test_strong_when_bucket_hot():
    past = [_row(hit=False) for _ in range(130)] + [_row(hit=True) for _ in range(170)]
    got = grade({'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}}, past)
    assert got['grade'] == '중'
    assert got['n'] == 300
    assert got['rate'] == round(170 / 300, 4)


def test_weak_when_bucket_cold():
    past = [_row(hit=True) for _ in range(130)] + [_row(hit=False) for _ in range(170)]
    got = grade({'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}}, past)
    assert got['grade'] == '중'
    assert got['rate'] == round(130 / 300, 4)


def test_mid_when_too_few():
    past = [_row(hit=True) for _ in range(49)]
    got = grade({'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}}, past)
    assert got['grade'] == '중'
    assert '표본 부족' in got['why']
    assert got['n'] == 49


def test_method_fallback():
    # 표차·퐁당 풀 키와 방식|퐁당 모두 부족 → 방식만
    sparse = [_row(red=10, black=6, hit=True, pong20=0.7) for _ in range(10)]
    wide = (
        [_row(red=5, black=5, hit=False, pong20=0.2) for _ in range(25)]
        + [_row(red=5, black=5, hit=True, pong20=0.2) for _ in range(25)]
    )
    past = sparse + wide
    got = grade({'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}, 'pong20': 0.7}, past)
    assert got['grade'] == '중'
    assert got['n'] == 60
    assert got['key'] == 'color_line'
    assert got['rate'] == round(35 / 60, 4)


def test_deepcold_grade(monkeypatch):
    # 최근 25판 승률 바닥(32% < 36%) → 강(deepcold)
    monkeypatch.setattr(_gc, 'DEEP_COLD_MAX', 0.36)
    monkeypatch.setattr(_gc, 'DEEP_COLD_WIN', 25)
    rec = {'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}}
    cold = [_row(hit=False) for _ in range(17)] + [_row(hit=True) for _ in range(8)]
    got = grade(rec, cold)
    assert got['key'] == 'deepcold'
    assert got['grade'] == '강'
    warm = [_row(hit=(i % 2 == 0)) for i in range(25)]
    got2 = grade(rec, warm)
    assert got2['key'] != 'deepcold'


def test_rebound_grade():
    # 3·4연패 반등 자리에서만 강: 과거 반등 승률 54%(>=0.53) → 강, 50% → 중
    rec = {'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}, 'lose_streak': 4}
    hot = [_row(hit=True, lose_streak=3) for _ in range(162)] + [_row(hit=False, lose_streak=3) for _ in range(138)]
    got = grade(rec, hot)
    assert got['key'] == 'rebound34'
    assert got['grade'] == '강'

    coin = [_row(hit=True, lose_streak=4) for _ in range(150)] + [_row(hit=False, lose_streak=4) for _ in range(150)]
    got2 = grade(rec, coin)
    assert got2['key'] == 'rebound34'
    assert got2['grade'] == '중'


def test_joker_excluded():
    jokers = [_row(hit=False, actual='JOKER') for _ in range(200)]
    color = [_row(hit=True) for _ in range(50)]
    past = jokers + color
    got = grade({'method': 'color_line', 'tally': {'RED': 10, 'BLACK': 6}}, past)
    assert got['n'] == 50
    assert got['rate'] == 1.0


def test_pong20_ratio_skips_open_run():
    # R B R B RR → 끝난 구간 1,1,1,1 과 열린 2. 퐁당 비율 4/4=1
    flow = [(i, c) for i, c in enumerate(['RED', 'BLACK', 'RED', 'BLACK', 'RED', 'RED'])]
    assert pong20_ratio(flow) == 1.0
