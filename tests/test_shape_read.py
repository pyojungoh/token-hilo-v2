"""실행: python -m pytest tests/test_shape_read.py -q"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest  # noqa: E402
from services.prediction import shape_read as sr  # noqa: E402


@pytest.fixture(autouse=True)
def _small(monkeypatch):
    monkeypatch.setattr(sr, 'SHAPE_K', 2)
    monkeypatch.setattr(sr, 'SHAPE_CAP', 5)
    monkeypatch.setattr(sr, 'SHAPE_LOOKBACK', 3000)
    monkeypatch.setattr(sr, 'SHAPE_MIN_N', 2)


def _flow(s):
    return [(i, 'RED' if ch == 'R' else 'BLACK') for i, ch in enumerate(s)]


def test_label_and_history():
    # RR B 가 반복 → 지문이 과거에 여러 번 나온다
    r = sr.read(_flow('RRBRRBRRBRRBRRB'))
    assert r['label']                 # 사람말 모양 라벨
    assert r['fp'] is not None
    assert r['n'] >= 2                 # 과거 매칭
    assert r['same'] is not None and r['flip'] is not None
    assert r['same'] + r['flip'] == 100


def test_short_flow_is_safe():
    r = sr.read(_flow('RB'))
    assert 'label' in r and r['same'] is None   # 표본 부족이어도 안전하게


def test_too_few_matches_hides_pct():
    # 지문이 거의 안 겹치는 짧은 흐름
    r = sr.read(_flow('RBRBB'))
    assert r['same'] is None or r['n'] >= 2
