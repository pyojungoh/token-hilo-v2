"""실행: python -m pytest tests  (또는 python tests/test_post_pong.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.post_pong import post_pong, post_pong_symbols  # noqa: E402


def _flow(lengths):
    """[1,1,2,...] → 색을 번갈아 가며 그 길이만큼 이어 붙인 흐름."""
    vals = []
    for i, n in enumerate(lengths):
        vals += ['B' if i % 2 == 0 else 'R'] * n
    return list(enumerate(vals, start=1))


def test_break_at_two_history():
    # 퐁당 뒤 줄이 계속 2개에서 꺾임: (1,1,2) 반복, 지금 퐁당 2개 뒤 줄 2개째
    a = post_pong(_flow([1, 1, 2, 1, 1, 2, 1, 1, 2, 1, 1, 2]), 3)
    assert a['dist'] == {'2': 3, '3': 0, '4+': 0} and a['break2_ratio'] == 1.0
    assert a['current']['kind'] == 'post_pong_line' and a['current']['line'] == 2
    assert a['pick'] == 'flip'                          # 2개에서 꺾인다 → 바뀜
    assert a['recent_repeat'] == 3


def test_makes_line_history():
    a = post_pong(_flow([1, 3, 1, 4, 1, 3, 1, 2]), 3)
    assert a['pick'] == 'same'                          # 퐁당 뒤 줄이 3개 이상 → 2개째에서 이어짐


def test_in_pong_decision():
    # 과거 퐁당은 늘 2개에서 줄로 넘어감 → 지금 퐁당 2개 뒤 1개째면 줄이 될 것(같은 색)
    a = post_pong(_flow([3, 1, 1, 2, 1, 1, 3, 1, 1, 2, 1, 1, 1]), 3)
    assert a['current']['kind'] == 'in_pong' and a['current']['pong'] == 2
    assert a['pick'] == 'same'


def test_other_state_abstains():
    assert post_pong(_flow([1, 2, 3, 1]), 1)['pick'] is None       # 줄 뒤 1개째


def test_symbols():
    assert [s for _, s in post_pong_symbols(_flow([1, 2, 1, 1, 3, 2, 1]))] == ['2', '3+']


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
