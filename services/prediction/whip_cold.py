"""[사용자 요청 2026-12-24] 엇박자 강화 쉼: 최근 n번 '가상 신호'(그 블록에 화살표가 고른 쪽 신호 — 쉬었든 안 쉬었든)
중 성공이 k번 이하면 쉰다. 성공이 k+1번 이상으로 돌아오면 부스트 단계 그대로 다시 들어간다.
(정방향·역방향 신호가 둘 다 있고 결과가 RUBY/ONYX 인 블록만 셈 · 조커 빼고)
재현(12-22 00:41~12-24 14:41, 10,318블록): 20번 중 7번 이하 = 다운 1→0 · 최장 13→8 · 가장 깊이 빠짐 −120→−77C.
다만 22/8·20/8 은 다운 1이라 이웃이 완전히 안정적이진 않음 → 옵션으로 켜고 끔, 밤 감시(watch3 I)로 계속 확인."""
from services.prediction import pattern_log as _pl

COLORS = ('RED', 'BLACK')
_boot = {'rows': None}   # 서버를 막 켰을 때 파일에서 한 번만 읽어 둔 지난 블록 (매번 파일을 읽으면 느려짐)


def _side_recv(r):
    return (r.get('mode') or 'normal') != 'normal' or bool(r.get('recv_on'))


def hits(nxt, ox, limit=80):
    """다음 블록(nxt) 바로 전까지의 가상 신호 성공 여부 목록 (오래된 → 최근)."""
    nxt = int(nxt or 0)
    with _pl._lock:
        rows = list(_pl._recent)
        cur = dict(_pl._cur['snap']) if _pl._cur.get('snap') else None
    if len(rows) < limit:   # 서버를 막 다시 켰으면 파일에서 채움 (파일은 처음 한 번만 읽음)
        if _boot['rows'] is None:
            try:
                _boot['rows'] = _pl.rounds(0, limit + 20)
            except Exception:
                _boot['rows'] = []
        seen = {r.get('gid') for r in rows}
        rows = [r for r in _boot['rows'] if r.get('gid') not in seen] + rows
        rows.sort(key=lambda r: r.get('gid') or 0)
    if cur and cur.get('gid') and cur['gid'] < nxt and all(r.get('gid') != cur['gid'] for r in rows):
        rows.append(cur)
    gids = list((ox or {}).get('gids') or [])
    acts = (ox or {}).get('acts') or ''
    pos = {g: i for i, g in enumerate(gids)} if len(gids) == len(acts) else {}
    out = []
    for r in rows[-limit:]:
        g = r.get('gid')
        if not g or g >= nxt:
            continue
        a = r.get('actual')
        if a not in COLORS and g in pos:
            ch = acts[pos[g]]
            a = 'RED' if ch == 'R' else 'BLACK' if ch == 'B' else None
        n, v = r.get('normal'), r.get('recv')
        if a not in COLORS or n not in COLORS or v not in COLORS:
            continue
        out.append((v if _side_recv(r) else n) == a)
    return out


def check(nxt, ox, n, k):
    """→ None 또는 {'n','wins','k'}"""
    n, k = int(n), int(k)
    h = hits(nxt, ox)[-n:]
    if len(h) < n:
        return None
    w = sum(h)
    return {'n': n, 'wins': w, 'k': k} if w <= k else None
