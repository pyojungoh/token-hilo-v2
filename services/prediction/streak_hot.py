"""3연패 이상이면 최근 잘 맞춘 분석기 색으로 덮는다.

종합만 끼우면 연패가 더 길어진다. 그래서 최근 창에서 말을 충분히 하고
맞은 비율이 가장 높은 분석기 하나를 고른다.
"""
from config import STREAK_HOT_AT, STREAK_HOT_MIN_N, STREAK_HOT_WINDOW

KO = {'RED': '빨강', 'BLACK': '검정'}


def _vote_map(votes):
    if isinstance(votes, dict):
        return votes
    return {v['name']: v.get('color') for v in (votes or []) if v.get('name')}


def decide(lose_streak, votes, past, labels=None):
    """→ {pick, why, name, rate, n} 또는 None."""
    if (lose_streak or 0) < STREAK_HOT_AT:
        return None
    current = _vote_map(votes)
    if not current:
        return None
    labels = labels or {}
    best = None  # (rate, n, name, color)
    for name, color in current.items():
        if color not in ('RED', 'BLACK'):
            continue
        hits = []
        for p in past or []:
            col = _vote_map(p.get('votes')).get(name)
            actual = p.get('actual')
            if col in ('RED', 'BLACK') and actual in ('RED', 'BLACK'):
                hits.append(col == actual)
        window = hits[-STREAK_HOT_WINDOW:]
        if len(window) < STREAK_HOT_MIN_N:
            continue
        rate = sum(window) / len(window)
        cand = (rate, len(window), name, color)
        if best is None or cand[:2] > best[:2]:
            best = cand
    if not best:
        return None
    rate, n, name, color = best
    label = labels.get(name) or name
    return {
        'pick': color,
        'name': name,
        'rate': rate,
        'n': n,
        'why': (f'{lose_streak}연패라 최근 {n}판 중 제일 잘 맞춘 {label} '
                f'({round(rate * 100)}%) → {KO[color]}'),
    }
