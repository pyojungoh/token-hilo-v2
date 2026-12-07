"""실행: python tests/test_orchestra.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.prediction.orchestra import play, played_rate, should_ask  # noqa: E402


def _past(name, hits):
    """hits: 오래된 → 최신 True/False. 그 분석기만 투표."""
    return [{'actual': 'RED', 'hit': h, 'votes': {name: 'RED' if h else 'BLACK'}} for h in hits]


def test_recent_50_picks_the_agent():
    # 예전 80판은 틀림, 최근 40판은 맞음 → 최근이 더 무거워 앉힌다.
    past = _past('color_run', [False] * 80 + [True] * 40)
    votes = [{'name': 'color_run', 'color': 'RED'}, {'name': 'match_run', 'color': 'RED'}]
    past += _past('match_run', [True] * 20)
    got = play(votes, past, labels={'color_run': '색 줄 이어짐', 'match_run': '정/꺽 줄'})
    names = {s['name'] for s in got['seats']}
    assert 'color_run' in names and got['pick'] == 'RED'
    assert '지휘' in got['why']


def test_split_seats_do_not_force_a_color():
    past = _past('color_run', [True] * 20) + _past('match_run', [True] * 20)
    votes = [{'name': 'color_run', 'color': 'RED'}, {'name': 'match_run', 'color': 'BLACK'}]
    got = play(votes, past)
    assert got['pick'] is None


def test_ai_seat_is_dropped_when_it_keeps_missing():
    past = _past('color_run', [True] * 30) + _past('color_pattern', [False] * 30)
    past += _past('match_run', [True] * 20)
    votes = [
        {'name': 'color_run', 'color': 'RED'},
        {'name': 'color_pattern', 'color': 'BLACK'},
        {'name': 'match_run', 'color': 'RED'},
    ]
    got = play(votes, past, roster={'seats': {'color': 'color_pattern'}})
    color_seat = next(s for s in got['seats'] if s['seat'] == 'color')
    assert color_seat['name'] == 'color_run' and color_seat['source'] == 'live'


def test_ask_when_rate_is_low_or_four_streak_starts():
    assert should_ask(0.40, 30, 0) is True
    assert should_ask(0.40, 5, 0) is False
    assert should_ask(0.55, 100, 1) is False
    assert should_ask(0.55, 1, 2) is False
    assert should_ask(0.55, 1, 3) is True
    assert should_ask(0.55, 1, 6) is True
    assert should_ask(0.55, 1, 6, True) is False
    assert should_ask(0.60, 6, 0, False, 2) is True
    assert should_ask(0.60, 3, 0, False, 2) is False
    assert played_rate([{'hit': True, 'skip': False}] * 10 + [{'hit': False, 'skip': False}] * 15, 40) == 10 / 25
    assert played_rate([{'hit': True, 'skip': False}] * 5, 40) is None


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
