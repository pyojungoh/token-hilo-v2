"""실행: python -m pytest tests  (또는 python tests/test_run_heights.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.run_heights import run_heights  # noqa: E402

B, R = 'BLACK', 'RED'


def _flow(lengths):
    """[2,3,1,...] → 색을 번갈아 가며 그 길이만큼 이어 붙인 흐름."""
    vals = []
    for i, n in enumerate(lengths):
        vals += [B if i % 2 == 0 else R] * n
    return list(enumerate(vals, start=1))


def test_trend_up():
    h = run_heights(_flow([2, 1, 3, 4, 1, 5, 1]))
    assert h['trend']['lengths'] == [2, 3, 4, 5]
    assert h['trend']['kind'] == 'up' and h['trend']['label'] == '4줄 연속 길어짐'


def test_trend_down_and_prev_line():
    h = run_heights(_flow([6, 4, 3, 2]))
    assert h['trend']['kind'] == 'down' and h['trend']['steps'] == 2   # 완료 줄 6,4,3 (2는 진행 중)
    assert h['current'] == {'value': R, 'length': 2, 'prev_line': 3}


def test_streaks():
    assert run_heights(_flow([1, 3, 2, 4]))['streak'] == {'line': 3, 'pong': 0}
    assert run_heights(_flow([3, 1, 1, 1]))['streak'] == {'line': 0, 'pong': 3}


def test_phase():
    assert run_heights(_flow([3, 2, 4, 1, 2, 1]))['phase']['kind'] == 'high'
    assert run_heights(_flow([1, 1, 2, 1, 1, 1]))['phase']['kind'] == 'low'


def test_heights_latest_first():
    h = run_heights(_flow([2, 1, 3]))
    assert [x['length'] for x in h['heights']] == [3, 1, 2]
    assert h['heights'][0]['open'] is True


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
