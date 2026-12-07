"""실행: python -m pytest tests  (또는 python tests/test_segments.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.segments import segments  # noqa: E402

B, R = 'BLACK', 'RED'


def _flow(values):
    return list(enumerate(values, start=1))


def _labels(values):
    return [s['label'] for s in segments(_flow(values))]


def test_line_pong_line():
    assert _labels([B, B, B, R, B, B, B]) == ['1줄', '1퐁당', '1줄']


def test_chunk_pong_chunk():
    segs = segments(_flow([R, R, B, B, R, B, R, R, B, B]))
    assert [s['label'] for s in segs] == ['2덩어리', '2퐁당', '2덩어리']
    assert segs[0]['lengths'] == [2, 2]
    assert segs[0]['values'] == [R, B]
    assert segs[1]['lengths'] == [1, 1]


def test_chunk_lengths_and_rounds():
    segs = segments(_flow([B, B, B, R, R, B]))
    assert segs[0]['label'] == '2덩어리'
    assert segs[0]['lengths'] == [3, 2]
    assert (segs[0]['start'], segs[0]['end']) == (1, 5)
    assert segs[1]['label'] == '1퐁당' and segs[1]['open'] is True


def test_works_on_jung_kkeok():
    assert _labels(['정', '정', '꺽', '꺽', '정', '꺽']) == ['2덩어리', '2퐁당']


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
