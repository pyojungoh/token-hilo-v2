"""최근 N열(끝난 줄) 흐름에 맞춰 꺾는 기준을 동적으로 잡는다 (시험용 제안).
- 최근 DYN_CUT_WINDOW 개 끝난 줄의 평균 길이를 '보통 끊기는 기준'으로 본다.
- 지금 진행 중 줄이 그 기준보다 짧으면 따라가기(같은 색), 기준에 닿거나 넘으면 꺾기(반대 색).
- 기준이 고정이 아니라 최근 흐름에 따라 계속 바뀐다.
color_flow: [(회차, 'RED'|'BLACK')] 오래된 → 최신."""
from config import DYN_CUT_MIN_RUNS, DYN_CUT_WINDOW

OPP = {'RED': 'BLACK', 'BLACK': 'RED'}


def _runs(colors):
    out = []
    for c in colors:
        if out and out[-1][0] == c:
            out[-1][1] += 1
        else:
            out.append([c, 1])
    return out


def read(color_flow):
    """→ {'thr': 기준, 'cur': 현재 줄 길이, 'pick': 색|None}."""
    colors = [c for _, c in (color_flow or [])]
    r = _runs(colors)
    if len(r) < DYN_CUT_MIN_RUNS + 1:
        return {'thr': None, 'cur': 0, 'pick': None}
    done = [x[1] for x in r[:-1]][-DYN_CUT_WINDOW:]
    if len(done) < DYN_CUT_MIN_RUNS:
        return {'thr': None, 'cur': 0, 'pick': None}
    thr = sum(done) / len(done)
    cur = r[-1][1]
    last = r[-1][0]
    if last not in ('RED', 'BLACK'):
        return {'thr': round(thr, 2), 'cur': cur, 'pick': None}
    pick = last if cur < thr else OPP[last]   # 기준 미만 따라가기, 이상 꺾기
    return {'thr': round(thr, 2), 'cur': cur, 'pick': pick}
