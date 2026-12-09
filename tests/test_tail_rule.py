"""실행: python tests/test_tail_rule.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.tail_rule import judge  # noqa: E402


def _episode(start, outcome):
    cols = 'RR' + 'B' * 13 + ('BB' if outcome else '')
    return [{'gameID': start + i, 'color': 'BLACK' if ch == 'B' else 'RED'} for i, ch in enumerate(cols)]


def test_same_tail_color_repeats_as_kkeok_kkeok():
    import services.prediction.tail_rule as tr
    old_n, old_s = tr.TAIL_MIN_N, tr.TAIL_SHARE
    tr.TAIL_MIN_N, tr.TAIL_SHARE = 4, 0.54
    try:
        seq = []
        for k in range(6):
            seq += _episode(1000 + k * 40, True)
        seq += _episode(1000 + 6 * 40, False)
        got = judge(seq)
        assert got['pair'] == '꺽꺽' and got['pick'] == 'BLACK'
        assert '15장 끝 같은색 2장' in got['reason']
    finally:
        tr.TAIL_MIN_N, tr.TAIL_SHARE = old_n, old_s


def test_no_rule_without_a_two_or_three_tail():
    cols = 'R' * 30
    cards = [{'gameID': i + 1, 'color': 'RED'} for i, _ in enumerate(cols)]
    got = judge(cards)
    assert got is None or got.get('pick') is None


def test_long_tail_keeps_break_data_without_pick():
    # 긴 줄이 여러 번 끊긴 뒤, 15장 전체가 한 색이 되게 해서 끝 긴 줄 기록을 남긴다.
    seq = []
    gid = 1
    for _ in range(6):
        for color, n in (('RED', 5), ('BLACK', 5)):
            for _ in range(n):
                seq.append({'gameID': gid, 'color': color})
                gid += 1
    for _ in range(15):
        seq.append({'gameID': gid, 'color': 'RED'})
        gid += 1
    got = judge(seq)
    assert got is not None
    assert got.get('pick') is None
    assert got.get('long') and got['long']['tail'] >= 4
    assert '끊김' in (got.get('reason') or got['long']['why'])


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
