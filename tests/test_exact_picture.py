"""실행: python tests/test_exact_picture.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.exact_picture import read  # noqa: E402

NOW = 1_796_000_000.0


def _cards(parts):
    out = []
    gid = 1
    for color, n in parts:
        for _ in range(n):
            out.append({'gameID': gid, 'color': color})
            gid += 1
    return out


def test_exact_repeat_that_stopped_flips():
    cards = _cards([('BLACK', 2), ('RED', 1)] * 6 + [('BLACK', 2)])
    got = read(cards, NOW)
    assert got['pick'] == 'RED', got
    assert got['text']
    assert '꺾임' in got['why']
    assert '오늘' in got['why']


def test_exact_repeat_that_continued_rides():
    cards = _cards([('BLACK', 3), ('RED', 1)] * 6 + [('BLACK', 2)])
    got = read(cards, NOW)
    assert got['pick'] == 'BLACK', got
    assert '이어짐' in got['why']


def test_short_picture_is_not_ultra():
    cards = _cards([('BLACK', 2), ('RED', 1), ('BLACK', 4), ('RED', 1), ('BLACK', 2), ('RED', 1),
                    ('BLACK', 3), ('RED', 1), ('BLACK', 2)])
    got = read(cards, NOW)
    assert got['pick'] is None, got


def test_yesterday_repeat_is_not_ultra():
    cards = _cards([('BLACK', 2), ('RED', 1)] * 6 + [('BLACK', 2)])
    for card in cards:
        card['at'] = NOW - 2 * 86400
    got = read(cards, NOW)
    assert got['pick'] is None, got


def test_length_four_is_not_the_same_as_three():
    cards = _cards([('BLACK', 3), ('RED', 1)] * 3 + [('BLACK', 4)])
    got = read(cards, NOW)
    assert got['pick'] is None, got


def test_two_copies_stay_quiet():
    cards = _cards([('BLACK', 2), ('RED', 1)] * 2 + [('BLACK', 2)])
    got = read(cards, NOW)
    assert got['pick'] is None


_REPEAT = [('RED', 1), ('BLACK', 1), ('RED', 2), ('BLACK', 1)]


def test_third_21211_today_rides_without_ultra():
    cards = _cards(_REPEAT + [('RED', 3), ('BLACK', 5)] + _REPEAT + [('RED', 2), ('BLACK', 5)]
                   + _REPEAT + [('RED', 2)])
    got = read(cards, NOW)
    assert got['pick'] == 'RED', got
    assert got['ultra'] is False
    assert '21211' in got['why'] and '3번째' in got['why']


def test_second_21211_today_stays_quiet():
    cards = _cards(_REPEAT + [('RED', 3), ('BLACK', 5)] + _REPEAT + [('RED', 2)])
    got = read(cards, NOW)
    assert got['pick'] is None, got


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
