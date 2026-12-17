"""카드 그래프 ↔ 정/꺽 그래프가 서로 영향을 주는 것처럼 보였던 상황 3가지 (기록용 분석기).

정/꺽 = 지금 카드 색이 15회차 전 카드 색과 같으면 정, 다르면 꺽. 다음 판 정/꺽을 고르면
15회차 전 카드 색으로 레드/블랙 픽이 바로 나온다. 조사(최근 약 4,900장) 때 수치:
  x_cm   카드·정꺽 둘 다 2장+ 줄 → 카드만 꺾임        → 다음 판 정꺽도 꺾임   56% (295번)
  x_lm   카드 긴 줄(4장+) 이어짐 + 정꺽 방금 퐁당 꺾임 → 다음 판 정꺽 이어짐 57% (141번)
  x_pm   카드 퐁당 + 정꺽 긴 줄(3장+)에서 둘 다 꺾임   → 다음 판 정꺽 또 꺾임 56% (130번)
여러 상황을 한꺼번에 뒤져 찾은 것이라 우연일 수 있다 → 실제로 쌓이는 OX 로 확인한다."""

KEYS = ['x_cm', 'x_lm', 'x_pm']
LABELS = {'x_cm': '카드꺾임→정꺽꺾임', 'x_lm': '긴줄+정꺽퐁당→정꺽이어짐',
          'x_pm': '카드퐁당+정꺽긴줄→정꺽꺾임'}
_OPP = {'RED': 'BLACK', 'BLACK': 'RED'}


def _pick(C, M, t, c15):
    """t = 마지막으로 아는 카드 위치. 다음 판 픽 3개 (색 또는 None)."""
    out = [None, None, None]
    if t < 3 or c15 not in ('RED', 'BLACK') or None in (M[t], M[t - 1], M[t - 2]):
        return out

    def color_for(want_m):
        return c15 if want_m else _OPP[c15]

    cb = C[t] != C[t - 1]
    mb = M[t] != M[t - 1]
    # x_cm: 둘 다 2장+ 줄이던 중 카드만 꺾임 → 정꺽 꺾임
    if cb and not mb and C[t - 1] == C[t - 2] and M[t - 1] == M[t - 2]:
        out[0] = color_for(not M[t])
    # x_lm: 카드 4장+ 줄 이어짐 + 정꺽 퐁당(직전 줄 1개)에서 또 꺾임 → 정꺽 이어짐
    if (not cb and C[t - 1] == C[t - 2] == C[t - 3] and mb and M[t - 1] != M[t - 2]):
        out[1] = color_for(M[t])
    # x_pm: 카드 퐁당(직전 줄 1개)에서 꺾임 + 정꺽 3장+ 줄에서 꺾임 → 정꺽 또 꺾임
    if (cb and C[t - 1] != C[t - 2] and mb and M[t - 3] is not None
            and M[t - 1] == M[t - 2] == M[t - 3]):
        out[2] = color_for(not M[t])
    return out


def cross_picks(colored, next_gid=None):
    """colored(조커 뺀 회차 오름차순) → 회차별 [x_cm, x_lm, x_pm] 픽 목록, 다음 회차 픽."""
    col = {r.get('gameID'): r['actual'] for r in colored}
    G = [r.get('gameID') for r in colored]
    C = [r['actual'] for r in colored]
    M = []
    for g, c in zip(G, C):
        c15 = col.get((g or 0) - 15)
        M.append((c == c15) if c15 in ('RED', 'BLACK') else None)
    rows = []
    for i in range(len(C)):
        rows.append(_pick(C, M, i - 1, col.get((G[i] or 0) - 15)) if i >= 1 else [None, None, None])
    now = [None, None, None]
    if C and next_gid:
        now = _pick(C, M, len(C) - 1, col.get(next_gid - 15))
    return rows, now
