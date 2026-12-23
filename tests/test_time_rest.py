"""[사용자 요청 2026-12-23] 시간 쉼 30분 칸."""
from datetime import datetime
from services.prediction.time_rest import KST, now_window

ON = lambda k: True


def at(h, m):
    return datetime(2026, 12, 23, h, m, tzinfo=KST)


def test_windows():
    assert now_window(ON, at(8, 0))['label'] == '08:00~09:00'
    assert now_window(ON, at(8, 59))['left_min'] == 1
    assert now_window(ON, at(9, 0)) is None
    assert now_window(ON, at(7, 59)) is None
    assert now_window(ON, at(12, 15))['label'] == '12:00~12:30'
    assert now_window(ON, at(23, 45))['left_min'] == 15
    assert now_window(ON, at(0, 0)) is None


def test_each_can_be_off():
    off_noon = lambda k: k != 'c_time_rest_noon'
    assert now_window(off_noon, at(12, 10)) is None
    assert now_window(off_noon, at(23, 40)) is not None
