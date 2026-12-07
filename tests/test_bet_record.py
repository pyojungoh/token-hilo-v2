"""실행: python -m pytest tests  (또는 python tests/test_bet_record.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.bet_record import bet_record  # noqa: E402


def _r(gid, pick, actual, skip=False):
    hit = None if actual == 'JOKER' else pick == actual
    return {'gameID': gid, 'pick': pick, 'actual': actual, 'hit': hit, 'skip': skip}


def test_skip_excluded_joker_is_loss():
    recs = [_r(1, 'RED', 'RED'), _r(2, 'RED', 'BLACK', skip=True), _r(3, 'RED', 'JOKER'),
            _r(4, 'BLACK', 'JOKER', skip=True), _r(5, 'BLACK', 'RED')]
    b = bet_record(recs, 50)
    assert (b['total'], b['wins'], b['losses'], b['jokers']) == (3, 1, 2, 1)
    assert b['marks'] == ['L', 'J', 'W']
    assert b['current'] == {'kind': 'lose', 'length': 2}


def test_last_n_only():
    recs = [_r(i, 'RED', 'RED' if i % 2 else 'BLACK') for i in range(1, 61)]
    b = bet_record(recs, 50)
    assert b['total'] == 50 and b['wins'] == 25 and b['marks'][0] == 'L'


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
