"""실행: python tests/test_flow_exit.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.flow_exit import read  # noqa: E402


def _cards(spec, start=1):
    out = []
    gid = start
    for color, n in spec:
        for _ in range(n):
            out.append({'gameID': gid, 'color': color})
            gid += 1
    return out


# 끝난 줄 13개. 바로 앞 6줄은 퐁당, 방금 끝난 줄이 최근 6줄을 긴 줄로 바꿈.
_SHIFT = [
    ('RED', 2), ('BLACK', 1), ('RED', 1), ('BLACK', 1), ('RED', 2), ('BLACK', 2),
    ('RED', 1), ('BLACK', 1), ('RED', 1), ('BLACK', 2), ('RED', 3), ('BLACK', 3), ('RED', 3),
]


def test_fresh_chop_to_line_rides_the_open_color():
    got = read(_cards(_SHIFT + [('BLACK', 1)]))
    assert got['pick'] == 'BLACK'
    assert '지금 빨강' not in got['why']
    assert '검정' in got['why']


def test_the_open_line_keeps_the_same_color():
    got = read(_cards(_SHIFT + [('BLACK', 2)]))
    assert got['pick'] == 'BLACK'


def test_without_the_flipping_run_it_stays_quiet():
    quiet = _SHIFT[:-1] + [('RED', 1), ('BLACK', 1)]
    got = read(_cards(quiet))
    assert got['pick'] is None


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
    print('ok')
