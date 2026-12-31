"""[사용자 요청 2026-12-23] 긴 교차 구간 (짧은 줄만 이어짐): 같은 색 1~2장짜리 줄만 n장 넘게 이어지면
'주의'로 표시하고(항상), 옵션(c_pong_zone)을 켜면 그때부터 정한 블록 수만큼 쉰다.
지난 흐름(12-22~23): 이런 구간 안에서 신호 45~48% (밖 51~52%), 보통 15장·5분.
다만 확인될 때쯤 보통 3장 안에 끝나서, 쉬면 수익이 줄었음(12장 확인→15블록 쉼: +236C vs 지금 +349C, 다운은 같음) → 기본은 꺼 둠."""

_st = {'until': 0}
try:   # [2026-12-31] 서버를 다시 켜도 진행 중이던 쉼이 이어지게
    from services.prediction import keep as _keep
    _st['until'] = int((_keep.load('pong_zone') or {}).get('until') or 0)
except Exception:
    _keep = None


def _save():
    if _keep:
        _keep.save('pong_zone', {'until': _st['until']})


def short_only(acts, n):
    """acts: 'R'/'B' 문자열. 최근 n장이 전부 1~2장짜리 줄인가."""
    t = (acts or '')[-int(n):]
    if len(t) < int(n):
        return False
    c = 1
    for a, b in zip(t, t[1:]):
        c = c + 1 if a == b else 1
        if c >= 3:
            return False
    return True


def step(gid, acts, on, n, rest):
    """다음 블록(gid) 계산 때: → None 또는 {'rest': bool, 'left': 남은 블록(쉼일 때), 'n': n}"""
    gid = int(gid or 0)
    if on and _st['until'] > gid:
        return {'rest': True, 'left': _st['until'] - gid, 'n': int(n)}
    if short_only(acts, n):
        if on:
            _st['until'] = gid + int(rest)
            _save()
            return {'rest': True, 'left': int(rest), 'n': int(n)}
        return {'rest': False, 'left': 0, 'n': int(n)}
    return None


def reset():
    _st['until'] = 0
    _save()
