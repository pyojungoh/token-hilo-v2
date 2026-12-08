"""실행: python tests/test_line_wave.py"""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.line_wave import read  # noqa: E402

KST = timezone(timedelta(hours=9))
NOW = datetime(2026, 12, 7, 15, 0, tzinfo=KST).timestamp()


def _cards(spec, start):
    out = []
    gid = start
    for color, n in spec:
        for _ in range(n):
            out.append({'gameID': gid, 'color': color})
            gid += 1
    return out


def test_long_short_repeat_rides_until_the_long_length():
    cards = _cards([('RED', 3), ('BLACK', 1), ('RED', 3), ('BLACK', 1), ('RED', 2)], 1)
    got = read(cards, NOW)
    assert got['pick'] == 'RED'
    assert '3장까지' in got['why']


def test_long_short_repeat_flips_when_the_length_is_full():
    cards = _cards([('RED', 3), ('BLACK', 1), ('RED', 3), ('BLACK', 1), ('RED', 3)], 1)
    got = read(cards, NOW)
    assert got['pick'] == 'BLACK'


def test_open_line_rides_until_todays_frozen_break():
    early = _cards([('RED', 4), ('BLACK', 1)] * 4, 1)
    late = _cards([('BLACK', 8), ('RED', 1)] * 5 + [('BLACK', 8), ('RED', 2)], 900)
    got = read(early + late, NOW)
    assert got['break_at'] == 4
    assert got['pick'] == 'RED'


def test_todays_low_chunk_rides_until_two():
    cards = _cards([('RED', 2), ('BLACK', 2), ('RED', 2), ('BLACK', 1)], 900)
    got = read(cards, NOW)
    assert got['chunk'] is True
    assert got['pick'] == 'BLACK'
    assert '2장까지' in got['why']


def test_todays_low_chunk_switches_when_two_is_full():
    cards = _cards([('RED', 2), ('BLACK', 2), ('RED', 2), ('BLACK', 2)], 900)
    got = read(cards, NOW)
    assert got['chunk'] is True
    assert got['pick'] == 'RED'


def test_yesterdays_low_chunk_is_not_used():
    cards = _cards([('RED', 2), ('BLACK', 2), ('RED', 2), ('BLACK', 1)], 1)
    old = NOW - 2 * 86400
    for card in cards:
        card['at'] = old
    got = read(cards, NOW)
    assert got['chunk'] is False
    assert got['pick'] is None


def test_lines_only_chunk_keeps_a_long_line():
    early = _cards([('RED', 4), ('BLACK', 1)] * 4, 1)
    late = _cards([('BLACK', 8), ('RED', 4), ('BLACK', 4), ('RED', 10), ('BLACK', 12), ('RED', 8), ('BLACK', 4)], 900)
    got = read(early + late, NOW)
    assert got['pick'] == 'BLACK'
    assert got['chunk'] is True
    assert '끊지 않고' in got['why']


def test_lines_only_chunk_rides_from_the_first_card():
    cards = _cards([('BLACK', 8), ('RED', 4), ('BLACK', 4), ('RED', 10), ('BLACK', 12), ('RED', 8), ('BLACK', 1)], 900)
    got = read(cards, NOW)
    assert got['pick'] == 'BLACK'
    assert got['chunk'] is True
    assert '끊지 않고' in got['why']


def test_mixed_day_still_uses_todays_break():
    early = _cards([('RED', 4), ('BLACK', 1)] * 4, 1)
    late = _cards([('BLACK', 8), ('RED', 1)] * 5 + [('BLACK', 8), ('RED', 2)], 900)
    got = read(early + late, NOW)
    assert got['break_at'] == 4
    assert got['pick'] == 'RED'
    assert '끊지 않고' not in got['why']


def test_line_at_the_frozen_break_changes_color():
    early = _cards([('RED', 4), ('BLACK', 1)] * 4, 1)
    late = _cards([('BLACK', 8), ('RED', 1)] * 5 + [('BLACK', 8), ('RED', 4)], 900)
    got = read(early + late, NOW)
    assert got['break_at'] == 4
    assert got['pick'] == 'BLACK'


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
