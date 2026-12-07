"""실행: python tests/test_day_rhythm.py"""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.day_rhythm import read_rhythm  # noqa: E402

KST = timezone(timedelta(hours=9))
NOW = datetime(2026, 12, 7, 15, tzinfo=KST).timestamp()
YDAY = datetime(2026, 12, 6, 15, tzinfo=KST).timestamp()


def _cards(lengths, at, start=1, color='RED'):
    """길이 목록을 번갈아 칠한다. 마지막 구간이 진행 중."""
    cards, gid = [], start
    for n in lengths:
        for _ in range(n):
            cards.append({'gameID': gid, 'color': color, 'at': at})
            gid += 1
        color = 'BLACK' if color == 'RED' else 'RED'
    return cards


def test_after_a_low_stretch_a_starting_line_is_followed():
    # 낮게 5구간 뒤 장줄 6이 두 번. 지금 낮게 4구간 + 2개째.
    past = [1, 1, 1, 1, 1, 6, 1, 1, 1, 1, 1, 6]
    cards = _cards(past + [1, 1, 1, 1, 2], NOW)
    got = read_rhythm(cards, NOW)
    assert got['color'] == 'RED' and '따라감' in got['why']


def test_a_short_low_stretch_does_not_chase_a_two():
    cards = _cards([1, 1, 1, 1, 1, 6, 1, 2], NOW)
    got = read_rhythm(cards, NOW)
    assert got['color'] is None
    assert '나올 수' in got['why']


def test_a_long_line_drops_when_it_reaches_todays_length():
    cards = _cards([1, 1, 1, 1, 6, 1, 1, 1, 1, 6, 6], NOW)
    got = read_rhythm(cards, NOW)
    assert got['color'] == 'BLACK' and '낮아짐' in got['why']


def test_today_overrides_a_longer_past():
    past = _cards([1] * 10 + [8], YDAY, start=1)
    today = _cards([1, 1, 1, 1, 5, 1, 1, 1, 1, 2], NOW, start=100, color='BLACK')
    got = read_rhythm(past + today, NOW)
    assert got['source'] == '오늘' and got['color'] == 'RED' and '오늘' in got['why']


def test_after_the_usual_burst_the_next_short_run_is_low():
    # 장줄 하나 뒤 낮게가 반복. 장줄 직후 1개째는 낮게.
    cards = _cards([1, 1, 1, 1, 6, 1, 1, 1, 1, 6, 1], NOW)
    got = read_rhythm(cards, NOW)
    assert got['name'] == '낮게' and got['color'] == 'BLACK' and '낮게로 봄' in got['why']


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
