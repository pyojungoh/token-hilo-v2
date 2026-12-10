"""실행: python -m pytest tests/test_height_seq.py -q"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest  # noqa: E402
from services.prediction import height_seq as hs  # noqa: E402


@pytest.fixture(autouse=True)
def _small(monkeypatch):
    monkeypatch.setattr(hs, 'HSEQ_K', 3)
    monkeypatch.setattr(hs, 'HSEQ_MAX', 8)


def _flow(s):
    return [(i, 'RED' if ch == 'R' else 'BLACK') for i, ch in enumerate(s)]


def test_arith_follow_when_short():
    # 끝난 줄 2,3,4 → 다음 예상 5, 현재 줄 1장뿐 → 따라가기
    got = hs.read(_flow('BBRRRBBBBR'))
    assert got['seq'] == [2, 3, 4]
    assert got['exp'] == 5
    assert got['cur'] == 1
    assert got['pick'] == 'RED'


def test_arith_flip_when_reached():
    # 2,3,4 → 예상 5, 현재 줄이 이미 5장 → 꺾기
    got = hs.read(_flow('BBRRRBBBBRRRRR'))
    assert got['exp'] == 5
    assert got['cur'] == 5
    assert got['pick'] == 'BLACK'


def test_not_arith_no_pick():
    # 3,3,3 (평평) → 신호 아님
    got = hs.read(_flow('RRRBBBRRRB'))
    assert got['pick'] is None
