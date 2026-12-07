"""실행: python -m pytest tests  (또는 python tests/test_shapes.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.shapes import shape_predict, split_shapes  # noqa: E402


def _flow(lengths):
    vals = []
    for i, n in enumerate(lengths):
        vals += ['B' if i % 2 == 0 else 'R'] * n
    return list(enumerate(vals, start=1))


def test_user_example_shape():
    # 블블레레레블블레레 (왼쪽 최신) = 오래된 순 레2 블2 레3 블2, 앞뒤 퐁당
    closed, heights, cur, _ = split_shapes(_flow([1, 2, 2, 3, 2, 1, 1]))
    assert [c['heights'] for c in closed] == [[2, 2, 3, 2]]
    assert heights == [] and cur['length'] == 1


def test_predict_same_shape_repeats():
    # 모양 [2,2,3,2] 가 3번 반복, 지금 [2,2] 다음 줄 2개째 → 과거엔 3개까지 갔다 → 이어짐
    lengths = [1] + [2, 2, 3, 2, 1] * 3 + [2, 2, 2]
    a = shape_predict(_flow(lengths), 3)
    assert a['current']['heights'] == [2, 2] and a['current']['length'] == 2
    assert a['match']['mode'] == 'prefix' and a['pick'] == 'same'
    assert a['match']['final_shapes'][0] == {'heights': [2, 2, 3, 2], 'count': 3}
    # 3개째가 되면 → 과거엔 3에서 꺾임
    b = shape_predict(_flow(lengths[:-1] + [3]), 3)
    assert b['pick'] == 'flip'


def test_reset_at_pong():
    # 모양이 끝나면(다음이 1개) X=1 → 마지막 줄 다음 1개째 = 퐁당 리셋 예상 → 바뀜
    lengths = [1] + [2, 3, 1] * 4 + [2, 3, 1]
    a = shape_predict(_flow(lengths), 3)
    assert a['current']['in_shape'] is True and a['current']['heights'] == [2, 3]
    assert a['pick'] == 'flip'                        # 과거 [2,3] 다음은 늘 퐁당
    assert {d['key']: d['count'] for d in a['match']['next_dist']} == {'퐁당': 4}


def test_suffix_fallback():
    # 처음부터 같은 모양은 없지만 최근 줄 높이 [3] 뒤에는 늘 2개에서 꺾임
    lengths = [1, 3, 2, 1, 2, 3, 2, 1, 3, 2, 1, 4, 3, 2]
    a = shape_predict(_flow(lengths), 3)
    assert a['match']['mode'] == 'suffix' and a['match']['key'] == [3]
    assert a['pick'] == 'flip'


def test_pong_is_outside_shape():
    assert shape_predict(_flow([2, 3, 1, 1, 1]), 1)['pick'] is None


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
