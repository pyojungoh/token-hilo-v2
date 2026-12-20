"""[사용자 규칙] 조합% 자동 전환 기준 분석: 시작하기 전에 버튼을 누르면
최근 1000판(화면에 실제로 떴던 픽)으로 '켜는 %·끄는 %' 조합마다 긴 연패가 얼마나 자주 났는지 돌려 보고
제일 적었던 기준을 알려 준다. 지난 흐름 정리일 뿐 다음 판 예측은 아님."""
from services.prediction import daily_live

LOS = (0.38, 0.40, 0.42, 0.44, 0.45, 0.46, 0.48, 0.50)
HIS = (0.50, 0.52, 0.54, 0.55, 0.56, 0.58, 0.60, 0.65)


def _rows(ox):
    gids = ox.get('gids') or []
    acts = ox.get('acts') or ''
    if not gids or len(gids) != len(acts):
        return []
    with daily_live._lock:
        snaps = {g: dict(daily_live._live[g]) for g in gids if g in daily_live._live}
    opp = {'RED': 'BLACK', 'BLACK': 'RED'}
    rows, hist = [], []
    for g, a1 in zip(gids, acts):
        s = snaps.get(g)
        if not s:
            continue
        a = 'RED' if a1 == 'R' else 'BLACK'
        got = [s.get(f'daily{i}') for i in range(1, 6)]
        got = [c for c in got if c in ('RED', 'BLACK')]
        xs = hist[-20:]
        w = sum((i + 1) * x for i, x in enumerate(xs)) / sum(range(1, len(xs) + 1)) if xs else None
        r, b = got.count('RED'), got.count('BLACK')
        pl = None if r == b else ('RED' if r > b else 'BLACK')
        rows.append((w, s.get('daily_mix_normal', pl), s.get('daily_mix_recv', opp.get(pl)), a))
        if got:
            hist.append(sum(c == a for c in got) / len(got))
    return rows


def _bets(rows, lo, hi):
    on, out = False, []
    for w, nm, rv, a in rows:
        if w is not None:
            if w <= lo:
                on = True
            elif w >= hi:
                on = False
        p = rv if on else nm
        if p:
            out.append(p == a)
    return out


def _stat(bets):
    runs, c = [], 0
    for x in bets + [True]:
        if not x:
            c += 1
        else:
            if c:
                runs.append(c)
            c = 0
    n = len(bets)
    per = lambda k: round(100 * sum(1 for r in runs if r >= k) / n, 2) if n else 0.0
    return {'bets': n, 'rate': round(sum(bets) / n, 3) if n else None,
            'l4': per(4), 'l5': per(5), 'l6': per(6), 'max': max(runs) if runs else 0}


def analyze(ox, cur_lo, cur_hi):
    rows = _rows(ox)
    if len(rows) < 200:
        return {'ok': False, 'why': f'분석할 판이 부족해요 ({len(rows)}판)'}
    res = []
    for lo in LOS:
        for hi in HIS:
            if hi <= lo + 0.01:
                continue
            st = _stat(_bets(rows, lo, hi))
            # 긴 연패가 적은 순: 5연패+ → 4연패+ → 6연패+ → 최장
            res.append(((st['l5'], st['l4'], st['l6'], st['max']), lo, hi, st))
    res.sort(key=lambda x: x[0])
    cur = _stat(_bets(rows, cur_lo, cur_hi))
    always_n = _stat(_bets(rows, -1, -0.5))     # 리시버 안 켬
    always_r = _stat(_bets(rows, 2, 3))         # 리시버 계속
    top = [{'on': round(lo * 100), 'off': round(hi * 100), **st} for _k, lo, hi, st in res[:3]]
    return {'ok': True, 'rounds': len(rows), 'best': top[0], 'top': top,
            'current': {'on': round(cur_lo * 100), 'off': round(cur_hi * 100), **cur},
            'always_normal': always_n, 'always_recv': always_r}
