"""분석기 투표 → 최종 색. 많이 나온 색이 최종값.
동점이면 최근 승률이 높은 분석기 쪽(투표한 분석기들의 최근 승률 합), 그래도 같으면 직전 카드 색을 따른다."""


def tally(votes):
    t = {'RED': 0, 'BLACK': 0}
    for v in votes:
        if v['color'] in t:
            t[v['color']] += 1
    return t


def decide(votes, recent_rates, last_color):
    """recent_rates: {분석기 이름: 최근 승률(0~1) 또는 None}."""
    t = tally(votes)
    if t['RED'] != t['BLACK']:
        return ('RED' if t['RED'] > t['BLACK'] else 'BLACK'), t, None
    weight = {'RED': 0.0, 'BLACK': 0.0}
    for v in votes:
        if v['color'] in weight:
            r = recent_rates.get(v['name'])
            weight[v['color']] += 0.5 if r is None else r
    if weight['RED'] != weight['BLACK']:
        return ('RED' if weight['RED'] > weight['BLACK'] else 'BLACK'), t, 'recent_rate'
    return last_color, t, 'last_color'
