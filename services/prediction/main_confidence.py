"""메인 픽 확신 등급 (메인 픽이 어느 방식에서 나왔든 매긴다).
신호 세 가지를 직전 CONF_WINDOW 회차 안에서 각각 순위(0~1)로 바꿔 평균 → 확신 점수.
- conf: 종합 점수 중 메인 픽 방향 몫 (종합 픽과 같은 색이면 prob, 반대면 1 - prob)
- cands: 메인 픽과 같은 색을 낸 방식 수 (종합·다수결·최고 분석기·줄 따라·퐁당 따라·AI 모델 중)
- used: 종합 픽에 쓰인 유리한 분석기 수
확신 점수가 직전 기록 점수들 중 상위 CONF_STRONG_TOP 이면 강, CONF_MID_TOP 까지 중, 나머지 약.
past 항목: {'conf_signals': {...}, 'conf_score': float} (대상 회차 이전, 오래된 → 최신)."""
import bisect

from config import CONF_MID_TOP, CONF_MIN_N, CONF_STRONG_TOP, CONF_WINDOW

SIGNAL_METHODS = ('adaptive', 'majority', 'best_single', 'follow', 'flip', 'ml')
KEYS = ('conf', 'cands', 'used')


def signals(rec, main_pick):
    a = rec.get('adaptive') or {}
    prob = a.get('prob') or 0.5
    cands = rec.get('candidates') or {}
    return {
        'conf': round(prob if a.get('pick') == main_pick else 1 - prob, 4),
        'cands': sum(1 for m in SIGNAL_METHODS if cands.get(m) == main_pick),
        'used': len(a.get('used') or []),
    }


def _rank(sorted_xs, x):
    lo, hi = bisect.bisect_left(sorted_xs, x), bisect.bisect_right(sorted_xs, x)
    return (lo + (hi - lo) / 2) / len(sorted_xs)


def grade(sig, past):
    window = [p for p in past[-CONF_WINDOW:] if p.get('conf_signals')]
    out = {'grade': '약', 'score': None, 'top': None, 'signals': sig}
    if len(window) < CONF_MIN_N:
        return out
    score = sum(_rank(sorted(p['conf_signals'][k] for p in window), sig[k]) for k in KEYS) / len(KEYS)
    out['score'] = round(score, 4)
    scores = [p['conf_score'] for p in window if p.get('conf_score') is not None]
    if len(scores) < CONF_MIN_N:
        return out
    top = sum(1 for s in scores if s >= score) / len(scores)
    out['top'] = round(top, 4)
    out['grade'] = '강' if top <= CONF_STRONG_TOP else ('중' if top <= CONF_MID_TOP else '약')
    return out
