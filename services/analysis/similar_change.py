"""색이 막 바뀐 직후(왼쪽 첫 칸이 1)에 올릴지 멈출지.

과거 그림은 그대로 다시 나오지 않는다. 최근 15장이 비슷하면 그 다음을 따른다.
1~6번 카드가 7~15번보다 무겁다. 오늘이 어제보다, 같은 오전·오후가 다른 쪽보다,
5일 안이 10일보다 무겁다.
cards: 오래된 → 최신. at 이 없으면 마지막 카드 시각에서 회차 간격으로 추정."""
from datetime import datetime, timedelta, timezone

from config import (
    BALANCE_DECAY, BALANCE_PIVOT, DEFAULT_ROUND_SEC, KST_OFFSET_HOURS,
    RECENT_W_OLDER_DAY, RECENT_W_OTHER_HALF, RECENT_W_SAME_HALF, RECENT_W_TODAY, RECENT_W_YESTERDAY,
    SIMILAR_FAR_DAYS, SIMILAR_MARGIN, SIMILAR_MIN, SIMILAR_MIN_WEIGHT, SIMILAR_NEAR_DAYS,
    SIMILAR_W_FAR_DAYS, SIMILAR_W_NEAR_DAYS, SIMILAR_W_OLDER_DAYS,
)

KST = timezone(timedelta(hours=KST_OFFSET_HOURS))
KO = {'RED': '빨강', 'BLACK': '검정'}
_WINDOW = 15
_WEIGHTS = tuple(BALANCE_DECAY ** (age / max(1, BALANCE_PIVOT - 1)) for age in range(_WINDOW))
_WEIGHT_SUM = sum(_WEIGHTS)


def _other(color):
    return 'BLACK' if color == 'RED' else 'RED'


def _stamp(seq, now):
    last = seq[-1][0]
    out = []
    for gid, _color, at in seq:
        out.append(at if at else now - (last - gid) * DEFAULT_ROUND_SEC)
    return out


def _day_half(ts):
    dt = datetime.fromtimestamp(ts, KST)
    return dt.toordinal(), (1 if dt.hour >= 12 else 0)


def _day_weight(gap):
    if gap <= 0:
        return RECENT_W_TODAY
    if gap == 1:
        return RECENT_W_YESTERDAY
    return RECENT_W_OLDER_DAY * (0.5 ** ((gap - 1) / SIMILAR_NEAR_DAYS))


def _horizon(gap):
    if gap <= SIMILAR_NEAR_DAYS:
        return SIMILAR_W_NEAR_DAYS
    if gap <= SIMILAR_FAR_DAYS:
        return SIMILAR_W_FAR_DAYS
    return SIMILAR_W_OLDER_DAYS


def _time_weight(gap, same_half):
    half = RECENT_W_SAME_HALF if same_half else RECENT_W_OTHER_HALF
    return _day_weight(gap) * half * _horizon(gap)


def _pattern(colors, end):
    return [colors[end - age] for age in range(_WINDOW)]


def _similarity(current, past):
    matched = sum(w for w, a, b in zip(_WEIGHTS, current, past) if a == b)
    return matched / _WEIGHT_SUM


def judge(cards, now):
    """왼쪽 1칸일 때만 색을 낸다. 비슷함이 약하면 None."""
    seq = [(c['gameID'], c['color'], c.get('at')) for c in cards if c.get('color') in ('RED', 'BLACK')]
    if len(seq) < _WINDOW:
        return None
    colors = [color for _gid, color, _at in seq]
    lengths = [1]
    for i in range(1, len(colors)):
        lengths.append(lengths[-1] + 1 if colors[i] == colors[i - 1] else 1)
    if lengths[-1] != 1:
        return None
    times = _stamp(seq, now)
    now_day, now_half = _day_half(times[-1])
    current = _pattern(colors, len(colors) - 1)
    cont = stop = 0.0
    used = 0
    for s in range(14, len(colors) - 1):
        if lengths[s] != 1:
            continue
        sim = _similarity(current, _pattern(colors, s))
        if sim < SIMILAR_MIN:
            continue
        day, half = _day_half(times[s])
        weight = sim * _time_weight(max(0, now_day - day), half == now_half)
        if colors[s + 1] == colors[s]:
            cont += weight
        else:
            stop += weight
        used += 1
    total = cont + stop
    if used == 0 or total < SIMILAR_MIN_WEIGHT:
        return None
    share = cont / total
    new = colors[-1]
    if share >= SIMILAR_MARGIN:
        pick, side, shown = new, '올림', share
    elif share <= 1 - SIMILAR_MARGIN:
        pick, side, shown = _other(new), '멈춤', 1 - share
    else:
        return None
    why = (f"왼쪽 1칸 {KO[new]}. 비슷한 15장 {used}개. "
           f"1~6번을 7~15번보다, 오늘을 어제보다, 같은 오전·오후를, 5일을 10일보다 무겁게. "
           f"{side} {round(shown * 100)}% → {KO[pick]}")
    return {'pick': pick, 'why': why, 'n': used, 'share': round(share, 4)}
