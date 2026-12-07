"""확신 등급: 종합 점수(prob)가 직전 기록의 점수들 중 상위 몇 %인지로 정한다.
상위 CONF_STRONG_TOP 이면 강, CONF_MID_TOP 까지 중, 나머지 약. 점수 자체는 대부분 높게 나와서 고정 기준이면 강이 너무 잦다.
참고로 점수가 가장 비슷했던 과거 CONF_NEIGHBORS 회차에서 종합 픽이 실제로 맞은 비율(grade_rate)도 함께 준다.
past 항목: {'actual', 'methods': {'adaptive': 색}, 'adaptive_prob'} (대상 회차 이전만)."""
from config import CONF_MID_TOP, CONF_MIN_N, CONF_NEIGHBORS, CONF_PRIOR, CONF_STRONG_TOP


def _real_rate(prob, past):
    samples = [(p['adaptive_prob'], p['methods']['adaptive'] == p['actual']) for p in past
               if p.get('adaptive_prob') and (p.get('methods') or {}).get('adaptive')]
    near = sorted(samples, key=lambda s: abs(s[0] - prob))[:CONF_NEIGHBORS]
    if len(near) < CONF_MIN_N:
        return None, len(near)
    return round((sum(h for _, h in near) + CONF_PRIOR * 0.5) / (len(near) + CONF_PRIOR), 4), len(near)


def calibrate(prob, past, fallback=False):
    if fallback:
        return {'grade': '약', 'score_top': None, 'grade_rate': None, 'grade_n': 0}
    rate, n = _real_rate(prob, past)
    scores = [p['adaptive_prob'] for p in past if p.get('adaptive_prob')]
    if len(scores) < CONF_MIN_N:
        return {'grade': '약', 'score_top': None, 'grade_rate': rate, 'grade_n': n}
    top = round(sum(1 for s in scores if s >= prob) / len(scores), 4)
    grade = '강' if top <= CONF_STRONG_TOP else ('중' if top <= CONF_MID_TOP else '약')
    return {'grade': grade, 'score_top': top, 'grade_rate': rate, 'grade_n': n}
