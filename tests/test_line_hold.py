"""실행: python tests/test_line_hold.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.line_hold import read  # noqa: E402


def _cards(spec, start=1):
    out = []
    gid = start
    for color, n in spec:
        for _ in range(n):
            out.append({'gameID': gid, 'color': color})
            gid += 1
    return out


# 끝난 줄이 줄 위주(2+)이고 지금 줄이 3장째
_LINEY = [
    ('RED', 2), ('BLACK', 3), ('RED', 2), ('BLACK', 4), ('RED', 3),
]


def test_line_day_holds_open_run():
    got = read(_cards(_LINEY + [('BLACK', 3)]))
    assert got['pick'] == 'BLACK'
    assert '따라감' in got['why']
    assert '줄' in got['why'] and '퐁당' in got['why']
    assert got['line_n'] >= 3


def test_short_open_run_stays_quiet():
    got = read(_cards(_LINEY + [('BLACK', 2)]))
    assert got['pick'] is None
    assert got['line_n'] + got['pong_n'] >= 1


def test_chop_day_stays_quiet():
    chop = [('RED', 1), ('BLACK', 1), ('RED', 1), ('BLACK', 1), ('RED', 1), ('BLACK', 1)]
    got = read(_cards(chop + [('RED', 3)]))
    assert got['pick'] is None
    assert got['pong_n'] >= got['line_n']


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
    print('ok')
