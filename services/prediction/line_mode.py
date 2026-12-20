"""[사용자 규칙] 긴 줄 모드 (조합% 자동 전환에 붙음): 긴 줄이 많을 땐 정상(리시버 OFF)이 긴 연패가 적었음.
켜짐: 직전 n장 중 4장 이상 줄에 속한 카드가 pct 이상
바로 꺼짐: 직전 3장이 번갈아(퐁당 진행 중) 이거나, 최근 recent장 안에 4장 이상 줄이 하나도 없음."""


def _runs(cs):
    out, c = [], 1
    for a, b in zip(cs, cs[1:]):
        if a == b:
            c += 1
        else:
            out.append(c)
            c = 1
    if cs:
        out.append(c)
    return out


def state(acts, n=30, pct=0.40, recent=15):
    """acts: 'RBRR…' (오래된 것 → 최근). → (긴 줄 모드인가, 긴 줄 카드 비율, 이유)"""
    acts = acts or ''
    if len(acts) < n:
        return False, None, '판 부족'
    win = acts[-n:]
    ratio = sum(r for r in _runs(win) if r >= 4) / n
    if ratio < pct:
        return False, ratio, f'긴 줄 {round(ratio * 100)}%'
    last3 = acts[-3:]
    if len(last3) == 3 and last3[0] != last3[1] and last3[1] != last3[2]:
        return False, ratio, '퐁당 나옴 → 해제'
    if not any(r >= 4 for r in _runs(acts[-recent:])):
        return False, ratio, f'최근 {recent}장에 긴 줄 없음 → 해제'
    return True, ratio, f'긴 줄 많음 ({n}장 중 {round(ratio * 100)}%)'
