"""[사용자 요청 2026-12-23] 시간 대기: 지난 실제 채굴에서 꾸준히 나빴던 30분 칸은 채굴하지 않는다 (한국 시간).
- 아침 08:00~09:00 : 8시대 −154C · 그중 08:30~09:00 은 7일 중 6일 마이너스 (사용자 요청으로 한 시간 통째로)
- 낮   12:00~12:30 : 7일 −67C (성공 46%)
- 밤   23:30~00:00 : 7일 −61C (성공 44%)
각각 메뉴 > 규칙에서 따로 끌 수 있다. 끝나면 그대로 이어서 (부스트 단계도 그대로)."""
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
WINDOWS = (
    ('c_time_rest_am', '08:00~09:00', 8 * 60, 9 * 60),
    ('c_time_rest_noon', '12:00~12:30', 12 * 60, 12 * 60 + 30),
    ('c_time_rest_night', '23:30~00:00', 23 * 60 + 30, 24 * 60),
)


def now_window(on, now=None):
    """on(key) → bool. 지금이 켜진 시간 대기 칸이면 {'key','label','left_min'} 아니면 None."""
    t = now or datetime.now(KST)
    m = t.hour * 60 + t.minute
    for key, label, a, b in WINDOWS:
        if a <= m < b and on(key):
            return {'key': key, 'label': label, 'left_min': b - m}
    return None
