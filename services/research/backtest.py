"""규칙 검증: 기록을 학습 구간(AI 가 본 앞부분)과 검증 구간(AI 가 안 본 최근 부분)으로 나눠 적중률을 잰다.
통과 = 학습·검증 모두 적용 횟수와 적중률이 기준 이상이고, 검증 구간 결과가 우연일 확률(p)이 낮을 때."""
from math import comb

from config import (
    RESEARCH_MAX_P, RESEARCH_MIN_TEST_N, RESEARCH_MIN_TEST_RATE, RESEARCH_MIN_TRAIN_N, RESEARCH_MIN_TRAIN_RATE,
    RESEARCH_TEST_SHARE,
)
from services.research.rules import describe, matches, normalize, predict


def split(rows):
    cut = int(len(rows) * (1 - RESEARCH_TEST_SHARE))
    return rows[:cut], rows[cut:]


def score(rule, rows):
    hits = n = 0
    for r in rows:
        if not matches(rule, r['f']):
            continue
        pick = predict(rule, r['f'], r['compare'])
        if pick is None:
            continue
        n += 1
        hits += pick == r['actual']
    return {'n': n, 'hits': hits, 'rate': round(hits / n, 4) if n else None}


def p_value(hits, n):
    """동전 던지기로 이만큼 이상 맞을 확률 (한쪽)."""
    if n == 0:
        return 1.0
    return round(sum(comb(n, k) for k in range(hits, n + 1)) / 2 ** n, 4)


def verdict(train, test, p):
    if train['n'] < RESEARCH_MIN_TRAIN_N:
        return False, f"학습 구간 적용 {train['n']}회 — {RESEARCH_MIN_TRAIN_N}회 미만"
    if train['rate'] < RESEARCH_MIN_TRAIN_RATE:
        return False, f"학습 구간 적중률 {train['rate']:.1%} — 기준 {RESEARCH_MIN_TRAIN_RATE:.0%} 미달"
    if test['n'] < RESEARCH_MIN_TEST_N:
        return False, f"검증 구간 적용 {test['n']}회 — {RESEARCH_MIN_TEST_N}회 미만"
    if test['rate'] < RESEARCH_MIN_TEST_RATE:
        return False, f"검증 구간 적중률 {test['rate']:.1%} — 기준 {RESEARCH_MIN_TEST_RATE:.0%} 미달 (AI 가 안 본 기록에서 재현 안 됨)"
    if p > RESEARCH_MAX_P:
        return False, f"검증 구간 우연일 확률 {p:.0%} — 기준 {RESEARCH_MAX_P:.0%} 초과"
    return True, '통과 — 채택'


def probe(raw, train_rows):
    """1단계 확인 요청: 학습 구간에서만 센다 (전체 / 앞쪽 절반 / 뒤쪽 절반). 검증 구간은 절대 보지 않는다."""
    name = str((raw or {}).get('name') or '이름 없음')[:60] if isinstance(raw, dict) else '이름 없음'
    try:
        rule = normalize(raw)
    except ValueError as e:
        return {'name': name, 'error': str(e)}
    half = len(train_rows) // 2
    return {'name': rule['name'], 'rule': rule, 'desc': describe(rule), 'all': score(rule, train_rows),
            'early': score(rule, train_rows[:half]), 'late': score(rule, train_rows[half:])}


def evaluate(rule, rows):
    train_rows, test_rows = split(rows)
    train, test = score(rule, train_rows), score(rule, test_rows)
    p = p_value(test['hits'], test['n'])
    ok, why = verdict(train, test, p)
    return {'train': train, 'test': test, 'p': p, 'passed': ok, 'verdict': why}
