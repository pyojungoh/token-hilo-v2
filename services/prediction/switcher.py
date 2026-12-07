"""방식 자동 전환: 여러 픽 방식 중 최근 잘 맞는 방식을 메인으로 쓰고, 틀리기 시작하면 바꾼다.
- 지금 방식이 SWITCH_LOSE_STREAK 연패 → 최근 성적 1위 방식으로 전환. 다만 자기 반대(종합↔종합반대, 따라가기↔꺾기)로는 바꾸지 않는다.
- 다른 방식의 최근 성적이 SWITCH_MARGIN 이상 앞서면 전환.
- 그 외에는 유지 (한두 번 틀렸다고 계속 바뀌지 않게).
- 메인으로 고를 수 있는 방식은 SWITCH_METHODS 만. 나머지(다수결 등)는 성적만 계산해 비교 표에 보여준다.
past 항목: {'actual', 'methods': {방식: 색}, 'final_method'} (대상 회차 이전, 오래된 → 최신)."""
from config import (
    SWITCH_BLOCK_INVERSE, SWITCH_DECAY, SWITCH_LOSE_STREAK, SWITCH_MARGIN, SWITCH_METHODS, SWITCH_PRIOR, SWITCH_RECENT,
)
from services.prediction.context import opposite

# 서로 반대라, 한쪽이 틀리기 시작하면 다른 쪽이 맞아 보이게 된다. 그쪽으로 바꾸면 바로 반대로 틀린다.
INVERSE = {'adaptive': 'adaptive_rev', 'adaptive_rev': 'adaptive', 'follow': 'flip', 'flip': 'follow',
           'majority': 'majority_rev', 'majority_rev': 'majority'}

METHODS = {
    'adaptive': '종합 픽',
    'adaptive_rev': '종합 픽 반대',
    'majority': '다수결',
    'majority_rev': '다수결 반대',
    'best_single': '최고 분석기',
    'follow': '줄 따라가기 (직전 색)',
    'flip': '퐁당 따라가기 (직전 반대 색)',
    'ml': 'AI 모델',
    'llm': 'Cursor AI',
}


def candidates(adaptive_pick, majority_pick, best_single_pick, last_color, ml_pick=None, llm_pick=None):
    return {
        'adaptive': adaptive_pick, 'adaptive_rev': opposite(adaptive_pick),
        'majority': majority_pick, 'majority_rev': opposite(majority_pick),
        'best_single': best_single_pick,
        'follow': last_color, 'flip': opposite(last_color),
        'ml': ml_pick, 'llm': llm_pick,
    }


def _score(past, method):
    hits = []
    for r in reversed(past):
        c = (r.get('methods') or {}).get(method)
        if c:
            hits.append(c == r['actual'])
            if len(hits) >= SWITCH_RECENT:
                break
    lose = 0
    for h in hits:
        if h:
            break
        lose += 1
    w, hs, ws = 1.0, 0.0, 0.0
    for h in hits:
        ws += w
        hs += w * h
        w *= SWITCH_DECAY
    return {'p': round((hs + SWITCH_PRIOR * 0.5) / (ws + SWITCH_PRIOR), 4), 'n': len(hits),
            'wins': sum(hits), 'lose_streak': lose}


def choose(cands, past):
    scores = {m: _score(past, m) for m in METHODS}
    usable = [m for m in SWITCH_METHODS if cands.get(m)]
    if not usable:
        return {'method': None, 'pick': None, 'reason': '픽 가능한 방식 없음', 'scores': scores}
    prev = past[-1].get('final_method') if past else None
    pool = usable
    if SWITCH_BLOCK_INVERSE and prev in usable and INVERSE.get(prev) in usable:
        pool = [m for m in usable if m != INVERSE[prev]]
    best = max(pool, key=lambda m: scores[m]['p'])
    if prev not in usable:
        why = '이전 방식 없음' if prev is None else f'{METHODS[prev]} 이번엔 픽 없음'
        method, reason = best, f'{why} → 최근 성적 1위 {METHODS[best]}'
    elif best != prev and scores[prev]['lose_streak'] >= SWITCH_LOSE_STREAK:
        method, reason = best, f"{METHODS[prev]} {scores[prev]['lose_streak']}연패 → {METHODS[best]}로 전환"
    elif best != prev and scores[best]['p'] - scores[prev]['p'] >= SWITCH_MARGIN:
        method, reason = best, (f"{METHODS[best]} 최근 {round(scores[best]['p'] * 100)}% > "
                                f"{METHODS[prev]} {round(scores[prev]['p'] * 100)}% → 전환")
    else:
        method, reason = prev, f"{METHODS[prev]} 유지 (최근 {round(scores[prev]['p'] * 100)}%)"
    return {'method': method, 'pick': cands[method], 'reason': reason, 'scores': scores}
