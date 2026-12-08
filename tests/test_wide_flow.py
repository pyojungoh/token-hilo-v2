"""실행: python tests/test_wide_flow.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.wide_flow import read  # noqa: E402


def _cards(parts, start=1):
    out = []
    gid = start
    for color, n in parts:
        for _ in range(n):
            out.append({'gameID': gid, 'color': color})
            gid += 1
    return out


def test_long_then_short_rides_current():
    # 예전 15: 긴 줄 위주 (4+1) 반복. 최근 15: 짧은 줄·퐁당.
    older = [('BLACK', 4), ('RED', 1)] * 3  # 15장
    near = [('BLACK', 2), ('RED', 1), ('BLACK', 1), ('RED', 2), ('BLACK', 1),
            ('RED', 1), ('BLACK', 2), ('RED', 1), ('BLACK', 1), ('RED', 1), ('BLACK', 2)]
    # trim near to 15
    cards = _cards(older + near)
    colors = [c['color'] for c in cards]
    assert len(colors) >= 30
    cards = cards[-30:]
    # ensure current is last color of near
    got = read(cards)
    assert got['pick'] == cards[-1]['color'], got
    assert got['far'] == 'long', got
    assert got['near'] in ('short', 'pong'), got
    assert '따라감' in got['why']


def test_same_short_stays_quiet():
    parts = [('BLACK', 1), ('RED', 1)] * 20
    got = read(_cards(parts)[-30:])
    assert got['pick'] is None, got


def test_needs_thirty_cards():
    got = read(_cards([('BLACK', 4), ('RED', 1)] * 4))
    assert got['pick'] is None


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
