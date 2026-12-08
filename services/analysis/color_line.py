"""색 줄과 정/꺽 줄을 15→30→50으로 넓혀 같이 본다.

끝난 줄만 센다. 3장 이상 줄은 길이만큼, 2장 줄은 절반만 싣는다. 한 장 퐁당은 빼다.
색 위주·정/꺽 위주가 같은 색이면 그 색. 한쪽만 뚜렷하면 그쪽.
서로 다르면 색 줄 쪽을 따른다.
정 = 15회 전 카드와 같은 색, 꺽 = 반대 색.
cards 는 대상 회차 직전, 오래된 → 최신. match 가 없으면 15회 전 색으로 채운다.
"""
from config import (
    COLOR_LINE_LONG, COLOR_LINE_MIN, COLOR_LINE_RATIO, COLOR_LINE_WINDOWS, COMPARE_OFFSET,
)
from services.analysis.segments import runs

KO = {
    'RED': '빨강', 'BLACK': '검정', '정': '정', '꺽': '꺽',
    'mix': '섞임', 'none': '없음',
}
_PLAIN = {
    'pick': None, 'why': '', 'near': 'none', 'mid': 'none', 'far': 'none',
    'match_near': 'none', 'match_mid': 'none', 'match_far': 'none',
    'scores': {}, 'match_scores': {},
}


def _symbol(card):
    m = card.get('match')
    if m is True or m == '정':
        return '정'
    if m is False or m == '꺽':
        return '꺽'
    return None


def _rows(cards):
    """[(gid, color, match_sym)] 오래된 → 최신. match 없으면 15회 전 색으로 채움."""
    colored = [c for c in (cards or []) if c.get('color') in ('RED', 'BLACK')]
    by = {c['gameID']: c['color'] for c in colored}
    out = []
    for c in colored:
        gid, color = c['gameID'], c['color']
        sym = _symbol(c)
        if sym is None:
            prev = by.get(gid - COMPARE_OFFSET)
            if prev in ('RED', 'BLACK'):
                sym = '정' if prev == color else '꺽'
        out.append((gid, color, sym))
    return out


def _score(syms, keys):
    vals = [s for s in syms if s in keys]
    rs = runs([(i, s) for i, s in enumerate(vals)])
    cur = rs[-1] if rs else None
    done = rs[:-1] if len(rs) > 1 else []
    sc = {k: 0.0 for k in keys}
    for r in done:
        n, v = r['length'], r['value']
        if n >= COLOR_LINE_LONG:
            sc[v] += float(n)
        elif n >= 2:
            sc[v] += 0.5 * n
    return sc, cur


def _dom(sc, keys):
    a, b = keys
    sa, sb = sc.get(a, 0.0), sc.get(b, 0.0)
    if sa + sb <= 0:
        return 'none'
    if sa >= sb * COLOR_LINE_RATIO and sa >= COLOR_LINE_MIN:
        return a
    if sb >= sa * COLOR_LINE_RATIO and sb >= COLOR_LINE_MIN:
        return b
    return 'mix'


def _ride(near, far, cur, keys):
    """15 위주가 있고 50이 반대가 아니며 지금 줄도 그 위주면 위주값."""
    if near not in keys or not cur or cur['value'] != near:
        return None
    if far not in (near, 'mix', 'none'):
        return None
    return near


def _match_color(sym, compare):
    if sym == '정':
        return compare
    if sym == '꺽':
        return 'BLACK' if compare == 'RED' else 'RED'
    return None


def _window_doms(seq, keys, take):
    sc, cur = _score(seq[-take:] if take else seq, keys)
    return {'score': sc, 'dom': _dom(sc, keys), 'cur': cur}


def read(cards):
    """→ {pick, why, near/mid/far, match_*, scores}. 조합 조건이 아니면 pick 은 None."""
    rows = _rows(cards)
    need = max(COLOR_LINE_WINDOWS)
    if len(rows) < need:
        return dict(_PLAIN)
    newest = rows[-1][0]
    compare = next((c for g, c, _ in rows if g == newest + 1 - COMPARE_OFFSET), None)
    if compare is None:
        # 다음 회차 기준 15회 전 = 지금 최신에서 14장 전
        want = newest - (COMPARE_OFFSET - 1)
        compare = next((c for g, c, _ in rows if g == want), None)
    colors = [c for _g, c, _m in rows]
    matches = [m for _g, _c, m in rows]

    color_w = {}
    match_w = {}
    cur_c = cur_m = None
    for n in COLOR_LINE_WINDOWS:
        cw = _window_doms(colors, ('RED', 'BLACK'), n)
        mw = _window_doms(matches, ('정', '꺽'), n)
        color_w[n], match_w[n] = cw, mw
        cur_c, cur_m = cw['cur'], mw['cur']

    near, mid, far = color_w[15]['dom'], color_w[30]['dom'], color_w[50]['dom']
    m_near, m_mid, m_far = match_w[15]['dom'], match_w[30]['dom'], match_w[50]['dom']
    scores = {str(n): color_w[n]['score'] for n in COLOR_LINE_WINDOWS}
    match_scores = {str(n): match_w[n]['score'] for n in COLOR_LINE_WINDOWS}

    color_pick = _ride(near, far, cur_c, ('RED', 'BLACK'))
    match_sym = _ride(m_near, m_far, cur_m, ('정', '꺽'))
    match_pick = _match_color(match_sym, compare) if match_sym and compare in ('RED', 'BLACK') else None

    head = (f"색 줄 15 {KO[near]}·30 {KO[mid]}·50 {KO[far]} · "
            f"정/꺽 15 {KO[m_near]}·30 {KO[m_mid]}·50 {KO[m_far]}")
    base = {
        'near': near, 'mid': mid, 'far': far,
        'match_near': m_near, 'match_mid': m_mid, 'match_far': m_far,
        'scores': scores, 'match_scores': match_scores,
    }

    if color_pick and match_pick and color_pick == match_pick:
        why = f"{head}. 색과 정/꺽이 같이 {KO[color_pick]} → 따라감"
        return {'pick': color_pick, 'why': why, **base}
    if color_pick and match_pick and color_pick != match_pick:
        why = f"{head}. 색은 {KO[color_pick]}, 정/꺽은 {KO[match_pick]}라 색 줄을 따름"
        return {'pick': color_pick, 'why': why, **base}
    if color_pick:
        why = f"{head}. 색 줄 {KO[color_pick]} 위주라 따라감"
        return {'pick': color_pick, 'why': why, **base}
    if match_pick:
        why = f"{head}. 정/꺽 {KO[match_sym]} 위주라 {KO[match_pick]}을 따름"
        return {'pick': match_pick, 'why': why, **base}
    return {'pick': None, 'why': head, **base}
