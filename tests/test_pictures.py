"""실행: python -m pytest tests  (또는 python tests/test_pictures.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.pictures import detail, library, predict  # noqa: E402

COL = {'B': 'BLACK', 'R': 'RED'}


def _flow(s):
    return [(i, COL[c]) for i, c in enumerate(s)]


def test_repeated_picture_mirror_counts():
    # 블블레 반복 → 지금 블블 2개째 다음은 꺾임. 색을 뒤집은 레레블 반복도 같은 판단
    p = predict(_flow('BBR' * 4 + 'BB'), 5, 2, 3, 3, 0.75)
    assert p['pick'] == 'flip', p['why']
    assert p['match']['stop'] > p['match']['longer']
    q = predict(_flow('RRB' * 4 + 'RR'), 5, 2, 3, 3, 0.75)
    assert q['pick'] == 'flip' and q['match']['text'] == p['match']['text']


def test_similar_long_lines_grouped():
    # 3개·4개 줄을 '3+'로 같게 봄
    s = 'BBRRRBB' + 'R' + 'BBRRRRBB' + 'R' + 'BBRRRBB' + 'R' + 'BBRRR'
    p = predict(_flow(s), 4, 4, 3, 2, 0.6)
    assert p['match'] and '3+' in p['match']['text']


def test_no_repeat_abstains():
    p = predict(_flow('BRBBRRRBBBBR'), 5, 3, 3, 3, 0.75)
    assert p['pick'] is None


def test_library_and_detail():
    f = _flow('BBR' * 6 + 'B')
    lib = library(f, 2, 3, 5)
    assert lib and lib[0]['count'] >= 2 and lib[0]['draw']
    d = detail(f, 5, 2, 3, 3, 0.75, 4)
    assert d['now'] and d['current']['length'] == 1


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
