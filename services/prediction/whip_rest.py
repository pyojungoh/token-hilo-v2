"""[사용자 요청 2026-12-24] 엇박자 쉼: 최근 n블록 안에 신호 방향(정방향↔역방향)이 k번 이상 바뀌면 쉰다.
방향이 자주 뒤집히면 화살표가 한 박자 늦어서, 바꿀 때마다 방금 떠난 쪽이 맞는 엇박자가 남.
바뀐 횟수가 k번 밑으로 내려가면(보통 n블록쯤 지나면) 부스트 단계 그대로 다시 들어감.
재현(12-22~24): 20블록 2번 = 다운 0·가장 깊이 빠짐 절반 / 12-24 09시 엇박자 구간 −110.7C → −2.7C.
다만 15·30블록 기준은 다운이 나서 아직 '확실'하진 않음 → 옵션으로 켜고 끔."""
import threading

_lock = threading.Lock()
_rows = []      # [(gid, 역방향인가)] 오래된 → 최근
KEEP = 120
try:   # [2026-12-31] 서버를 다시 켜도 최근 방향 기록이 남게 (전엔 재시작하면 엇박자 쉼이 풀렸다)
    from services.prediction import keep as _keep
    _rows.extend((int(g), bool(s)) for g, s in (_keep.load('whip_rest') or [])[-KEEP:])
except Exception:
    _keep = None


def record(gid, recv):
    """다음 블록(gid)의 신호 방향을 남긴다 (같은 블록이면 마지막 값으로)."""
    gid = int(gid or 0)
    if not gid:
        return
    with _lock:
        before = _rows[-1] if _rows else None
        if _rows and _rows[-1][0] == gid:
            _rows[-1] = (gid, bool(recv))
        elif not _rows or gid > _rows[-1][0]:
            _rows.append((gid, bool(recv)))
            if len(_rows) > KEEP:
                del _rows[:len(_rows) - KEEP]
        changed = _rows[-1] != before
        snap = [list(r) for r in _rows] if changed else None
    if snap is not None and _keep:
        _keep.save('whip_rest', snap)


def flips(gid, n):
    """gid 를 포함한 최근 n블록 안에서 방향이 바뀐 횟수."""
    gid = int(gid or 0)
    with _lock:
        rows = list(_rows)
    c = 0
    for (g0, s0), (g1, s1) in zip(rows, rows[1:]):
        if gid - int(n) < g1 <= gid and s0 != s1:
            c += 1
    return c


def check(gid, n, k):
    """→ None 또는 {'flips': 바뀐 횟수, 'n': n, 'k': k}"""
    f = flips(gid, n)
    return {'flips': f, 'n': int(n), 'k': int(k)} if f >= int(k) else None


def reset():
    with _lock:
        _rows.clear()
    if _keep:
        _keep.save('whip_rest', [])
