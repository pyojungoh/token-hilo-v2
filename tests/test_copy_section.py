"""실행: python -m pytest tests/test_copy_section.py -q"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest  # noqa: E402
from services.prediction import copy_section as cs  # noqa: E402


@pytest.fixture(autouse=True)
def _small(monkeypatch):
    monkeypatch.setattr(cs, 'COPY_LEN', 2)
    monkeypatch.setattr(cs, 'COPY_LOOKBACK', 400)
    monkeypatch.setattr(cs, 'COPY_MIN_N', 2)
    monkeypatch.setattr(cs, 'COPY_SHARE', 0.70)


def _flow(s):
    return [(i, 'RED' if ch == 'R' else 'BLACK') for i, ch in enumerate(s)]


def test_copy_predicts_dominant_next():
    # 키 'RB'(마지막 2장). 과거 'RB' 뒤가 매번 R → 다음 R 예측
    got = cs.read(_flow('RBRRBRRB'))
    assert got['key'] == 'RB'
    assert got['n'] == 2
    assert got['pick'] == 'RED'
    assert got['share'] == 1.0


def test_copy_too_few_matches():
    # 'RB'가 과거에 한 번도 안 나오면 기록 없음
    got = cs.read(_flow('RRRRRB'))
    assert got['pick'] is None


def test_copy_needs_enough_cards():
    got = cs.read(_flow('R'))
    assert got['pick'] is None
    assert got['n'] == 0
