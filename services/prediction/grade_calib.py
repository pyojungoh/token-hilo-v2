"""확신 등급 = 같은 묶음이 최근에 실제로 맞은 비율.
규칙(표차·확률 임계)이 아니라 실적으로만 강/중/하를 붙인다."""
from config import GRADE_HYST, GRADE_MIN_N, GRADE_STRONG, GRADE_WEAK, GRADE_WINDOW

# 최종 method 이름을 짧은 한글 설명으로 (why 문장용)
METHOD_KO = {
    'streak_hot': '잘 맞는 분석기',
    'balance_grow': '늘어나는 색',
    'balance_opp_line': '반대색 줄',
    'pong_short_surge': '짧은 퐁당 대비',
    'orchestra': '지휘',
    'exact': '같은 그림',
    'picture_note': '내가 적은 그림',
    'wave': '장단',
    'flow_exit': '흐름 전환',
    'wide_flow': '넓은 흐름',
    'color_line': '색·정꺽 줄',
    'line_hold': '줄 유지',
    'flow': '흐름',
    'ride': '줄타기',
    'tail': '끝규칙',
    'recent': '최근 패턴',
    'rhythm': '오늘 패턴',
    'picture': '그림',
    'run': '연속줄',
    'similar': '색바뀜',
    'day': '하루 패턴',
    'research': '연패 대응',
    'supervise': '감독',
    'intervene': '흐름 기억',
    'switch': '자동 전환',
}


def _method(rec):
    return rec.get('method') or rec.get('pick_method') or 'switch'


def _margin_band(tally):
    if not isinstance(tally, dict):
        return '0'
    m = abs(int(tally.get('RED') or 0) - int(tally.get('BLACK') or 0))
    if m <= 0:
        return '0'
    if m <= 2:
        return '1-2'
    if m <= 5:
        return '3-5'
    return '6+'


def bucket_key(rec):
    """방식 + 투표 표차 단계. 예: color_line|3-5"""
    return f"{_method(rec)}|{_margin_band(rec.get('tally'))}"


def _eligible(p):
    """색 맞춤 확률만 센다. 조커 판은 분모에서 뺀다."""
    if p.get('actual') == 'JOKER':
        return False
    return p.get('hit') is not None


def _collect(past, match, window):
    hits = []
    for p in reversed(past or ()):
        if not _eligible(p):
            continue
        if not match(p):
            continue
        hits.append(1 if p.get('hit') else 0)
        if len(hits) >= window:
            break
    n = len(hits)
    rate = (sum(hits) / n) if n else None
    return rate, n


def _apply_hyst(grade, rate, prev):
    if rate is None:
        return grade
    if prev == '강' and rate >= GRADE_STRONG - GRADE_HYST:
        return '강'
    if prev == '하' and rate <= GRADE_WEAK + GRADE_HYST:
        return '하'
    return grade


def _label_rate(rate, n, method, band, fallback):
    name = METHOD_KO.get(method, method)
    pct = f'{rate * 100:.1f}%'
    if fallback:
        return f'{name} 묶음, 최근 {n}판 {pct}'
    return f'{name} · 표차 {band} 묶음, 최근 {n}판 {pct}'


def grade(rec, past):
    """실적 묶음으로 강/중/하. past = 대상 회차 이전 판정분."""
    key = bucket_key(rec)
    method = _method(rec)
    band = _margin_band(rec.get('tally'))
    rate, n = _collect(past, lambda p: bucket_key(p) == key, GRADE_WINDOW)
    used_key = key
    fallback = False
    if n < GRADE_MIN_N:
        rate, n = _collect(past, lambda p: _method(p) == method, GRADE_WINDOW)
        used_key = method
        fallback = True
    prev = (past[-1].get('grade') if past else None)

    if n < GRADE_MIN_N or rate is None:
        return {
            'grade': '중',
            'rate': rate,
            'n': n,
            'key': used_key,
            'why': f'표본 부족 ({n}판)',
        }

    if rate >= GRADE_STRONG:
        g = '강'
    elif rate <= GRADE_WEAK:
        g = '하'
    else:
        g = '중'
    g = _apply_hyst(g, rate, prev)
    return {
        'grade': g,
        'rate': round(rate, 4),
        'n': n,
        'key': used_key,
        'why': _label_rate(rate, n, method, band, fallback),
    }
