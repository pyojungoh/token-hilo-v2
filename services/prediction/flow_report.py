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


def _runs(xs, val, k):
    """val 이 k 번 이상 이어진 덩어리 수."""
    out = c = 0
    for x in list(xs) + [None]:
        if x == val:
            c += 1
        else:
            out += c >= k
            c = 0
    return out


def _st(xs):
    """[사용자 기준] 승률보다 긴 연패·연승이 얼마나 자주 나오는지가 중요 → 4연패+·4연승+ 횟수도 같이."""
    n = len(xs)
    return {'bets': n, 'wins': sum(xs), 'rate': round(sum(xs) / n, 3) if n else None, 'max_lose': _mx(xs),
            'max_win': _mx([not x for x in xs]), 'lose4': _runs(xs, False, 4), 'win4': _runs(xs, True, 4)}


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
                       'line4_pct': round(100 * sum(1 for x in runs if x >= 4) / max(1, len(runs))),
                       # [사용자 기준] 3·4장 줄 = 짧은 줄, 5장+ = 긴 줄 (그 줄에 속한 카드 비율)
                       'long_pct': round(100 * sum(x for x in runs if x >= 5) / len(part)),
                       'short_pct': round(100 * sum(x for x in runs if 3 <= x <= 4) / len(part))})
    last60 = rows[-60:]
    recent60 = {'normal': _st([m == a for _g, a, m, _p in last60 if m]),
                'recv': _st([m != a for _g, a, m, _p in last60 if m]), 'rounds': len(last60)}
    last30 = [x for x in rows if x[2]][-30:]
    recent = {'normal': _st([m == a for _g, a, m, _p in last30]), 'recv': _st([m != a for _g, a, m, _p in last30])}
    md = ox.get('mood') or {}
    rv = ox.get('receiver') or {}
    try:
        log = repick_log.recent(6)
    except Exception:
        log = []
    from services.prediction import line_mode
    return {'blocks': blocks, 'last30': recent, 'recent60': recent60, 'shape30': line_mode.shape(acts, 30),
            'current': current(ox),
            'mood': {k: md.get(k) for k in ('ana_w', 'ana_100r', 'combo_w', 'combo_100r')},
            'mode': ox.get('daily_mode'), 'since': ox.get('daily_since'),
            'excluded': ox.get('daily_excluded'), 'retired': ox.get('daily_retired'),
            'receiver': {k: rv.get(k) for k in ('on', 'auto', 'pickoff', 'stage')},
            'sentry': ox.get('sentry'), 'pick_why': ox.get('pick_why'), 'repicks': log}


def current(ox):
    """[사용자 요청] 지금 분석기 성적: 바꾼 회차부터 화면에 실제로 떴던 종합 픽 기준."""
    gids = ox.get('gids') or []
    acts = ox.get('acts') or ''
    since = ox.get('daily_since')
    if not gids or len(gids) != len(acts) or not since:
        return None
    with daily_live._lock:
        snaps = {g: (daily_live._live[g] or {}).get('daily_mix') for g in gids if g >= since and g in daily_live._live}
    bets = []
    for g, a1 in zip(gids, acts):
        if g < since:
            continue
        p = snaps.get(g)
        if p in ('RED', 'BLACK'):
            bets.append(p == ('RED' if a1 == 'R' else 'BLACK'))
    mode = ox.get('daily_mode') or 'normal'
    try:
        avg = (repick_log.averages().get(mode) or {}).get('rounds')
    except Exception:
        avg = None
    return {'mode': mode, 'bets': len(bets), 'wins': sum(bets), 'max30': _mx(bets[-30:]), 'max': _mx(bets),
            'lose4_30': _runs(bets[-30:], False, 4), 'dead': len(ox.get('daily_retired') or []),
            'rounds': sum(1 for g in gids if g >= since), 'avg_rounds': avg}


def keep_current(cur, max_ok=3, age_x=1.5):
    """[사용자 요청] 30분 자동 교체 때 '잘 되고 있으면 미룸' 판단 → (미룰까, 이유)."""
    if not cur:
        return False, '지금 분석기 성적 없음'
    if cur.get('dead'):
        return False, f"사망 {cur['dead']}개"
    if cur.get('max30', 0) > max_ok:
        return False, f"최근 30번 최장 {cur['max30']}연패"
    avg = cur.get('avg_rounds')
    if avg and cur.get('rounds', 0) > age_x * avg:
        return False, f"{cur['rounds']}판째 (평균 수명 {round(avg)}판의 {age_x}배 넘음)"
    return True, (f"{cur['bets']}번 {cur['wins']}승 · 최근 30번 최장 {cur['max30']}연패 · 사망 0"
                  + (f" · {cur['rounds']}판째 (평균 {round(avg)}판)" if avg else ''))


