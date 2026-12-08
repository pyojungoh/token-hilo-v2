"""실행: python -m pytest tests  (또는 python tests/test_bet_record.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.bet_record import bet_record  # noqa: E402


def _r(gid, pick, actual, skip=False):
    if actual == 'JOKER':
        hit = False
    else:
        hit = pick == actual
    return {'gameID': gid, 'pick': pick, 'actual': actual, 'hit': hit, 'skip': skip}


def test_skip_excluded_from_stats_but_on_board():
    recs = [_r(1, 'RED', 'RED'), _r(2, 'RED', 'BLACK', skip=True), _r(3, 'RED', 'JOKER'),
            _r(4, 'BLACK', 'JOKER', skip=True), _r(5, 'BLACK', 'RED')]
    b = bet_record(recs, 50)
    assert (b['total'], b['wins'], b['losses'], b['jokers']) == (3, 1, 2, 1)
    assert b['current'] == {'kind': 'lose', 'length': 2}
    # 칸: 왼쪽=최신, 쉼 포함
    assert b['board_total'] == 5
    assert b['board_skips'] == 2
    assert [m['mark'] for m in b['marks']] == ['L', 'J', 'J', 'L', 'W']
    assert [m['skip'] for m in b['marks']] == [False, True, False, True, False]


def test_last_n_only():
    recs = [_r(i, 'RED', 'RED' if i % 2 else 'BLACK') for i in range(1, 61)]
    b = bet_record(recs, 50)
    assert b['total'] == 50 and b['wins'] == 25 and b['marks'][0]['mark'] == 'L'


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
