"""복사구간 감시 (시험용, 메인 픽에는 쓰지 않는다).
최근 COPY_LEN장 색 배열이 과거(최근 COPY_LOOKBACK장)에서 똑같이 나온 지점을 찾아,
그때 '바로 다음 장'이 어느 색이었는지 모은다. COPY_MIN_N번 이상이고 COPY_SHARE 이상 한쪽으로
쏠렸으면 그 색을 '복사 픽'으로 적어 둔다. 기록만 쌓고 나중에 적중률을 따로 센다.
color_flow: [(회차, 'RED'|'BLACK')] 오래된 → 최신."""
from config import COPY_LEN, COPY_LOOKBACK, COPY_MIN_N, COPY_SHARE


def read(color_flow):
    """→ {'key': 'RRBRB..', 'n': 과거 일치 수, 'share': 쏠림, 'pick': 'RED'|'BLACK'|None}."""
    colors = [c for _, c in (color_flow or [])]
    if len(colors) < COPY_LEN + 1:
        return {'key': None, 'n': 0, 'share': None, 'pick': None}
    key = tuple(colors[-COPY_LEN:])
    start = max(0, len(colors) - COPY_LOOKBACK)
    nxt = {'RED': 0, 'BLACK': 0}
    # 과거 지점 i 에서 colors[i-COPY_LEN+1 .. i] == key 이면 colors[i+1] 이 '다음 장'
    for i in range(start + COPY_LEN - 1, len(colors) - 1):
        if tuple(colors[i - COPY_LEN + 1:i + 1]) == key:
            c = colors[i + 1]
            if c in nxt:
                nxt[c] += 1
    n = nxt['RED'] + nxt['BLACK']
    key_str = ''.join('R' if c == 'RED' else 'B' for c in key)
    if n < COPY_MIN_N:
        return {'key': key_str, 'n': n, 'share': None, 'pick': None}
    top = 'RED' if nxt['RED'] >= nxt['BLACK'] else 'BLACK'
    share = nxt[top] / n
    if share < COPY_SHARE:
        return {'key': key_str, 'n': n, 'share': round(share, 2), 'pick': None}
    return {'key': key_str, 'n': n, 'share': round(share, 2), 'pick': top}
