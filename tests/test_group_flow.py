"""실행: python -m pytest tests  (또는 python tests/test_group_flow.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.group_flow import group_predict  # noqa: E402


def _flow(lengths):
    vals = []
    for i, n in enumerate(lengths):
        vals += ['B' if i % 2 == 0 else 'R'] * n
    return list(enumerate(vals, start=1))


def test_keeps_making_chunks_after_pong():
    # 퐁당 뒤 계속 덩어리(줄 2개) → 지금 줄 1개 끝나고 1개째 → 덩어리 될 것 → 같은 색
    lengths = [1] + [2, 3, 1] * 4 + [2, 1]
    a = group_predict(_flow(lengths), 3)
    assert a['current']['decision'] is True and a['current']['lines'] == 1
    assert a['streak'] == {'kind': '덩어리', 'same': 4, 'alternating': 0}
    assert a['pick'] == 'same'


def test_chunk_line_alternating():
    # 덩어리 줄 덩어리 줄 … 마지막 묶음이 덩어리 → 지금 묶음은 줄로 끝날 차례 → 줄 1개 뒤 퐁당 → 바뀜
    lengths = [1] + [2, 2, 1, 3, 1] * 4 + [2, 2, 1, 3, 1]
    a = group_predict(_flow(lengths), 3)
    assert a['streak']['alternating'] >= 3
    assert a['outlook']['line'] > a['outlook']['chunk']
    assert a['pick'] == 'flip'


def test_abstain_when_not_decision_point():
    a = group_predict(_flow([1, 2, 2, 1, 2, 3]), 1)     # 줄 진행 중
    assert a['pick'] is None and a['current']['decision'] is False


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
