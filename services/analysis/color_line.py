"""검정 줄·빨강 줄 위주를 15→30→50으로 넓혀 본다.

끝난 줄만 센다. 3장 이상 줄은 길이만큼, 2장 줄은 절반만 싣는다. 한 장 퐁당은 빼다.
15장에서 한 색이 위주이고, 50장에서 그 반대 색이 위주가 아니며, 지금 줄도 그 색이면 탄다.
cards 는 대상 회차 직전, 오래된 → 최신.
"""
from config import COLOR_LINE_LONG, COLOR_LINE_MIN, COLOR_LINE_RATIO, COLOR_LINE_WINDOWS
from services.analysis.flows import color_flow
from services.analysis.segments import runs

KO = {'RED': '빨강', 'BLACK': '검정', 'mix': '섞임', 'none': '없음'}
_PLAIN = {'pick': None, 'why': '', 'near': 'none', 'mid': 'none', 'far': 'none',
          'scores': {}}


def _score(colors):
    rs = runs([(i, c) for i, c in enumerate(colors)])
    cur = rs[-1] if rs else None
    done = rs[:-1] if len(rs) > 1 else []
    sc = {'RED': 0.0, 'BLACK': 0.0}
    for r in done:
        n = r['length']
        c = r['value']
        if n >= COLOR_LINE_LONG:
            sc[c] += float(n)
        elif n >= 2:
            sc[c] += 0.5 * n
    return sc, cur


def _dom(sc):
    r, b = sc['RED'], sc['BLACK']
    if r + b <= 0:
        return 'none'
    if r >= b * COLOR_LINE_RATIO and r >= COLOR_LINE_MIN:
        return 'RED'
    if b >= r * COLOR_LINE_RATIO and b >= COLOR_LINE_MIN:
        return 'BLACK'
    return 'mix'


def read(cards):
    """→ {pick, why, near, mid, far, scores}. 조건이 아니면 pick 은 None."""
    colors = [c for _gid, c in color_flow(cards or [])]
    need = max(COLOR_LINE_WINDOWS)
    if len(colors) < need:
        return dict(_PLAIN)
    windows = {}
    cur = None
    for n in COLOR_LINE_WINDOWS:
        sc, cur = _score(colors[-n:])
        windows[n] = {'score': sc, 'dom': _dom(sc)}
    near = windows[15]['dom']
    mid = windows[30]['dom']
    far = windows[50]['dom']
    scores = {str(n): windows[n]['score'] for n in COLOR_LINE_WINDOWS}
    head = (f"색 줄 15장 {KO[near]} · 30장 {KO[mid]} · 50장 {KO[far]}")
    if near not in ('RED', 'BLACK') or not cur or cur['value'] != near:
        return {'pick': None, 'why': head, 'near': near, 'mid': mid, 'far': far, 'scores': scores}
    if far not in (near, 'mix', 'none'):
        return {
            'pick': None,
            'why': f"{head}. 50장이 반대로 보여 보류",
            'near': near, 'mid': mid, 'far': far, 'scores': scores,
        }
    color = cur['value']
    why = (f"{head}. 최근 15장 {KO[near]} 줄 위주이고 50장이 반대가 아니며 "
           f"지금 {KO[color]} 줄이라 따라감")
    return {'pick': color, 'why': why, 'near': near, 'mid': mid, 'far': far, 'scores': scores}
