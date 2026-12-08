"""최근 퐁당이 짧게만 가다가, 지금 열린 퐁당이 그 버릇보다 한 단계 더 길어지면
지금 색을 유지해 줄로 끊는다.

최근 끝난 퐁당 최대가 3 이하인데, 열린 퐁당이 (그 최대 + 1)보다 크면 해당.
"""
from config import PONG_SHORT_LOOK, PONG_SHORT_MAX, PONG_SHORT_WINDOW
from services.analysis.flows import color_flow
from services.analysis.segments import segments

KO = {'RED': '빨강', 'BLACK': '검정'}


def decide(cards):
    """cards = 대상 회차 직전 (오래된 → 최신). → {pick, why, ...} 또는 None."""
    cards = (cards or [])[-PONG_SHORT_WINDOW:]
    flow = color_flow(cards)
    if len(flow) < 10:
        return None
    segs = segments(flow)
    if not segs:
        return None
    cur = segs[-1]
    if not cur.get('open') or cur.get('kind') != 'pong':
        return None
    done = segs[:-1]
    recent = [s['count'] for s in done if s['kind'] == 'pong'][-PONG_SHORT_LOOK:]
    if len(recent) < 3:
        return None
    max_r = max(recent)
    if max_r > PONG_SHORT_MAX:
        return None
    n = cur['count']
    if n <= max_r + 1:
        return None
    # 열린 퐁당의 마지막 칸 색 = 지금 색
    pick = cur['values'][-1] if cur.get('values') else None
    if pick not in ('RED', 'BLACK'):
        return None
    return {
        'pick': pick,
        'pong': n,
        'recent_max': max_r,
        'recent': list(recent),
        'why': (f'최근 퐁당이 {max_r}개 이하로 짧게 가다가 '
                f'지금 {n}퐁당으로 길어져 {KO[pick]}으로 줄을 끊어 대비함'),
    }
