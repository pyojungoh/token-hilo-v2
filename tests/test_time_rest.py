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


def test_after_martin():
    from services.prediction.time_rest import check
    on = lambda k: True
    w, wait = check(on, lambda: True, at(12, 5))
    assert w is None and wait['label'] == '12:00~12:30'      # 부스트 중이면 미룸
    w, wait = check(on, lambda: False, at(12, 5))
    assert w['label'] == '12:00~12:30' and wait is None      # 부스트 끝나면 쉼
    off = lambda k: k != 'c_time_rest_after_martin'
    w, wait = check(off, lambda: True, at(12, 5))
    assert w is not None and wait is None                    # 옵션 끄면 예전처럼 바로 쉼
    assert check(on, lambda: True, at(13, 0)) == (None, None)


def test_evening_window():
    # [2026-12-28 사용자] 저녁 18:00~19:00 쉼
    from datetime import datetime
    on = lambda k: True
    w = now_window(on, datetime(2026, 12, 28, 18, 12, tzinfo=KST))
    assert w and w['key'] == 'c_time_rest_eve' and w['left_min'] == 48
    assert now_window(on, datetime(2026, 12, 28, 19, 0, tzinfo=KST)) is None
    assert now_window(lambda k: k != 'c_time_rest_eve', datetime(2026, 12, 28, 18, 30, tzinfo=KST)) is None
