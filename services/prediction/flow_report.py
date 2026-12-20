"""현황 보고용(읽기 전용): 최근 1000판을 약 1시간(176판) 단위로 나눠
정상(5개 조합 그냥 다수결)·리시버(그 반대) 성적, 줄·퐁당 모양, 지금 조합 상태를 한 번에 돌려준다.
채점은 화면에 실제로 떴던(얼린) 조합 픽 기준. 지난 흐름 정리일 뿐 다음 판 예측이 아님."""
from services.prediction import daily_live, repick_log

BLOCK = 176   # 약 1시간 (판당 약 20.4초)


def _mx(xs):
    m = c = 0
    for x in xs:
        c = 0 if x else c + 1
        m = max(m, c)
    return m


def _st(xs):
    n = len(xs)
    return {'bets': n, 'wins': sum(xs), 'rate': round(sum(xs) / n, 3) if n else None, 'max_lose': _mx(xs)}


def build(ox):
    gids = ox.get('gids') or []
    acts = ox.get('acts') or ''
    if not gids or len(gids) != len(acts):
        return {'blocks': []}
    with daily_live._lock:
        snaps = {g: dict(daily_live._live[g]) for g in gids if g in daily_live._live}
    rows = []
    for i, g in enumerate(gids):
        a = 'RED' if acts[i] == 'R' else 'BLACK'
        s = snaps.get(g) or {}
        cs = [s.get(f'daily{j}') for j in range(1, 6)]
        r, b = cs.count('RED'), cs.count('BLACK')
        m = None if r == b else ('RED' if r > b else 'BLACK')
        pong = i >= 3 and acts[i - 1] != acts[i - 2] and acts[i - 2] != acts[i - 3]
        rows.append((g, a, m, pong))
    blocks = []
    for end in range(len(rows), 0, -BLOCK):
        part = rows[max(0, end - BLOCK):end]
        if len(part) < 30:
            break
        nm = [m == a for _g, a, m, _p in part if m]
        rv = [m != a for _g, a, m, _p in part if m]
        runs, cur, prev = [], 0, None
        for _g, a, _m, _p in part:
            if a == prev:
                cur += 1
            else:
                if prev:
                    runs.append(cur)
                prev, cur = a, 1
        blocks.append({'ago': len(blocks), 'rounds': len(part), 'from': part[0][0], 'to': part[-1][0],
                       'normal': _st(nm), 'recv': _st(rv),
                       'pong_pct': round(100 * sum(1 for x in part if x[3]) / len(part)),
                       'line4_pct': round(100 * sum(1 for x in runs if x >= 4) / max(1, len(runs)))})
    last30 = [x for x in rows if x[2]][-30:]
    recent = {'normal': _st([m == a for _g, a, m, _p in last30]), 'recv': _st([m != a for _g, a, m, _p in last30])}
    md = ox.get('mood') or {}
    rv = ox.get('receiver') or {}
    try:
        log = repick_log.recent(6)
    except Exception:
        log = []
    return {'blocks': blocks, 'last30': recent,
            'mood': {k: md.get(k) for k in ('ana_w', 'ana_100r', 'combo_w', 'combo_100r')},
            'mode': ox.get('daily_mode'), 'since': ox.get('daily_since'),
            'excluded': ox.get('daily_excluded'), 'retired': ox.get('daily_retired'),
            'receiver': {k: rv.get(k) for k in ('on', 'auto', 'pickoff', 'stage')},
            'sentry': ox.get('sentry'), 'pick_why': ox.get('pick_why'), 'repicks': log}
