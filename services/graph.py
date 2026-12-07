"""정/꺽 계산: 회차 N 카드 색 == 회차 N-15 카드 색 → 정(True), 다르면 꺽(False), 조커·미확인·비교 회차 없음 → None.
회차가 빠짐없으면 results[i] vs results[i+15]와 같고, 중간에 빠진 회차가 있어도 엉뚱한 카드와 비교하지 않는다."""
from config import COMPARE_OFFSET


def attach_matches(results):
    """최신순 results 각 항목에 'match'(True/False/None)를 채운다."""
    colors = {c['gameID']: c.get('color') for c in results}
    for card in results:
        c0 = card.get('color')
        card['compare_gameID'] = card['gameID'] - COMPARE_OFFSET
        c15 = colors.get(card['compare_gameID'])
        card['match'] = (c0 == c15) if (c0 and c15) else None
    return results


def flow(results, limit):
    """정/꺽 흐름 칸 목록 (최신순).
    조커, 그리고 15회 전 카드가 조커라 정/꺽을 정할 수 없는 회차는 칸 없이 사이에 끼워 넣는다.
    그래서 앞뒤가 둘 다 정이면 조커 때문에 열이 갈라지지 않고 그대로 이어진다."""
    by_id = {c['gameID']: c for c in results}
    out = []
    for c in results:
        m = c.get('match')
        joker = bool(c.get('joker'))
        compare = by_id.get(c.get('compare_gameID'))
        compare_joker = bool(compare and compare.get('joker'))
        if m is None and not (joker or compare_joker):
            continue
        out.append({'g': c['gameID'], 'm': m, 'j': joker or compare_joker})
        if len(out) >= limit:
            break
    return out
