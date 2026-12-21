"""[사용자 규칙] 꺾기 실패하면 줄 타기: 줄이 이어지는데 직전 판에 종합 픽이 줄을 꺾으려다(반대 색) 졌고
줄이 k장 이상이 되면, 그 줄이 끝날 때까지 종합 픽을 줄 색으로 바꿔 건다 (반대 색 픽만 바꿈, 쉼은 그대로).
정상·리시버 모두. 지난 흐름 기준 규칙일 뿐 예측이 아님."""
from services.prediction.line_guard import line_now

_st = {'color': None}


def step(acts, prev_pick, pick, k):
    """acts: 'R'/'B' 문자열, prev_pick: 직전 회차에 화면에 떴던 종합 픽, pick: 이번 종합 픽.
    → (새 픽, 줄 타는 중인가, 줄 길이, 줄 색)"""
    n, color = line_now(acts)
    if _st['color'] and color != _st['color']:
        _st['color'] = None            # 줄 끝남 → 원래대로
    if (not _st['color'] and color and n >= int(k)
            and prev_pick in ('RED', 'BLACK') and prev_pick != color):
        _st['color'] = color           # 꺾으려다 실패 → 이 줄은 탄다
    riding = bool(_st['color'])
    if riding and pick in ('RED', 'BLACK') and pick != _st['color']:
        return _st['color'], True, n, color
    return pick, riding, n, color


def reset():
    _st['color'] = None


# ---- [사용자 요청] 정상 분석기(오늘 조합 5개) 각각이 줄 타기 ----
# 각 조합이 지금 줄 안에서 한 번이라도 꺾으려다(반대 색) 졌고, 줄이 k장 이상이면
# 그 조합의 픽을 줄 끝날 때까지 줄 색으로. 값은 1(RED)/-1(BLACK)/0(쉼). 줄 안 판정은 원래 픽 기준.
def _ride_one(cols, acts, i, pick, k):
    if not pick or i <= 0:
        return pick
    color = acts[i - 1]
    if not color:
        return pick
    s = i - 1
    while s > 0 and acts[s - 1] == color:
        s -= 1
    n = i - s
    if n < int(k) or pick != -color:
        return pick
    for t in range(s + 1, i):
        if cols[t] == -color:
            return color
    return pick


def ride_series(cols, acts, k):
    """과거 판 전체에 적용 (OX판·사망 계산용)."""
    return [_ride_one(cols, acts, i, c, k) for i, c in enumerate(cols)]


def ride_now(cols, acts, pick, k):
    """다음 판 픽에 적용."""
    return _ride_one(list(cols) + [pick], list(acts) + [0], len(acts), pick, k)
