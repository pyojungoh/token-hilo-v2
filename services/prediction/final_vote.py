"""메인 픽 가중 투표.

덮어쓰기 사슬 대신, 제안한 소스들의 최근 적중률로 가중치를 준다.
승률이 낮으면 가중치 0 (반전하지 않음). 표본이 적으면 투표 불참.
"""
import math

from config import FINAL_VOTE_DECAY, FINAL_VOTE_MIN_N, FINAL_VOTE_PRIOR, FINAL_VOTE_RECENT

SIGN = {'RED': 1, 'BLACK': -1}


def _logit(p):
    p = min(max(p, 0.01), 0.99)
    return math.log(p / (1 - p))


def _rate(hits, prior=0.5):
    """최근일수록 크게. 표본이 적으면 prior 쪽으로 당김."""
    w, hs, ws = 1.0, 0.0, 0.0
    for h in reversed(hits):
        ws += w
        hs += w * h
        w *= FINAL_VOTE_DECAY
    return (hs + FINAL_VOTE_PRIOR * prior) / (ws + FINAL_VOTE_PRIOR)


def _source_hits(past, name):
    """최신부터 최대 FINAL_VOTE_RECENT 개. 그 소스가 제안한 회차만."""
    out = []
    for r in reversed(past or ()):
        actual = r.get('actual')
        if actual not in ('RED', 'BLACK'):
            continue
        prop = None
        for p in r.get('proposals') or ():
            if p.get('name') == name and p.get('pick') in ('RED', 'BLACK'):
                prop = p['pick']
                break
        if prop is None:
            continue
        out.append(1 if prop == actual else 0)
        if len(out) >= FINAL_VOTE_RECENT:
            break
    out.reverse()
    return out


def decide(proposals, past, fallback_pick):
    """제안 목록 → {pick, method, weights, score, used}.

    method 는 가중치 합이 가장 큰 소스 이름(기록·표시용).
    """
    empty = {
        'pick': fallback_pick if fallback_pick in ('RED', 'BLACK') else None,
        'method': 'switch',
        'weights': {},
        'score': 0.0,
        'used': [],
    }
    if not proposals:
        return empty

    weights = {}
    used = []
    score = 0.0
    for prop in proposals:
        name = prop.get('name')
        pick = prop.get('pick')
        if name is None or pick not in ('RED', 'BLACK'):
            continue
        hits = _source_hits(past, name)
        n = len(hits)
        if n < FINAL_VOTE_MIN_N:
            weights[name] = 0.0
            continue
        p = _rate(hits, 0.5)
        if p <= 0.5:
            weights[name] = 0.0
            continue
        w = _logit(p)
        weights[name] = round(w, 4)
        used.append({'name': name, 'pick': pick, 'weight': round(w, 4), 'n': n, 'rate': round(p, 4)})
        score += w * SIGN[pick]

    if not used:
        return {**empty, 'weights': weights}

    pick = fallback_pick if score == 0 else ('RED' if score > 0 else 'BLACK')
    if pick not in ('RED', 'BLACK'):
        pick = used[0]['pick']
    # 최종 픽과 같은 색을 말한 소스 중 가중치 합이 큰 쪽을 method 로
    by_name = {}
    for u in used:
        if u['pick'] != pick:
            continue
        by_name[u['name']] = by_name.get(u['name'], 0.0) + u['weight']
    method = max(by_name, key=by_name.get) if by_name else used[0]['name']
    return {
        'pick': pick,
        'method': method,
        'weights': weights,
        'score': round(score, 4),
        'used': used,
    }
