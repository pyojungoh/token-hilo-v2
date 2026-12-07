"""실행: python tests/test_jobs.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.orchestra.jobs import choose, from_context  # noqa: E402
from services.prediction.orchestra import weak_roster  # noqa: E402
from services.prediction.tracker import PredictionTracker  # noqa: E402


def _ctx(**kw):
    base = {'skip': False, 'rate': 0.6, 'since': 1, 'streak': 0, 'weak': []}
    base.update(kw)
    return base


def test_plain_round_is_play():
    assert choose(False, False, [], {}, False)['name'] == '연주'
    assert from_context(_ctx(), {}, False)['name'] == '연주'


def test_skip_when_nothing_else_is_due():
    assert from_context(_ctx(skip=True), {}, False)['name'] == '쉼'


def test_recast_on_four_streak_or_low_rate():
    assert from_context(_ctx(streak=4, skip=True), {}, True)['name'] == '자리재배치'
    assert from_context(_ctx(streak=6), {}, False)['name'] == '자리재배치'
    assert from_context(_ctx(streak=6, streak_asked=True), {}, False)['name'] == '연주'
    assert from_context(_ctx(rate=0.60, since=6, bursts=2), {}, False)['name'] == '자리재배치'
    assert from_context(_ctx(rate=0.60, since=3, bursts=2), {}, False)['name'] == '연주'
    assert from_context(_ctx(rate=0.40, since=30), {}, False)['name'] == '자리재배치'
    assert from_context(_ctx(rate=0.40, since=5), {}, False)['name'] == '연주'


def test_repeating_picture_asks_research_when_ready():
    regime = {'name': '규칙', 'why': '그림 3-2-2-2 이 앞서 2번'}
    assert from_context(_ctx(regime=regime), {}, True)['name'] == '연구'
    assert '3-2-2-2' in from_context(_ctx(regime=regime), {}, True)['why']
    assert from_context(_ctx(regime=regime), {}, False)['name'] == '연주'
    assert from_context(_ctx(regime=regime, streak=4), {}, True)['name'] == '자리재배치'


def test_research_on_weak_seat_or_retirement_only_when_ready():
    weak = [{'title': '색 줄', 'name': 'color_run', 'rate': 0.40}]
    assert from_context(_ctx(weak=weak), {}, True)['name'] == '연구'
    assert from_context(_ctx(weak=weak), {}, False)['name'] == '연주'
    assert from_context(_ctx(), {'r1': '실전 4/20 (20%) — 기준 미달'}, True)['name'] == '연구'
    assert from_context(_ctx(), {'r1': '실전 퇴출'}, False)['name'] == '연주'
    assert from_context(_ctx(streak=4), {'r1': '실전 퇴출'}, True)['name'] == '자리재배치'


def test_loss_then_win_three_times_seeks_a_method():
    job = from_context(_ctx(cycles=3), {}, False)
    assert job['name'] == '자리재배치'
    assert '3번' in job['why']
    assert from_context(_ctx(cycles=2), {}, False)['name'] == '연주'


def test_busy_research_keeps_the_command():
    job = choose(False, False, [], {}, False, busy=True, brief='색 줄 color_run 최근 40%')
    assert job['name'] == '연구' and 'color_run' in job['why']


def test_span_counts_only_orchestra_and_blame_is_the_seat_that_voted_the_pick():
    t = PredictionTracker(store=type('S', (), {'load': lambda self: {}, 'save': lambda self, rows: None})())
    t._records = {
        1: {'hit': False, 'skip': False, 'method': 'ride', 'pick': 'RED'},
        2: {'hit': True, 'skip': False, 'method': 'orchestra', 'pick': 'BLACK',
            'orchestra': {'seats': [{'name': 'color_run', 'color': 'BLACK'}, {'name': 'match_run', 'color': 'RED'}]}},
        3: {'hit': False, 'skip': True, 'method': 'orchestra', 'pick': 'BLACK'},
    }
    assert t.played_span(0, 10) == (1, 2)
    assert t.played_span(0, 10, 'orchestra') == (1, 1)
    assert t.blame_names(2, 'BLACK') == ['color_run']
    assert t.blame_names(1, 'RED') == []


def test_weak_roster_names_the_cold_seat():
    past = [{'actual': 'RED', 'votes': {'color_run': 'BLACK'}} for _ in range(10)]
    weak = weak_roster(past, {'seats': {'color': 'color_run'}, 'gameID': 1})
    assert weak and weak[0]['seat'] == 'color' and weak[0]['name'] == 'color_run'
    assert weak[0]['rate'] < 0.45
    assert weak_roster(past, {'seats': {'color': 'not_an_analyzer'}}) == []


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
