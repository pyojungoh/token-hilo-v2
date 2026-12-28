"""[사용자 요청 2026-12-23] 시간 대기: 지난 실제 채굴에서 꾸준히 나빴던 30분 칸은 채굴하지 않는다 (한국 시간).
- 아침 08:00~09:00 : 8시대 −154C · 그중 08:30~09:00 은 7일 중 6일 마이너스 (사용자 요청으로 한 시간 통째로)
- 낮   12:00~12:30 : 7일 −67C (성공 46%)
- 밤   23:30~00:00 : 7일 −61C (성공 44%)
각각 메뉴 > 규칙에서 따로 끌 수 있다. 끝나면 그대로 이어서 (부스트 단계도 그대로).
[사용자 요청 2026-12-24] '시간 쉼은 부스트 끝난 뒤'(c_time_rest_after_martin)가 켜져 있으면
쉬는 시간이 돼도 부스트 중(마틴 단계 1 이상)이면 그 부스트가 끝날 때까지는 쉬지 않는다."""
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
WINDOWS = (
    ('c_time_rest_am', '08:00~09:00', 8 * 60, 9 * 60),
    ('c_time_rest_noon', '12:00~12:30', 12 * 60, 12 * 60 + 30),
    ('c_time_rest_eve', '18:00~19:00', 18 * 60, 19 * 60),   # [사용자 요청 2026-12-28] 18시대: 12일 −265.9C · 다운 4번 중 2번 · 플러스 5/12일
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


def check(on, busy, now=None):
    """시간 쉼 판단. busy() → 지금 부스트 중인가(bool).
    → (쉼 정보 또는 None, 부스트 끝나길 기다리는 칸 정보 또는 None)"""
    w = now_window(on, now)
    if not w:
        return None, None
    if on('c_time_rest_after_martin'):
        try:
            if busy():
                return None, w
        except Exception:
            pass
    return w, None
