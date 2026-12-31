"""[사용자 요청 2026-12-28] 짧은 줄 구간: 최근 n블록 안에 k장 이상 줄이 하나도 없으면(1~4장 줄만 붙어 나오는 엇갈림 구간)
종합 픽 대신 ① 쉼 / ② 그 구간 최근 20번 성적 1등 채굴기 픽만 / ③ 역방향 픽만 을 쓴다. 항상 켜 두면 감지될 때 알아서 바뀐다.
재현(스킬 replay_lab srw/srl/srmode)과 같은 규칙: 사흘 기준 다운 1→0, 최장 9→7~8."""

MODE_REST, MODE_BEST, MODE_RECV, MODE_AUTO, MODE_BEST_RECV = 0, 1, 2, 3, 4
RECENT = 20

# [사용자 요청 2026-12-29 "능동적인 자동화"] 모드 3 자동: 구간 블록마다 역방향 픽·1등 픽을 가상으로 기록해 두고
# 최근 auto_n개 구간 블록에서 더 많이 맞춘 쪽을 따라감 (역방향이 auto_m 이상 앞설 때만 역방향, 아니면 안전한 1등).
# 재현(replay_lab2 srmode=auto,aw=20,am=2): 12-27~29 역방향만과 같은 수익(+384 vs +386)·다운 0, 역방향이 식으면 1등으로 넘어감.
_auto = {'pending': None, 'hist': []}   # pending: (len(acts), rp, bp) · hist: [(역방향 맞음, 1등 맞음), …]


def auto_reset():
    _auto['pending'] = None
    _auto['hist'] = []


def _auto_resolve(acts, gids, njok=0):
    """지난 구간 블록의 결과가 나왔으면 가상 성적에 적는다.
    [2026-12-29 버그] acts 는 길이가 고정된 꼬리라 len 으로는 새 블록을 못 알아챘다(밤새 성적 0 vs 0) → 회차 번호(gids)로 본다.
    그 사이 조커가 끼었으면(조커 수 변함) 어느 블록 결과인지 알 수 없으니 버린다."""
    pend = _auto.get('pending')
    if not pend:
        return
    gid, rp, bp, jk = pend
    if jk != njok:
        _auto['pending'] = None
        return
    if not gids or gids[-1] == gid:
        return                      # 아직 그 블록 결과 안 나옴
    if len(gids) >= 2 and gids[-2] == gid and acts:
        a = 'RED' if acts[-1] == 'R' else 'BLACK'
        _auto['hist'].append((rp == a if rp else False, bp == a if bp else False))
        _auto['hist'] = _auto['hist'][-100:]
    _auto['pending'] = None         # 두 블록 이상 지났으면 버림


def auto_score(n):
    h = _auto['hist'][-int(n):]
    return sum(1 for x, y in h if x), sum(1 for x, y in h if y), len(h)


def zone(acts, n, k):
    """acts: 'R'/'B' 문자열(조커 제외, 오래된 것 → 최근). → (구간이면 True, 최근 n블록 최장 줄)"""
    t = (acts or '')[-int(n):]
    if len(t) < int(n) * 0.8:
        return False, 0
    c = mx = 0
    pv = None
    for ch in t:
        c = c + 1 if ch == pv else 1
        pv = ch
        mx = max(mx, c)
    return mx < int(k), mx


def losing(cells, n):
    """그 채굴기 최근 기록(O/X만, 조커·픽없음 제외)이 n번 연속 X 면 True."""
    n = int(n or 0)
    if n <= 0:
        return False
    c = 0
    for x in reversed(cells or []):
        if x == 'O':
            return False
        if x == 'X':
            c += 1
            if c >= n:
                return True
    return False


def best_rig(ox, cur):
    """최근 20번 성적 1등 채굴기 (동점이면 None). → (키, 성공 수, 그 채굴기 지금 픽)"""
    hist = ox.get('history') or {}
    best, bh, tie = None, -1, False
    for i in range(1, 6):
        key = f'daily{i}'
        cells = ((hist.get(key) or {}).get('cells') or [])[-RECENT:]
        h = sum(1 for x in cells if x == 'O')
        if h > bh:
            best, bh, tie = key, h, False
        elif h == bh:
            tie = True
    if best is None or tie:
        return None, bh, None
    pick = cur.get(best)
    return best, bh, (pick if pick in ('RED', 'BLACK') else None)