def recommend(rep, chop=False):
    """[사용자 규칙] '추천대로 교체' 버튼: 최근 흐름으로 분석기 종류와 리시버 ON/OFF 를 정한다.
    (Claude 가 '분석기 교체' 때 보는 것과 같은 숫자로 만든 규칙 — 지난 흐름 기준이지 예측 아님)
      · 리시버 우세 = (최근 1시간 리시버-정상)×2 + (1시간 전 리시버-정상), 3으로 나눔
      · 최근 1시간 퐁당 판 32% 이상 + 리시버 우세 0 이상 → 퐁당 분석기 + 리시버 ON
      · 리시버 우세 +3%p 이상 → 연패 분석기 + 리시버 ON
      · 리시버 우세 -3%p 이하 → 정상 분석기 + 리시버 OFF
      · 그 사이(비슷) → 최근 30번 최장 연패가 짧은 쪽
      · 쉬는 구간이면 교체는 하되 '지금은 쉬세요'"""
    bl = rep.get('blocks') or []
    pct = lambda x: '-' if x is None else f'{round(x * 100)}%'

    def rate(b, k):
        return ((b or {}).get(k) or {}).get('rate')
    b0 = bl[0] if bl else {}
    b1 = bl[1] if len(bl) > 1 else b0
    n0, r0, n1, r1 = rate(b0, 'normal'), rate(b0, 'recv'), rate(b1, 'normal'), rate(b1, 'recv')

    def l4(b, k):
        return ((b or {}).get(k) or {}).get('lose4') or 0
    # [사용자 기준] 승률보다 '긴 연패가 얼마나 자주 나오나'가 먼저: 최근 2시간 4연패+ 횟수(최근 1시간 2배)
    # [사용자 요청] 최근 60판을 가장 크게 (판이 바뀐 걸 빨리 따라가게): 60판 ×3 + 최근 1시간 + 1시간 전
    r60 = rep.get('recent60') or {}
    nl = 3 * l4(r60, 'normal') + l4(b0, 'normal') + l4(b1, 'normal')
    rl = 3 * l4(r60, 'recv') + l4(b0, 'recv') + l4(b1, 'recv')
    n6, rr6 = rate(r60, 'normal'), rate(r60, 'recv')
    reasons = []
    if r60:
        reasons.append(f"최근 60판 4연패+ 정상 {l4(r60, 'normal')}번 · 리시버 {l4(r60, 'recv')}번 "
                       f"(승률 {pct(n6)}·{pct(rr6)}) ← 가장 크게 봄")
    if None in (n0, r0, n1, r1):
        adv = 0.0
    else:
        adv = (2 * (r0 - n0) + (r1 - n1)) / 3
        if None not in (n6, rr6):
            adv = (3 * (rr6 - n6) + 2 * (r0 - n0) + (r1 - n1)) / 6
        reasons.append(f"최근 1시간 4연패+ 정상 {l4(b0, 'normal')}번 · 리시버 {l4(b0, 'recv')}번 (승률 {pct(n0)}·{pct(r0)})")
        reasons.append(f"1시간 전 4연패+ 정상 {l4(b1, 'normal')}번 · 리시버 {l4(b1, 'recv')}번 (승률 {pct(n1)}·{pct(r1)})")
    l30 = rep.get('last30') or {}
    nmx = (l30.get('normal') or {}).get('max_lose') or 0
    rmx = (l30.get('recv') or {}).get('max_lose') or 0
    reasons.append(f'최근 30번 최장 연패: 정상 {nmx} · 리시버 {rmx}')
    cu = rep.get('current') or None
    if cu:
        name = {'normal': '정상', 'lose': '연패', 'pong': '퐁당'}.get(cu.get('mode'), '정상')
        reasons.append(f"지금 {name} 분석기: {cu['bets']}번 {cu['wins']}승 · 최근 30번 최장 {cu['max30']}연패 · 사망 {cu['dead']}"
                       + (f" · {cu['rounds']}판째 (평균 수명 {round(cu['avg_rounds'])}판)" if cu.get('avg_rounds') else ''))
    sh = rep.get('shape30') or {}
    if sh.get('long') is not None:
        reasons.append(f"최근 30장 {sh.get('label')}: 긴 줄(5장+) {sh.get('long')}% · 짧은 줄(3~4장) {sh.get('short')}% · 퐁당 {sh.get('pong')}%")
    if b0.get('long_pct') is not None:
        reasons.append(f"최근 1시간 카드: 긴 줄 {b0.get('long_pct')}% · 짧은 줄 {b0.get('short_pct')}% · 퐁당 {b0.get('pong_pct')}%")
    pong0 = b0.get('pong_pct') or 0
    if pong0 >= 32 and rl <= nl and adv >= 0:
        kind, why = 'pong', f'퐁당 판이 많고({pong0}%) 리시버 쪽 긴 연패가 적음'
    elif rl + 3 <= nl:
        kind, why = 'lose', '긴 연패(4연패+)가 리시버 쪽이 적음'
    elif nl + 3 <= rl:
        kind, why = 'normal', '긴 연패(4연패+)가 정상 쪽이 적음'
    elif adv >= 0.03:
        kind, why = 'lose', '리시버 쪽이 앞섬'
    elif adv <= -0.03:
        kind, why = 'normal', '정상 쪽이 앞섬'
    elif rmx < nmx:
        kind, why = 'lose', '비슷한데 최근 연패는 리시버 쪽이 짧음'
    else:
        kind, why = 'normal', '비슷한데 최근 연패는 정상 쪽이 짧거나 같음'
    return {'kind': kind, 'recv': 'off' if kind == 'normal' else 'on', 'why': why,
            'reasons': reasons, 'chop': bool(chop), 'adv': round(adv, 3)}
