"""[사용자 규칙] 줄 역배팅 쉼: 같은 색이 k장 이상 이어지는 줄이 진행 중인데
종합 픽이 그 줄을 끊는 쪽(반대 색)이면, 그 줄이 끝날 때까지 쉰다. 정상·리시버 모두."""


def line_now(acts):
    """acts: 'R'/'B' 문자열(오래된 것 → 최근). → (지금 줄 길이, 줄 색 'RED'/'BLACK' 또는 None)"""
    acts = acts or ''
    if not acts:
        return 0, None
    last = acts[-1]
    n = 0
    for ch in reversed(acts):
        if ch == last:
            n += 1
        else:
            break
    return n, ('RED' if last == 'R' else 'BLACK' if last == 'B' else None)


def against(pick, acts, k):
    """픽이 k장 이상 줄의 반대 색이면 (True, 줄 길이, 줄 색)."""
    n, color = line_now(acts)
    if pick in ('RED', 'BLACK') and color and n >= int(k) and pick != color:
        return True, n, color
    return False, n, color


def long_line(acts, k, after=0):
    """[사용자 규칙 2026-12-23] 장줄 쉼: 같은 색 k장 이상 줄이 이어지는 동안은 줄을 타든 꺾든 안 걸고,
    그 줄이 끝난 뒤 after장(교차 구간)까지 더 쉰다. 조커는 acts 에 없으므로 셈에서 빠진다.
    → None 또는 {'kind': 'line'|'after', 'n': 줄 길이, 'color': 'RED'/'BLACK', 'left': 남은 장(after 일 때)}"""
    acts = acts or ''
    k = int(k or 0)
    after = max(0, int(after or 0))
    if k < 2 or not acts:
        return None
    j = len(acts)
    d = 0                                  # 가장 최근 장줄이 끝난 뒤 나온 장 수
    while j > 0:
        c = acts[j - 1]
        m = 0
        while j - m > 0 and acts[j - 1 - m] == c:
            m += 1
        color = 'RED' if c == 'R' else 'BLACK' if c == 'B' else None
        if m >= k and color:
            if d == 0:
                return {'kind': 'line', 'n': m, 'color': color, 'left': None}
            if d <= after:
                return {'kind': 'after', 'n': m, 'color': color, 'left': after - d + 1}
            return None
        d += m
        j -= m
        if d > after:
            return None
    return None
