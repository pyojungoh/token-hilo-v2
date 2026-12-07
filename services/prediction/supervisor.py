"""2연패 감독. 메인 픽이 두 번 연속 틀리면, 다음 판은 최근에 잘 맞는 분석기들의 색으로 바꾼다.
AI 가 그 회차 안에 분석기 이름을 보내면 그 이름으로 다시 고르고, 답이 늦으면 최근 승률로 고른 분석기를 유지한다."""
from config import SUPERVISOR_MIN_N, SUPERVISOR_MIN_RATE, SUPERVISOR_STREAK, SUPERVISOR_TOP, SUPERVISOR_WINDOW


def recent_table(past, names, window=SUPERVISOR_WINDOW):
    """과거 기록(오래된 → 최신)에서 분석기별 최근 적중. votes 는 {이름: 색}."""
    recent = [p for p in past if p.get('actual') in ('RED', 'BLACK')][-window:]
    rows = []
    for name in names:
        judged = [p for p in recent if (p.get('votes') or {}).get(name) in ('RED', 'BLACK')]
        if not judged:
            continue
        wins = sum(1 for p in judged if p['votes'][name] == p['actual'])
        rows.append({'name': name, 'wins': wins, 'n': len(judged), 'rate': wins / len(judged)})
    rows.sort(key=lambda r: (r['rate'], r['n']), reverse=True)
    return rows


def hot_names(rows, min_n=SUPERVISOR_MIN_N, min_rate=SUPERVISOR_MIN_RATE, top=SUPERVISOR_TOP):
    ok = [r for r in rows if r['n'] >= min_n and r['rate'] >= min_rate]
    return [r['name'] for r in ok[:top]]


def consensus(names, votes):
    """분석기 투표 목록에서 names 의 색이 한쪽으로 모이면 그 색. 동점이거나 표가 없으면 None."""
    wanted = set(names)
    colors = [v['color'] for v in votes if v.get('name') in wanted and v.get('color') in ('RED', 'BLACK')]
    if not colors or colors.count('RED') == colors.count('BLACK'):
        return None
    return 'RED' if colors.count('RED') > colors.count('BLACK') else 'BLACK'


def choose(rec, past, names, ai_names=None):
    """연패가 SUPERVISOR_STREAK 미만이거나 재현 회차이면 None.
    분석기 합의 색이 자동 전환 픽과 다를 때만 changed."""
    streak = rec.get('lose_streak') or 0
    if rec.get('sim') or streak < SUPERVISOR_STREAK:
        return None
    table = recent_table(past, names)
    ai = [n for n in (ai_names or []) if n in names][:SUPERVISOR_TOP]
    source = 'ai' if ai else 'live'
    picked = ai or hot_names(table)
    color = consensus(picked, rec.get('votes') or [])
    final = (rec.get('final') or {}).get('pick')
    changed = bool(color and color != final)
    if not picked:
        reason = f'{streak}연패지만 최근 잘 맞는 분석기가 없어 자동 전환을 유지'
    elif color is None:
        reason = f'{streak}연패. 고른 분석기 색이 갈려 자동 전환을 유지'
    elif changed:
        reason = f'{streak}연패라 최근 유리한 분석기 색으로 변경'
    else:
        reason = f'{streak}연패지만 유리한 분석기도 같은 색이라 유지'
    return {'streak': streak, 'analyzers': picked, 'pick': color, 'source': source,
            'changed': changed, 'reason': reason}
