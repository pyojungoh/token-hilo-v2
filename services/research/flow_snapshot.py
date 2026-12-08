"""연패 연구용 '지금' 흐름 숫자.
최근 끝난 칸의 줄·퐁당 수, 평균 줄 길이, 지금 덩어리, 줄↔퐁당 간격을 센다.
자리가 그 그림·최근 성적에 안 맞으면 걸러 낸다."""
from config import (
    ORCHESTRA_AI_FLOOR, ORCHESTRA_MIN_N, ORCHESTRA_MIN_RATE, STREAK_SNAP_LOOK,
)
from services.analysis.flows import color_flow
from services.analysis.segments import runs, segments
from services.prediction.orchestra import SEATS, _best, _rates

# 줄 우세 / 퐁당 우세일 때 자리별로 더 잘 맞는 분석기 (표에 있는 id 만)
_LINE_FIT = {
    'color': ('color_run', 'line_momentum', 'chunk_shape', 'color_pattern'),
    'match': ('match_run', 'run_impact', 'rotation_match', 'match_pattern'),
    'balance': ('balance_color',),
    'shape': ('group_color', 'group_match', 'rotation_color', 'picture_color', 'shape_both'),
    'research': ('ai_research',),
}
_PONG_FIT = {
    'color': ('height_phase', 'color_pattern', 'chunk_shape', 'color_run'),
    'match': ('post_pong_match', 'match_pattern', 'match_run', 'run_impact'),
    'balance': ('balance_color',),
    'shape': ('post_pong_color', 'picture_color', 'shape_color', 'shape_match', 'shape_both'),
    'research': ('ai_research',),
}


def snapshot(cards_asc, look=None):
    """→ 지금 흐름 숫자 dict. cards 는 오래된 → 최신."""
    look = look if look is not None else STREAK_SNAP_LOOK
    flow = color_flow(cards_asc or [])
    rs = runs(flow)
    if not rs:
        return {
            'look': 0, 'line_n': 0, 'pong_n': 0, 'avg_line': 0.0,
            'chunk_lines': 0, 'cur_run': 0, 'mood': 'mix',
            'gaps': [], 'gap_avg': None, 'open_label': '-',
        }
    done, cur = rs[:-1], rs[-1]
    recent = done[-look:]
    line_lens = [r['length'] for r in recent if r['length'] >= 2]
    pong_n = sum(1 for r in recent if r['length'] == 1)
    line_n = len(line_lens)
    avg_line = round(sum(line_lens) / len(line_lens), 2) if line_lens else 0.0
    cur_run = cur['length'] if cur.get('value') in ('RED', 'BLACK') else 0

    segs = segments(flow)
    open_seg = segs[-1] if segs else None
    open_label = open_seg['label'] if open_seg else '-'
    chunk_lines = 0
    if open_seg and open_seg['kind'] in ('line', 'chunk'):
        chunk_lines = open_seg['count']
    elif len(segs) >= 2 and segs[-2]['kind'] in ('line', 'chunk'):
        chunk_lines = segs[-2]['count']

    finished = segs[:-1] if segs and segs[-1].get('open') else list(segs)
    gaps = [{'label': s['label'], 'cards': sum(s['lengths']), 'kind': s['kind']}
            for s in reversed(finished[-8:])]
    switch_sizes = []
    for a, b in zip(finished, finished[1:]):
        a_line = a['kind'] in ('line', 'chunk')
        b_line = b['kind'] in ('line', 'chunk')
        if a_line != b_line:
            switch_sizes.append(sum(a['lengths']))
    gap_avg = round(sum(switch_sizes) / len(switch_sizes), 2) if switch_sizes else None

    if line_n > pong_n + 1:
        mood = 'line'
    elif pong_n > line_n + 1:
        mood = 'pong'
    else:
        mood = 'mix'

    return {
        'look': len(recent),
        'line_n': line_n,
        'pong_n': pong_n,
        'avg_line': avg_line,
        'chunk_lines': chunk_lines,
        'cur_run': cur_run,
        'mood': mood,
        'gaps': gaps,
        'gap_avg': gap_avg,
        'open_label': open_label,
    }


