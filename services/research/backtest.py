"""규칙 검증: 기록을 학습 구간과 검증 A·B(시간 순 절반)로 나눠 적중률을 잰다.
통과 = 학습·검증 A·B 모두 기준 이상이고, A·B 차이가 크지 않으며, 합산 p(가설 수 보정)가 낮을 때."""
from math import comb

from config import (
    RESEARCH_MAX_P, RESEARCH_MAX_TEST_GAP, RESEARCH_MIN_TEST_N_HALF, RESEARCH_MIN_TEST_RATE,
    RESEARCH_MIN_TRAIN_N, RESEARCH_MIN_TRAIN_RATE, RESEARCH_TEST_SHARE,
)
from services.research.rules import describe, matches, normalize, predict


def split(rows):
    """학습 / 검증A / 검증B. 검증 구간을 시간 순으로 앞·뒤 절반."""
    cut = int(len(rows) * (1 - RESEARCH_TEST_SHARE))
    train = rows[:cut]
    test = rows[cut:]
    mid = len(test) // 2
    return train, test[:mid], test[mid:]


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


def _merge(a, b):
    n = a['n'] + b['n']
    hits = a['hits'] + b['hits']
    return {'n': n, 'hits': hits, 'rate': round(hits / n, 4) if n else None}


def verdict(train, test_a, test_b, test, p, n_hyp=1):
    if train['n'] < RESEARCH_MIN_TRAIN_N:
        return False, f"학습 구간 적용 {train['n']}회 — {RESEARCH_MIN_TRAIN_N}회 미만"
    if (train['rate'] or 0) < RESEARCH_MIN_TRAIN_RATE:
        return False, f"학습 구간 적중률 {train['rate']:.1%} — 기준 {RESEARCH_MIN_TRAIN_RATE:.0%} 미달"
    if test_a['n'] < RESEARCH_MIN_TEST_N_HALF:
        return False, f"검증 A 적용 {test_a['n']}회 — {RESEARCH_MIN_TEST_N_HALF}회 미만"
    if (test_a['rate'] or 0) < RESEARCH_MIN_TEST_RATE:
        return False, f"검증 A 적중률 {test_a['rate']:.1%} — 기준 {RESEARCH_MIN_TEST_RATE:.0%} 미달"
    if test_b['n'] < RESEARCH_MIN_TEST_N_HALF:
        return False, f"검증 B 적용 {test_b['n']}회 — {RESEARCH_MIN_TEST_N_HALF}회 미만"
    if (test_b['rate'] or 0) < RESEARCH_MIN_TEST_RATE:
        return False, f"검증 B 적중률 {test_b['rate']:.1%} — 기준 {RESEARCH_MIN_TEST_RATE:.0%} 미달"
    gap = abs((test_a['rate'] or 0) - (test_b['rate'] or 0))
    if gap > RESEARCH_MAX_TEST_GAP:
        return False, f"검증 A·B 적중률 차이 {gap:.0%} — 기준 {RESEARCH_MAX_TEST_GAP:.0%} 초과 (한쪽 구간에서만 맞음)"
    hyp = max(1, int(n_hyp or 1))
    raw_p = 1.0 if p is None else float(p)
    p_adj = min(1.0, raw_p * hyp)
    if p_adj > RESEARCH_MAX_P:
        return False, (
            f"검증 합산 우연일 확률(가설 {hyp}개 보정) {p_adj:.0%} — 기준 {RESEARCH_MAX_P:.0%} 초과"
        )
    return True, '통과 — 채택(그림자)'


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


def evaluate(rule, rows, n_hyp=1):
    train_rows, a_rows, b_rows = split(rows)
    train = score(rule, train_rows)
    test_a = score(rule, a_rows)
    test_b = score(rule, b_rows)
    test = _merge(test_a, test_b)
    p = p_value(test['hits'], test['n'])
    hyp = max(1, int(n_hyp or 1))
    p_adj = round(min(1.0, (1.0 if p is None else float(p)) * hyp), 4)
    ok, why = verdict(train, test_a, test_b, test, p, n_hyp=hyp)
    return {
        'train': train,
        'test_a': test_a,
        'test_b': test_b,
        'test': test,
        'p': p,
        'p_a': p_value(test_a['hits'], test_a['n']),
        'p_b': p_value(test_b['hits'], test_b['n']),
        'p_adj': p_adj,
        'n_hyp': hyp,
        'passed': ok,
        'verdict': why,
    }
