"""실행: python tests/test_ride.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.ride import pouring, ride_pick  # noqa: E402


def _shape(runs, cur=3):
    return {'prev_runs': runs, 'cur_run': cur}


def test_pours_when_recent_lines_are_long():
    assert pouring(_shape([5, 4, 1, 6, 2, 3])) is True
    assert pouring(_shape([1, 1, 2, 1, 2, 1])) is False


def test_follows_the_open_line_instead_of_fading():
    ridden = ride_pick(_shape([5, 4, 6, 1, 2, 3], cur=4), 'RED', 'BLACK')
    assert ridden['pick'] == 'RED' and '따라감' in ridden['reason']


def test_leaves_a_pick_that_already_follows():
    assert ride_pick(_shape([5, 4, 6]), 'RED', 'RED') is None


def test_after_long_line_breaks_when_past_went_short():
    # 바로 앞이 장줄(6)이고, 예전 장줄 다음은 1·2장뿐이었다. 지금 2장째면 더 잇지 않는다.
    ridden = ride_pick(_shape([6, 2, 8, 1, 7], cur=2), 'RED', 'RED')
    assert ridden['pick'] == 'BLACK' and '짧은 줄' in ridden['reason']


def test_does_not_ride_a_pong_stretch():
    assert ride_pick(_shape([1, 2, 1, 1, 2, 1], cur=4), 'RED', 'BLACK') is None


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