def text(snap):
    """brief 에 넣을 한국어 한 덩어리."""
    if not snap or not snap.get('look'):
        return '지금 흐름 숫자: 아직 부족'
    gaps = snap.get('gaps') or []
    gap_s = ' → '.join(f"{g['label']} {g['cards']}장" for g in gaps) or '-'
    gap_avg = snap.get('gap_avg')
    gap_avg_s = f'{gap_avg}장' if gap_avg is not None else '-'
    mood = {'line': '줄 우세', 'pong': '퐁당 우세', 'mix': '줄·퐁당 비슷'}.get(snap.get('mood'), '줄·퐁당 비슷')
    return (
        f"지금 흐름 숫자 (최근 끝난 칸 {snap['look']}개 기준)\n"
        f"- 줄 {snap['line_n']} · 퐁당 {snap['pong_n']} · 평균 줄 길이 {snap['avg_line']}장 · {mood}\n"
        f"- 지금 덩어리(묶음 줄 수) {snap['chunk_lines']} · 진행 {snap.get('open_label', '-')} · 지금 구간 {snap['cur_run']}장째\n"
        f"- 줄↔퐁당 간격(왼쪽=최신): {gap_s}\n"
        f"- 줄↔퐁당이 바뀔 때 평균 간격 {gap_avg_s}\n"
        f"자리는 이 숫자(줄 우세/퐁당 우세/비슷)에 맞는 분석기만 고르고, 최근 성적도 받쳐 줘야 한다."
    )


def _fit_names(mood, seat):
    if mood == 'line':
        return _LINE_FIT.get(seat)
    if mood == 'pong':
        return _PONG_FIT.get(seat)
    return None


def _accept(name, pool, past, fit, min_rate, floor):
    """그림·성적으로 이 이름을 받아도 되는지."""
    if name not in pool:
        return False
    stat = _rates(past, name) if past else None
    rate = stat[0] if stat else None
    n = stat[1] if stat else 0
    if rate is not None and rate < floor:
        return False
    fits = fit is None or name in fit
    if fits and (rate is None or n < ORCHESTRA_MIN_N or rate >= min_rate):
        return True
    # 그림이 안 맞아도 최근 성적이 기준 이상이면 통과
    if rate is not None and n >= ORCHESTRA_MIN_N and rate >= min_rate:
        return True
    return False


def _fallback(past, pool, fit, min_rate):
    if fit and past:
        ranked = []
        for cand in fit:
            if cand not in pool:
                continue
            st = _rates(past, cand)
            if st and st[1] >= ORCHESTRA_MIN_N and st[0] >= min_rate:
                ranked.append((st[0], cand))
        if ranked:
            ranked.sort(reverse=True)
            return ranked[0][1]
    if past:
        best = _best(past, pool)
        return best[0] if best else None
    return None


def filter_seats(raw_seats, past, snap, min_rate=None, floor=None):
    """자리가 지금 그림·최근 성적에 맞을 때만 남긴다.
    안 맞으면 그 자리에서 맞는 분석기로 바꾼다.
    → (통과 seats, 설명 목록)"""
    min_rate = ORCHESTRA_MIN_RATE if min_rate is None else min_rate
    floor = ORCHESTRA_AI_FLOOR if floor is None else floor
    mood = (snap or {}).get('mood') or 'mix'
    proposed = raw_seats or {}
    kept = {}
    notes = []

    for key, _, pool in SEATS:
        name = proposed.get(key)
        fit = _fit_names(mood, key)
        if name and _accept(name, pool, past, fit, min_rate, floor):
            kept[key] = name
            notes.append(f"{key}={name} 유지")
            continue
        alt = _fallback(past, pool, fit, min_rate)
        if alt:
            kept[key] = alt
            notes.append(f"{key}={name or '-'} 거절 → {alt}")
        else:
            notes.append(f"{key}={name or '-'} 거절 → 비움")

    return kept, notes
