"""줄 흐름.
- 긴 줄이 이어지는 판이면 진행 중인 줄을 따라간다.
- 장줄 직후는 과거를 본다. 예전에 장줄 다음이 짧은 줄이었으면 그 길이까지만 따라가고 꺾는다.
퐁당 구간은 그대로 둔다."""
from config import BALANCE_DECAY, RIDE_AFTER, RIDE_LONG, RIDE_MIN_RUN, RIDE_NEED, RIDE_RECENT
from services.prediction.context import opposite

KO = {'RED': '빨강', 'BLACK': '검정'}


def pouring(shape):
    """최근 줄(1장짜리는 빼고) 가운데 긴 줄이 충분하면 쏟아지는 판.
    사이에 한 장씩 끼어도 긴 줄이 이어지면 쏟아지는 것으로 본다."""
    if not shape:
        return False
    lines = [n for n in (shape.get('prev_runs') or []) if isinstance(n, int) and n >= 2][:RIDE_RECENT]
    return sum(1 for n in lines if n >= RIDE_LONG) >= RIDE_NEED


def _after_long(prev):
    """장줄 다음에 온 줄 길이. 가까운 장줄일수록 크게. → (보통 길이, 개수) 또는 (None, 0)."""
    num = den = 0.0
    n = 0
    for i in range(1, len(prev)):
        if not isinstance(prev[i], int) or prev[i] < RIDE_AFTER:
            continue
        follower = prev[i - 1]
        if not isinstance(follower, int):
            continue
        weight = BALANCE_DECAY ** (i / 4)
        num += follower * weight
        den += weight
        n += 1
    if not den:
        return None, 0
    return num / den, n


def ride_pick(shape, last_color, pick):
    """흐름에 맞춘 색. 지금 픽과 같으면 None."""
    if not shape or last_color not in ('RED', 'BLACK') or pick not in ('RED', 'BLACK'):
        return None
    prev = [n for n in (shape.get('prev_runs') or []) if isinstance(n, int)]
    run = shape.get('cur_run') or 0
    if prev and prev[0] >= RIDE_AFTER:
        typical, n = _after_long(prev)
        if typical is not None and n >= RIDE_NEED:
            want = opposite(last_color) if run >= max(1, round(typical)) else last_color
            if want == pick:
                return None
            word = '짧은 줄로 꺾임' if want != last_color else '그 길이까지 따라감'
            return {
                'pick': want,
                'reason': (f'장줄 다음 줄은 가까운 과거 {n}번 기준 보통 {typical:.1f}장. '
                           f'지금 {KO[last_color]} {run}장째라 {word}'),
            }
    if not pouring(shape) or run < RIDE_MIN_RUN or pick == last_color:
        return None
    lines = [n for n in prev if n >= 2][:RIDE_RECENT]
    longs = sum(1 for n in lines if n >= RIDE_LONG)
    return {
        'pick': last_color,
        'reason': (f'최근 줄 {len(lines)}개 중 긴 줄 {longs}개. '
                   f'{KO[last_color]} {run}장째라 줄을 꺾지 않고 따라감'),
    }
