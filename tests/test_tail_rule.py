"""실행: python tests/test_tail_rule.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.tail_rule import judge  # noqa: E402


def _episode(start, outcome):
    cols = 'RR' + 'B' * 13 + ('BB' if outcome else '')
    return [{'gameID': start + i, 'color': 'BLACK' if ch == 'B' else 'RED'} for i, ch in enumerate(cols)]


def test_same_tail_color_repeats_as_kkeok_kkeok():
    seq = []
    for k in range(6):
        seq += _episode(1000 + k * 40, True)
    seq += _episode(1000 + 6 * 40, False)
    got = judge(seq)
    assert got['pair'] == '꺽꺽' and got['pick'] == 'BLACK'
    assert '15장 끝 같은색 2장' in got['reason']


def test_no_rule_without_a_two_or_three_tail():
    cols = 'R' * 30
    cards = [{'gameID': i + 1, 'color': 'RED'} for i, _ in enumerate(cols)]
    assert judge(cards) is None


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
