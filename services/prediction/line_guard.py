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
