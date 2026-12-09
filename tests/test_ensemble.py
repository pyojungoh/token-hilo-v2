"""실행: python -m pytest tests  (또는 python tests/test_ensemble.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.confidence import calibrate  # noqa: E402
from services.prediction.ensemble import analyzer_rates, combine  # noqa: E402
from services.prediction.situation import state_of  # noqa: E402


def _past(n, state='pong'):
    """a 는 늘 맞고, b 는 늘 틀리고, c 는 반반."""
    out = []
    for i in range(n):
        actual = 'RED' if i % 2 else 'BLACK'
        wrong = 'BLACK' if actual == 'RED' else 'RED'
        out.append({'state': state, 'actual': actual,
                    'votes': {'a': actual, 'b': wrong, 'c': actual if i % 4 < 2 else wrong}})
    return out


def test_uses_only_favorable_analyzers(monkeypatch):
    import services.prediction.ensemble as ens
    monkeypatch.setattr(ens, 'ENS_INVERT', 1)
    votes = [{'name': 'a', 'color': 'RED'}, {'name': 'b', 'color': 'BLACK'}, {'name': 'c', 'color': 'BLACK'}]
    r = combine(votes, 'pong', _past(40), 'BLACK')
    assert r['pick'] == 'RED'                     # 다수결이면 블랙이지만 유리한 a + 뒤집은 b 사용, 반반인 c 제외
    assert [(u['name'], u['color'], u['inverted']) for u in r['used']] == [('a', 'RED', False), ('b', 'RED', True)]
    assert r['prob'] > 0.62


def test_grade_by_score_rank():
    # 과거 점수 0.50~0.99 (100개) → 상위 10% 이내면 강, 35% 이내면 중
    past = [{'actual': 'RED', 'methods': {'adaptive': 'RED' if i % 2 else 'BLACK'}, 'adaptive_prob': 0.5 + i * 0.005}
            for i in range(100)]
    assert calibrate(0.97, past)['grade'] == '강'
    assert calibrate(0.85, past)['grade'] == '중'
    assert calibrate(0.70, past)['grade'] == '약'
    r = calibrate(0.97, past)
    assert r['score_top'] <= 0.1 and r['grade_n'] == 60 and 0.4 < r['grade_rate'] < 0.6
    assert calibrate(0.97, past[:10])['grade'] == '약'          # 비교할 점수 부족
    assert calibrate(0.97, past, fallback=True)['grade'] == '약'


def test_state_specific_rate():
    # a 는 퐁당에서만 잘 맞고 줄 2개째에서는 틀림
    past = _past(40, 'pong') + [dict(x, votes={'a': x['votes']['b']}, state='line_2') for x in _past(40)]
    rates = analyzer_rates(past, 'line_2', ['a'])
    assert rates['a']['p_state'] < 0.3
    assert analyzer_rates(past, 'pong', ['a'])['a']['p_state'] > 0.6


def test_fallback_when_nothing_favorable():
    r = combine([{'name': 'c', 'color': 'RED'}], 'pong', _past(40), 'BLACK')
    assert r['fallback'] is True and r['pick'] == 'BLACK'


def test_state_of():
    flow = lambda s: list(enumerate(s))   # noqa: E731
    assert state_of(flow('RBR')) == 'pong'
    assert state_of(flow('RRB')) == 'line_end'
    assert state_of(flow('RBB')) == 'line_2'
    assert state_of(flow('BRRR')) == 'line_3p'


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
