"""조커 위험을 최근 패턴에 더 무게를 두고 표시한다.

자동으로 쉬지는 않는다. 최근 50판 > 150판 > 800판 순으로 조커 비율을 싣는다.
직전이 조커이거나, 최근 창에서 조커가 가깝게 두 번 나오면 위험을 올린다.
cards 는 대상 회차 직전, 오래된 → 최신. 조커 칸도 포함한다.
"""
from config import (
    JOKER_CLUSTER_GAP, JOKER_FAR, JOKER_HIGH_RATIO, JOKER_MID, JOKER_NEAR,
    JOKER_WARN_RATIO, JOKER_W_FAR, JOKER_W_MID, JOKER_W_NEAR,
)

_PLAIN = {'level': '낮음', 'why': '조커 기록 부족', 'rate': None, 'prev_joker': False}


def _is_joker(card):
    if not card:
        return False
    if card.get('joker') or card.get('result') == 'JOKER' or card.get('label') == 'JOKER':
        return True
    return card.get('color') not in ('RED', 'BLACK', None) and str(card.get('result', '')).upper() == 'JOKER'


def _flags(cards):
    out = []
    for c in cards or []:
        if _is_joker(c):
            out.append(True)
        elif c.get('color') in ('RED', 'BLACK'):
            out.append(False)
    return out


def _rate(flags):
    if not flags:
        return None
    return sum(1 for x in flags if x) / len(flags)


def _cluster(flags, gap):
    idx = [i for i, j in enumerate(flags) if j]
    for a in range(len(idx)):
        for b in range(a + 1, len(idx)):
            if idx[b] - idx[a] <= gap:
                return True
            break
    return False


def read(cards):
    """→ {level: 낮음|주의|높음, why, rate, prev_joker, near_rate, mid_rate}."""
    flags = _flags(cards)
    if len(flags) < JOKER_NEAR:
        return dict(_PLAIN)
    near = flags[-JOKER_NEAR:]
    mid = flags[-JOKER_MID:] if len(flags) >= JOKER_MID else flags
    far = flags[-JOKER_FAR:] if len(flags) >= JOKER_FAR else flags
    r_near, r_mid, r_far = _rate(near), _rate(mid), _rate(far)
    wsum = JOKER_W_NEAR + JOKER_W_MID + JOKER_W_FAR
    weighted = (
        JOKER_W_NEAR * (r_near or 0) + JOKER_W_MID * (r_mid or 0) + JOKER_W_FAR * (r_far or 0)
    ) / wsum
    base = r_far or weighted
    ratio = (weighted / base) if base and base > 0 else 1.0
    prev = bool(flags[-1])
    clustered = _cluster(near, JOKER_CLUSTER_GAP)

    level = '낮음'
    if prev and clustered:
        level = '높음'
    elif prev and ratio >= JOKER_WARN_RATIO:
        level = '높음'
    elif prev:
        level = '주의'
    elif clustered and ratio >= JOKER_WARN_RATIO:
        level = '주의'
    elif ratio >= JOKER_HIGH_RATIO:
        level = '높음'
    elif ratio >= JOKER_WARN_RATIO:
        level = '주의'

    bits = [
        f"최근{JOKER_NEAR}판 {round((r_near or 0) * 100, 1)}%",
        f"{JOKER_MID}판 {round((r_mid or 0) * 100, 1)}%",
        f"멀리 {round((r_far or 0) * 100, 1)}%",
    ]
    if prev:
        bits.append('직전이 조커')
    if clustered:
        bits.append(f'최근{JOKER_NEAR}판에 조커 뭉침')
    why = f"조커 {level} · " + ' · '.join(bits) + ' (최근을 더 큼)'
    return {
        'level': level,
        'why': why,
        'rate': round(weighted, 4),
        'near_rate': round(r_near or 0, 4),
        'mid_rate': round(r_mid or 0, 4),
        'far_rate': round(r_far or 0, 4),
        'prev_joker': prev,
        'cluster': clustered,
    }
