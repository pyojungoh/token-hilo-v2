"""실행: python tests/test_supervisor.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.supervisor import choose, consensus  # noqa: E402


def _past(n, vote='RED', actual='RED'):
    return [{'actual': actual, 'votes': {'good': vote, 'bad': 'BLACK' if vote == 'RED' else 'RED'},
             'hit': vote == actual} for _ in range(n)]


def _rec(streak, final='BLACK'):
    return {'sim': False, 'lose_streak': streak, 'final': {'pick': final, 'method': 'adaptive_rev'},
            'votes': [{'name': 'good', 'color': 'RED'}, {'name': 'bad', 'color': 'BLACK'},
                      {'name': 'quiet', 'color': None}]}


def test_consensus_tie_is_empty():
    votes = [{'name': 'a', 'color': 'RED'}, {'name': 'b', 'color': 'BLACK'}]
    assert consensus(['a', 'b'], votes) is None
    assert consensus(['a'], votes) == 'RED'


def test_two_loss_switches_to_hot_analyzers():
    sup = choose(_rec(2), _past(10), ['good', 'bad', 'quiet'])
    assert sup['changed'] is True and sup['pick'] == 'RED' and sup['analyzers'] == ['good']
    assert sup['source'] == 'live'


def test_one_loss_does_not_supervise():
    assert choose(_rec(1), _past(10), ['good', 'bad']) is None


def test_same_color_keeps_switcher():
    sup = choose(_rec(2, final='RED'), _past(10), ['good', 'bad'])
    assert sup['changed'] is False and sup['pick'] == 'RED'


def test_ai_names_override_the_table():
    sup = choose(_rec(2, final='RED'), _past(10), ['good', 'bad'], ai_names=['bad'])
    assert sup['source'] == 'ai' and sup['pick'] == 'BLACK' and sup['changed'] is True


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
