"""예측 히스토리 표: 회차마다 예측·실제·적중, 그 시점 연승/연패, 분석기별 투표와 적중."""
from services.prediction.situation_pick import situation_pick
from services.prediction.vote import tally as count_votes


def _final_reason(r):
    method = r.get('method')
    if method == 'orchestra':
        return (r.get('orchestra') or {}).get('why')
    if method in ('day', 'recent'):
        return (r.get('recency') or {}).get('why')
    if method == 'tail':
        return (r.get('tail') or {}).get('reason')
    if method == 'ride':
        return (r.get('ride') or {}).get('reason')
    if method == 'supervise':
        return (r.get('supervisor') or {}).get('reason')
    if method == 'intervene':
        return (r.get('streak_response') or r.get('intervene') or {}).get('reason')
    if method == 'research':
        return (r.get('streak_response') or {}).get('reason')
    if method == 'similar':
        return (r.get('similar') or {}).get('why')
    if method == 'flow':
        return (r.get('flow_watch') or {}).get('why')
    if method == 'wide_flow':
        return (r.get('wide_flow') or {}).get('why')
    if method == 'color_line':
        return (r.get('color_line') or {}).get('why')
    if method == 'wave':
        return (r.get('wave') or {}).get('why')
    if method == 'exact':
        return (r.get('exact') or {}).get('why')
    if method == 'flow_exit':
        return (r.get('flow_exit') or {}).get('why')
    if method == 'line_hold':
        return (r.get('line_hold') or {}).get('why')
    if method == 'balance_grow':
        return (r.get('balance_grow') or {}).get('why')
    if method == 'balance_opp_line':
        return (r.get('balance_opp_line') or {}).get('why')
    if method == 'pong_short_surge':
        return (r.get('pong_short_surge') or {}).get('why')
    if method == 'streak_hot':
        return (r.get('streak_hot') or {}).get('why')
    return (r.get('final') or {}).get('reason')


def _tally(rec):
    """저장된 투표 수가 없으면(예전 기록) 당시 투표한 분석기만으로 다시 센다 (나중에 채운 투표 제외)."""
    return rec.get('tally') or count_votes([v for v in rec['votes'] if not v.get('late')])


def _vote_cells(rec):
    actual = rec.get('actual')
    out = []
    for v in rec['votes']:
        hit = None
        if v['color'] and actual in ('RED', 'BLACK'):
            hit = v['color'] == actual
        out.append({'name': v['name'], 'color': v['color'], 'hit': hit, 'late': bool(v.get('late'))})
    return out


def _hit(r):
    """조커는 패. 예전 기록에 hit 이 비어 있어도 같게 본다."""
    if r.get('actual') == 'JOKER':
        return False if r.get('pick') else None
    return r.get('hit')


def build_rows(records_asc):
    """회차 오름차순 레코드 → 최신순 행. 연승/연패는 참여한 회차만 센다 (보류·쉼은 건너뛰고, 조커는 패)."""
    rows = []
    kind, length = None, 0
    window = []   # 직전 실제 색(빨/검), 오래된→최신 — 15색 밸런스용
    for r in records_asc:
        hit = _hit(r)
        skip = bool(r.get('skip'))
        if hit is not None and not skip:
            k = 'win' if hit else 'lose'
            length = length + 1 if k == kind else 1
            kind = k
        situation = situation_pick(r.get('votes'), r.get('state'), r.get('pick'))
        pw = r.get('pong_watch') or {}
        pong_alt = pw.get('alt', r.get('pong_alt'))
        pong_pick = pw.get('pick', r.get('pong_pick'))
        pong_hit = (pong_pick == r.get('actual')) if (pong_pick and r.get('actual') in ('RED', 'BLACK')) else None
        fw = r.get('flow_watch_sim') or {}
        flow_pick = fw.get('pick', r.get('flow_pick'))
        flow_n = fw.get('n', r.get('flow_n'))
        flow_hit = (flow_pick == r.get('actual')) if (flow_pick and r.get('actual') in ('RED', 'BLACK')) else None
        last15 = window[-15:]
        c15 = {'red': sum(1 for c in last15 if c == 'RED'), 'black': sum(1 for c in last15 if c == 'BLACK')} if last15 else None
        rows.append({
            'gameID': r['gameID'],
            'pick': r.get('pick'),
            'actual': r.get('actual'),
            'hit': hit,
            'sim': bool(r.get('sim')),
            'tiebreak': r.get('tiebreak'),
            'tally': _tally(r),
            'method': r.get('method') or 'majority',
            'grade': (r.get('confidence') or {}).get('grade') or r.get('grade'),
            'majority': r.get('majority'),
            'llm': (r.get('llm') or {}).get('pick'),
            'adaptive': (r.get('adaptive') or {}).get('pick'),
            'adaptive_grade': (r.get('adaptive') or {}).get('grade'),
            'situation': situation['pick'],
            'situation_why': situation['why'],
            'final_method': (r.get('final') or {}).get('method'),
            'final_reason': _final_reason(r),
            'supervise': (r.get('supervisor') or {}).get('pick') if r.get('method') == 'supervise' else None,
            'color15': c15,
            'skip': skip,
            'skip_reasons': (r.get('skip_info') or {}).get('reasons') if skip else None,
            'streak': {'kind': kind, 'length': length} if hit is not None and not skip else None,
            'pong_alt': pong_alt,
            'pong_pick': pong_pick,
            'pong_hit': pong_hit,
            'flow_pick': flow_pick,
            'flow_n': flow_n,
            'flow_hit': flow_hit,
            'votes': _vote_cells(r),
        })
        a = r.get('actual')
        if a in ('RED', 'BLACK'):
            window.append(a)
    rows.reverse()
    return rows


def page(rows_desc, before=None, limit=50, live_only=False):
    picked = [x for x in rows_desc if (before is None or x['gameID'] < before) and (not live_only or not x['sim'])]
    return {'rows': picked[:limit], 'has_more': len(picked) > limit}
