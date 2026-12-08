"""실행: python -m pytest tests  (또는 python tests/test_main_confidence.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.main_confidence import grade  # noqa: E402


def test_high_when_follow_and_method_hot():
    past = [{'pick_method': 'wave', 'hit': True} for _ in range(20)]
    past[0]['hit'] = False  # 19/20
    got = grade('RED', 'wave', 'RED', past)
    assert got['grade'] == '높음'
    assert got['signals']['follow'] == 1
    assert got['signals']['method_rate'] >= 0.52


def test_low_when_break():
    past = [{'pick_method': 'wave', 'hit': True} for _ in range(20)]
    got = grade('BLACK', 'wave', 'RED', past)
    assert got['grade'] == '낮음'
    assert got['signals']['follow'] == 0


def test_low_when_few_samples():
    past = [{'pick_method': 'wave', 'hit': True} for _ in range(5)]
    got = grade('RED', 'wave', 'RED', past)
    assert got['grade'] == '낮음'
    assert got['signals']['method_rate'] is None


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
