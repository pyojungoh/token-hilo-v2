"""실행: python tests/test_joker_risk.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.joker_risk import read  # noqa: E402


def _card(gid, color=None, joker=False):
    if joker:
        return {'gameID': gid, 'color': None, 'joker': True, 'result': 'JOKER', 'label': 'JOKER'}
    return {'gameID': gid, 'color': color or 'RED'}


def test_quiet_history_is_low():
    cards = [_card(i, 'RED' if i % 2 == 0 else 'BLACK') for i in range(1, 201)]
    got = read(cards)
    assert got['level'] == '낮음', got
    assert got['prev_joker'] is False


def test_after_joker_warns():
    cards = [_card(i, 'RED' if i % 2 == 0 else 'BLACK') for i in range(1, 100)]
    cards.append(_card(100, joker=True))
    got = read(cards)
    assert got['prev_joker'] is True
    assert got['level'] in ('주의', '높음'), got


def test_cluster_raises():
    cards = [_card(i, 'BLACK') for i in range(1, 80)]
    cards.append(_card(80, joker=True))
    cards.append(_card(81, 'RED'))
    cards.append(_card(82, joker=True))
    got = read(cards)
    assert got['cluster'] is True
    assert got['level'] in ('주의', '높음'), got


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
