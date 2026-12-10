"""확신 등급 = 같은 묶음이 최근에 실제로 맞은 비율.
규칙(표차·확률 임계)이 아니라 실적으로만 강/중/하를 붙인다.
묶음 = 방식 · 투표 표차 · 퐁당 구간."""
from config import (
    DEEP_COLD_MAX, DEEP_COLD_WIN,
    GRADE_HYST, GRADE_MIN_N, GRADE_PONG_HIGH, GRADE_PONG_LOW, GRADE_REBOUND_STRONG, GRADE_STRONG, GRADE_WEAK, GRADE_WINDOW,
)
from services.analysis.segments import runs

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

PONG_KO = {'P': '퐁당많음', 'p': '퐁당적음', '-': '퐁당보통'}


def pong20_ratio(color_flow, n=20):
    """직전 n장 색 줄에서, 진행 중 구간을 뺀 끝난 구간 중 길이 1(퐁당) 비율."""
    flow = list(color_flow or [])[-n:]
    rs = runs(flow)
    finished = rs[:-1] if len(rs) > 1 else []
    if not finished:
        return None
    ones = sum(1 for r in finished if r['length'] == 1)
    return round(ones / len(finished), 4)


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


def _pong_band(rec):
    v = rec.get('pong20')
    if v is None:
        return '-'
    try:
        x = float(v)
    except (TypeError, ValueError):
        return '-'
    if x >= GRADE_PONG_HIGH:
        return 'P'
    if x <= GRADE_PONG_LOW:
        return 'p'
    return '-'


def bucket_key(rec):
    """방식|표차|퐁당. 예: color_line|3-5|P"""
    return f"{_method(rec)}|{_margin_band(rec.get('tally'))}|{_pong_band(rec)}"


def _method_pong_key(rec):
    return f"{_method(rec)}|{_pong_band(rec)}"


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


def _why(rate, n, method, margin, pong, level):
    """level: full | method_pong | method"""
    name = METHOD_KO.get(method, method)
    pong_ko = PONG_KO.get(pong, '퐁당보통')
    pct = f'{rate * 100:.1f}%'
    if level == 'method':
        return f'{name} 묶음, 최근 {n}판 {pct}'
    if level == 'method_pong':
        return f'{name} · {pong_ko} 묶음, 최근 {n}판 {pct}'
    return f'{name} · 표차 {margin} · {pong_ko} 묶음, 최근 {n}판 {pct}'


def _recent_winrate(past, n):
    """최근 n판 메인픽 승률. 표본 부족이면 None."""
    hits = []
    for p in reversed(past or ()):
        if not _eligible(p):
            continue
        hits.append(1 if p.get('hit') else 0)
        if len(hits) >= n:
            break
    if len(hits) < n:
        return None
    return sum(hits) / len(hits)


def _in_rebound(rec):
    """3·4연패 중인 판. 과거 데이터상 다음 적중이 54~55%로 반등하는 구간(전·후반 검증됨)."""
    return (rec.get('lose_streak') or 0) in (3, 4)


def grade(rec, past):
    """실적 묶음으로 강/중/하. 3·4연패 반등이 최우선, 이후 방식|표차|퐁당 → 방식|퐁당 → 방식 → 중."""
    method = _method(rec)
    margin = _margin_band(rec.get('tally'))
    pong = _pong_band(rec)
    full = bucket_key(rec)
    mp = _method_pong_key(rec)

    # 3·4연패 반등: 같은 상태의 과거 적중률(방식 무관)로 먼저 판단. 실제로 유지되는 동안만 강이 뜬다.
    if _in_rebound(rec):
        r_s, n_s = _collect(past, lambda p: (p.get('lose_streak') or 0) in (3, 4), GRADE_WINDOW)
        if n_s >= GRADE_MIN_N and r_s is not None:
            g = '강' if r_s >= GRADE_REBOUND_STRONG else '중'
            return {'grade': g, 'rate': round(r_s, 4), 'n': n_s, 'key': 'rebound34',
                    'why': f'{rec.get("lose_streak")}연패 반등 묶음, 최근 {n_s}판 {r_s * 100:.1f}%'}

    # 깊은 바닥 반등: 최근 DEEP_COLD_WIN판 승률이 바닥이면 다음 픽이 ~53%로 반등 (전·후반 검증)
    wr = _recent_winrate(past, DEEP_COLD_WIN)
    if wr is not None and wr < DEEP_COLD_MAX:
        return {'grade': '강', 'rate': round(wr, 4), 'n': DEEP_COLD_WIN, 'key': 'deepcold',
                'why': f'최근 {DEEP_COLD_WIN}판 {wr * 100:.0f}% 바닥 — 반등 자리 (과거 ~53%)'}

    rate, n = _collect(past, lambda p: bucket_key(p) == full, GRADE_WINDOW)
    used_key, level = full, 'full'
    if n < GRADE_MIN_N:
        rate, n = _collect(past, lambda p: _method_pong_key(p) == mp, GRADE_WINDOW)
        used_key, level = mp, 'method_pong'
    if n < GRADE_MIN_N:
        rate, n = _collect(past, lambda p: _method(p) == method, GRADE_WINDOW)
        used_key, level = method, 'method'

    # 정직한 등급: 3·4연패 반등(검증된 엣지) 밖에서는 강/하를 주지 않는다.
    # 버킷 최근 승률이 0.56을 넘어도 그 우위가 미래로 안 이어지므로(동전→50% 회귀),
    # 강을 주면 실제 적중 50%인데 확신만 높아진다. 그래서 반등 밖은 항상 중.
    if n < GRADE_MIN_N or rate is None:
        return {
            'grade': '중',
            'rate': rate,
            'n': n,
            'key': used_key,
            'why': f'표본 부족 ({n}판)',
        }
    return {
        'grade': '중',
        'rate': round(rate, 4),
        'n': n,
        'key': used_key,
        'why': _why(rate, n, method, margin, pong, level) + ' · 검증된 엣지 아님 → 중',
    }
