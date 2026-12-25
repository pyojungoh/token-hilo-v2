"""[사용자 요청 2026-12-25] 전환 그림 (덩어리↔퐁당): 덩어리와 약간 긴 퐁당이 번갈아 나오는 자리를 맞추는 채굴기.

그림 = 직전에 끝난 줄 K개의 길이 + 지금 진행 중인 줄 길이 (CAP 이상은 CAP 으로 묶음, 색 구분 없음).
  예: 5-1-1 = 덩어리(5+) 뒤 퐁당 시작, 1-1-2 = 퐁당 끝나고 새 줄 2장째, 1-1-1 = 퐁당 진행 중.
같은 그림이 최근 WINDOW 번 나왔을 때 다음 장이 '이어감(같은 색)'이었는지 '꺾임'이었는지 세서,
표본이 MIN_N 이상이고 한쪽이 MIN_RATE 이상으로 쏠릴 때만 그쪽으로 신호. 아니면 신호 없음(약승부 패스).

'그림 반복'(pictures.py)과 다른 점: 그림 길이를 고정(K=2)하고, 긴 줄 묶음을 5로 두어 덩어리를 따로 보며,
표본을 많이(12+) 요구하고 쏠림 기준은 낮게(62%) 둔다 — 지난 흐름(12-22~25): 날마다 51~55%, 최장 4~7.
조커는 색 흐름에서 이미 빠져 있다."""
from services.analysis.segments import runs


def key_at(lens, i, k, cap):
    """lens[:i] 가 끝난 줄들, lens[i] 가 '다음 장을 볼 줄'일 때의 그림 키. 모자라면 None.
    여기서는 '현재 줄 길이 L 에서 다음 장' 을 보므로, 줄 lens[i] 의 길이 L' 마다 1..L' 단계가 생긴다."""
    if i < k:
        return None
    return tuple(min(x, cap) for x in lens[i - k:i])


def predict(flow, k=2, cap=5, window=80, min_n=12, min_rate=0.62):
    """flow: [(회차, 'RED'|'BLACK')] 오름차순 → {pick: 'same'|'flip'|None, why, text, n, same, flip}."""
    rs = runs(flow)
    if len(rs) < k + 1:
        return {'pick': None, 'why': '구간 부족', 'text': '', 'n': 0, 'same': 0, 'flip': 0}
    done, cur = rs[:-1], rs[-1]
    L = cur['length']
    lens = [r['length'] for r in done]
    head = tuple(min(x, cap) for x in lens[-k:])
    cl = min(L, cap)
    text = '-'.join(f'{cap}+' if x >= cap else str(x) for x in head) + f'·{L}장째'
    # 과거의 같은 자리: 끝난 줄 j 의 길이가 L 이상이고(그 줄이 L장째를 지났고), 그 앞 k개 줄이 head 와 같을 때
    #   그 줄이 L 보다 길었으면 '이어감', 딱 L 에서 끝났으면 '꺾임'. (cap 묶음: L>=cap 이면 L 그대로 비교)
    # L 이 cap 이상이면(덩어리 진행 중) 과거 줄의 cap장째·cap+1장째… 를 전부 같은 자리로 묶어 센다 (표본을 모으기 위해)
    hits = []
    for j in range(k, len(lens)):
        if lens[j] < L:
            continue
        if tuple(min(x, cap) for x in lens[j - k:j]) != head:
            continue
        if L >= cap:
            hits.extend(lens[j] > s for s in range(cap, lens[j] + 1))
        else:
            hits.append(lens[j] > L)
    hits = hits[-window:]
    n = len(hits)
    same = sum(hits)
    flip = n - same
    if n < min_n:
        return {'pick': None, 'why': f'그림 [{text}] 표본 {n} < {min_n}', 'text': text, 'n': n, 'same': same, 'flip': flip}
    top = max(same, flip) / n
    why = f'그림 [{text}] 최근 {n}번: 이어감 {same} vs 꺾임 {flip}'
    if top < min_rate:
        return {'pick': None, 'why': why + ' → 쏠림 부족', 'text': text, 'n': n, 'same': same, 'flip': flip}
    return {'pick': 'same' if same > flip else 'flip', 'why': why, 'text': text, 'n': n, 'same': same, 'flip': flip}
