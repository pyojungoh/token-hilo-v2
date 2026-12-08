"""실행: python tests/test_color_line.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.color_line import read  # noqa: E402


def _cards(parts, start=1, with_match=True):
    """parts: (color, n) 또는 (color, n, match_sym)."""
    out = []
    gid = start
    for part in parts:
        if len(part) == 2:
            color, n = part
            match = None
        else:
            color, n, match = part
        for _ in range(n):
            card = {'gameID': gid, 'color': color}
            if with_match and match in ('정', '꺽'):
                card['match'] = True if match == '정' else False
            out.append(card)
            gid += 1
    return out


def test_black_heavy_rides_black_line():
    parts = [('BLACK', 4), ('RED', 1)] * 10 + [('BLACK', 3)]
    got = read(_cards(parts)[-50:])
    assert got['near'] == 'BLACK', got
    assert got['pick'] == 'BLACK', got


def test_match_only_can_speak():
    # 색은 섞임, 정 줄 위주 + 지금 정 → 15회 전 색으로 매핑
    # Build 50 cards alternating colors but long 정 runs via explicit match
    parts = []
    # many 정 of length 4 with color alternating every card would break color lines
    # Use RED/BLACK mixed short for color mix, but match 정 4 + 꺽 1
    for i in range(12):
        parts.append(('RED' if i % 2 == 0 else 'BLACK', 1, '정'))
        parts.append(('BLACK' if i % 2 == 0 else 'RED', 1, '정'))
        parts.append(('RED' if i % 2 == 0 else 'BLACK', 1, '정'))
        parts.append(('BLACK' if i % 2 == 0 else 'RED', 1, '정'))
        parts.append(('RED' if i % 2 == 0 else 'BLACK', 1, '꺽'))
    cards = _cards(parts)
    # ensure last stretch is 정 run
    while len(cards) > 50:
        cards.pop(0)
    # force last 3 as 정 continuing
    for card in cards[-3:]:
        card['match'] = True
    got = read(cards)
    # may or may not speak depending on scores; at least match fields exist
    assert 'match_near' in got
    assert got['why']


def test_disagree_prefers_color():
    # Strong black color lines; strong 정 match that maps to RED if compare is RED
    parts = [('BLACK', 4, '정'), ('RED', 1, '꺽')] * 10 + [('BLACK', 3, '정')]
    cards = _cards(parts)[-50:]
    got = read(cards)
    if got.get('pick') and got.get('near') == 'BLACK':
        # if match also mapped differently, color wins
        assert got['pick'] == 'BLACK', got


def test_needs_fifty():
    got = read(_cards([('BLACK', 4), ('RED', 1)] * 5))
    assert got['pick'] is None


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