def check(ox, cur, n, k, mode, lose=0, auto_n=20, auto_m=2):
    """구간이면 {'mode','max','pick','why', ...} (pick 은 None 이면 쉼), 아니면 None.
    lose: [2026-12-28 사용자] 1등 채굴기가 최근 lose번 연속 실패 중이면 안 따라감(쉼). 0=끔."""
    acts = ox.get('acts') or ''
    _auto_resolve(acts, ox.get('gids') or [], len(ox.get('jokers') or ()))
    on, mx = zone(acts, n, k)
    if not on:
        return None
    mode = int(mode or 0)
    base = f'짧은 줄 구간(최근 {int(n)}블록 최장 {mx}장)'
    if mode == MODE_AUTO:
        rb = check(ox, cur, n, k, MODE_BEST, lose)
        rr = check(ox, cur, n, k, MODE_RECV, lose)
        rp, bp = rr.get('pick'), rb.get('pick')
        _auto['pending'] = ((ox.get('gids') or [None])[-1], rp, bp, len(ox.get('jokers') or ()))
        hr, hb, cnt = auto_score(auto_n)
        use_r = (hr - hb) >= int(auto_m)
        out = dict(rr if use_r else rb)
        out['mode'] = mode
        out['auto'] = {'recv': hr, 'best': hb, 'n': cnt, 'use': 'recv' if use_r else 'best'}
        out['why'] = out['why'].replace(base, f'{base} · 자동(역방향 {hr} vs 1등 {hb} /{cnt})')
        return out
    if mode == MODE_BEST_RECV:
        # [2027-01-01 00:17 사용자 "1등 채굴기 색이 없을 땐 역방향이 나오게 하면?"] 모드 4: 1등 채굴기를 따라가되,
        #   1등이 비면(동점·픽 없음·연패 중이라 안 따라감) 쉬지 않고 역방향 픽으로 건다.
        #   재현(replay_lab2 srmode=bestr · 12-28~31): 4,124건 +341C 다운 3 → 5,567건 +508C 다운 3 (7연속+ 10→15)
        rb = check(ox, cur, n, k, MODE_BEST, lose)
        if rb.get('pick'):
            out = dict(rb); out['mode'] = mode
            return out
        rp = cur.get('daily_mix_recv')
        rp = rp if rp in ('RED', 'BLACK') else None
        why = rb['why'].replace('이라 쉼', '').replace('픽 없어 쉼', '픽 없음').replace('이라 안 따라감', '')
        return {'mode': mode, 'max': mx, 'pick': rp, 'rig': rb.get('rig'), 'fallback': 'recv',
                'why': why + (' → 역방향으로' if rp else ' → 역방향도 픽 없어 쉼')}
    if mode == MODE_BEST:
        key, hits, pick = best_rig(ox, cur)
        label = (ox.get('daily_labels') or {}).get(key) if key else None
        if not key:
            return {'mode': mode, 'max': mx, 'pick': None, 'why': f'{base} · 1등 채굴기 동점이라 쉼'}
        name = f"{int(key[-1])}번({hits}/{RECENT})"
        if not pick:
            return {'mode': mode, 'max': mx, 'pick': None, 'rig': key, 'why': f'{base} · 1등 채굴기 {name} 픽 없어 쉼'}
        if losing(((ox.get('history') or {}).get(key) or {}).get('cells'), lose):
            return {'mode': mode, 'max': mx, 'pick': None, 'rig': key, 'why': f'{base} · 1등 채굴기 {name} {int(lose)}연패 중이라 안 따라감'}
        return {'mode': mode, 'max': mx, 'pick': pick, 'rig': key, 'why': f'{base} · 1등 채굴기 {name}만 따라감'}
    if mode == MODE_RECV:
        pick = cur.get('daily_mix_recv')
        pick = pick if pick in ('RED', 'BLACK') else None
        return {'mode': mode, 'max': mx, 'pick': pick, 'why': f'{base} · 역방향만' + ('' if pick else ' · 픽 없어 쉼')}
    return {'mode': mode, 'max': mx, 'pick': None, 'why': f'{base} · 쉼'}
