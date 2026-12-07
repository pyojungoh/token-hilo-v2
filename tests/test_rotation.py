"""실행: python -m pytest tests  (또는 python tests/test_rotation.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.rotation import episodes, rotation  # noqa: E402

C = {'R': 'RED', 'B': 'BLACK'}


def flow(s):
    return [(i, C[x]) for i, x in enumerate(s)]


def test_episodes():
    eps = episodes([1, 1, 1, 1, 2, 1, 5])
    assert [(e['kind'], e['size'], e['phase']) for e in eps] == [
        ('P', 4, 'P_long'), ('L', 2, 'L_short'), ('P', 1, 'P_short'), ('L', 5, 'L_long')]


def test_after_long_pong_comes_long_line():
    # 반복: 긴 퐁당(RBRB) 뒤 긴 줄(RRRRR)... 지금 긴 퐁당 뒤 줄 2개째 → 이어짐
    block = 'RBRB' + 'BBBBB'
    s = block * 5 + 'RBRB' + 'BB'
    r = rotation(flow(s))
    assert r['case'] == 'line' and r['pick'] == 'same'


def test_pong_continues_when_history_says_so():
    # 짧은 줄 뒤에는 늘 긴 퐁당(5개) → 지금 퐁당 3개째 → 계속 바뀜
    block = 'RR' + 'BRBRB' + 'BB'
    s = block * 5 + 'RR' + 'BRB'
    r = rotation(flow(s))
    assert r['case'] == 'pong' and r['pick'] == 'flip'


def test_recent_latest_first():
    r = rotation(flow('RRBRBRBBBBR'))
    assert r['recent'][0]['phase'] == 'L_long'


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
