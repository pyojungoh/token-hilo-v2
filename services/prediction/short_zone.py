"""[사용자 요청 2026-12-28] 짧은 줄 구간: 최근 n블록 안에 k장 이상 줄이 하나도 없으면(1~4장 줄만 붙어 나오는 엇갈림 구간)
종합 픽 대신 ① 쉼 / ② 그 구간 최근 20번 성적 1등 채굴기 픽만 / ③ 역방향 픽만 을 쓴다. 항상 켜 두면 감지될 때 알아서 바뀐다.
재현(스킬 replay_lab srw/srl/srmode)과 같은 규칙: 사흘 기준 다운 1→0, 최장 9→7~8."""

MODE_REST, MODE_BEST, MODE_RECV = 0, 1, 2
RECENT = 20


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


def check(ox, cur, n, k, mode, lose=0):
    """구간이면 {'mode','max','pick','why', ...} (pick 은 None 이면 쉼), 아니면 None.
    lose: [2026-12-28 사용자] 1등 채굴기가 최근 lose번 연속 실패 중이면 안 따라감(쉼). 0=끔."""
    on, mx = zone(ox.get('acts') or '', n, k)
    if not on:
        return None
    mode = int(mode or 0)
    base = f'짧은 줄 구간(최근 {int(n)}블록 최장 {mx}장)'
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
