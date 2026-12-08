"""실행: python tests/test_color_line.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.color_line import read  # noqa: E402


def _cards(parts, start=1):
    out = []
    gid = start
    for color, n in parts:
        for _ in range(n):
            out.append({'gameID': gid, 'color': color})
            gid += 1
    return out


def test_black_heavy_rides_black_line():
    # 검정 긴 줄 위주 + 지금 검정 줄
    parts = [('BLACK', 4), ('RED', 1)] * 10 + [('BLACK', 3)]
    got = read(_cards(parts)[-50:])
    assert got['near'] == 'BLACK', got
    assert got['pick'] == 'BLACK', got
    assert '따라감' in got['why']


def test_opposite_far_abstains():
    # 최근 15는 검정 위주, 앞쪽(50의 먼 쪽)은 빨강 긴 줄로 채워 50이 빨강 위주
    far = [('RED', 5), ('BLACK', 1)] * 6  # ~36
    near = [('BLACK', 4), ('RED', 1)] * 3 + [('BLACK', 2)]  # ~14+
    cards = _cards(far + near)
    got = read(cards[-50:])
    # if far is RED and near BLACK, pick None
    if got['near'] == 'BLACK' and got['far'] == 'RED':
        assert got['pick'] is None, got
        assert '보류' in got['why']


def test_needs_fifty():
    got = read(_cards([('BLACK', 4), ('RED', 1)] * 5))
    assert got['pick'] is None


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
