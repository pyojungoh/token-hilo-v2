"""종합 픽: 다수결이 아니라, 지금 상황에서 유리한(잘 맞고 있는) 분석기만 골라 신뢰도만큼 가중해 합친다.
1) 분석기별 최근 적중률: 최근일수록 크게(ENS_DECAY), 표본이 적으면 50% 쪽으로 당김(ENS_PRIOR).
2) 같은 상황(situation)에서의 적중률을 위 값 쪽으로 당겨 계산 → 그 상황 승률.
3) 상황 승률이 ENS_MIN_RATE 이상이고 표본이 ENS_MIN_N 이상인 분석기만 사용, 가중치 = ln(p / (1 - p)).
   계속 틀리는 분석기(승률 ≤ 1 - ENS_MIN_RATE)는 반대 색으로 뒤집어 사용 (ENS_INVERT).
4) 사용된 분석기 둘이 같은 색이고 그 조합이 따로 잘 맞으면 교집합 보너스.
5) 레드 +, 블랙 − 로 합산 → 부호가 픽, 크기가 점수 확률 (확신 등급은 confidence.py 가 실제 적중률로 정함).
past 항목: {'state', 'actual', 'votes': {분석기: 색}} (대상 회차 이전 판정 끝난 회차만, 오래된 → 최신)."""
import math

from config import (
    ENS_INVERT, ENS_PAIR_BONUS, ENS_RECENT, ENS_LOOKBACK, ENS_DECAY, ENS_PRIOR, ENS_MIN_RATE, ENS_MIN_N,
    ENS_PAIR_MIN_RATE, ENS_PAIR_MIN_N,
)
from services.prediction.context import opposite

SIGN = {'RED': 1, 'BLACK': -1}


def _logit(p):
    p = min(max(p, 0.01), 0.99)
    return math.log(p / (1 - p))


def _hits(past, test, state=None):
    """최신부터 거꾸로 ENS_LOOKBACK 회차 안에서 test(r) 가 True/False 를 준 것만 최대 ENS_RECENT 개 (오래된 → 최신)."""
    out = []
    for r in reversed(past[-ENS_LOOKBACK:]):
        if state is not None and r['state'] != state:
            continue
        h = test(r)
        if h is not None:
            out.append(h)
            if len(out) >= ENS_RECENT:
                break
    out.reverse()
    return out


def _rate(hits, prior):
    w, hs, ws = 1.0, 0.0, 0.0
    for h in reversed(hits):
        ws += w
        hs += w * h
        w *= ENS_DECAY
    return (hs + ENS_PRIOR * prior) / (ws + ENS_PRIOR)


def _vote_test(name):
    def test(r):
        c = r['votes'].get(name)
        return None if not c else c == r['actual']
    return test


def analyzer_rates(past, state, names):
    out = {}
    for name in names:
        test = _vote_test(name)
        g = _hits(past, test)
        p_g = _rate(g, 0.5)
        s = _hits(past, test, state) if state else []
        out[name] = {'p_global': round(p_g, 4), 'n_global': len(g),
                     'p_state': round(_rate(s, p_g), 4), 'n_state': len(s)}
    return out


def _pair_bonus(past, used):
    best = None
    for i, a in enumerate(used):
        for b in used[i + 1:]:
            if a['color'] != b['color']:
                continue

            def test(r, x=a['name'], y=b['name']):
                cx, cy = r['votes'].get(x), r['votes'].get(y)
                return None if not cx or cx != cy else cx == r['actual']
            hits = _hits(past, test)
            if len(hits) < ENS_PAIR_MIN_N:
                continue
            p = _rate(hits, max(a['p'], b['p']))
            bonus = _logit(p) - max(a['weight'], b['weight'])
            if p >= ENS_PAIR_MIN_RATE and bonus > 0 and (best is None or bonus > best['bonus']):
                best = {'a': a['name'], 'b': b['name'], 'color': a['color'], 'p': round(p, 4),
                        'n': len(hits), 'bonus': round(bonus, 4)}
    return best


def combine(votes, state, past, fallback_pick, rates=None):
    if rates is None:
        rates = analyzer_rates(past, state, [v['name'] for v in votes if v['color']])
    used = []
    for v in votes:
        if not v['color']:
            continue
        r = rates[v['name']]
        if r['n_global'] < ENS_MIN_N:
            continue
        p, color, inverted = r['p_state'], v['color'], False
        if p < ENS_MIN_RATE:
            if not ENS_INVERT or p > 1 - ENS_MIN_RATE:
                continue
            p, color, inverted = 1 - p, opposite(color), True
        used.append({'name': v['name'], 'color': color, 'p': round(p, 4), 'n': r['n_state'],
                     'weight': round(_logit(p), 4), 'inverted': inverted})
    if not used:
        return {'pick': fallback_pick, 'prob': 0.5, 'score': 0.0, 'used': [], 'pair': None, 'fallback': True}
    pair = _pair_bonus(past, [u for u in used if not u['inverted']]) if ENS_PAIR_BONUS else None
    score = sum(u['weight'] * SIGN[u['color']] for u in used)
    if pair:
        score += pair['bonus'] * SIGN[pair['color']]
    pick = fallback_pick if score == 0 else ('RED' if score > 0 else 'BLACK')
    prob = 1 / (1 + math.exp(-abs(score)))
    return {'pick': pick, 'prob': round(prob, 4), 'score': round(score, 4),
            'used': used, 'pair': pair, 'fallback': False}
