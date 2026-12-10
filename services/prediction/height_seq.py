"""줄높이배열 감시 (시험용, 메인 픽에는 쓰지 않는다).
끝난 줄 높이 HSEQ_K개가 등차수열(예: 3,4,5 또는 5,4,3)을 이루면 다음 줄 예상 높이를 구하고,
지금 진행 중인 줄이 그 높이에 아직 못 미치면 '따라가기', 도달·초과면 '꺾기'를 적어 둔다.
기록만 쌓고 나중에 적중률을 따로 센다. color_flow: [(회차, 'RED'|'BLACK')] 오래된 → 최신."""
from config import HSEQ_K, HSEQ_MAX
from services.analysis.segments import runs

OPP = {'RED': 'BLACK', 'BLACK': 'RED'}


def read(color_flow):
    """→ {'seq': 끝난 줄 높이들, 'exp': 다음 예상 높이, 'cur': 현재 줄 높이, 'pick': 색|None}."""
    flow = list(color_flow or [])
    rs = runs(flow)
    none = {'seq': None, 'exp': None, 'cur': None, 'pick': None}
    if len(rs) < HSEQ_K + 1:
        return none
    cur = rs[-1]
    cur_len = cur['length']
    last = cur['value']
    heights = [r['length'] for r in rs[-HSEQ_K - 1:-1]]
    diffs = [heights[i + 1] - heights[i] for i in range(len(heights) - 1)]
    if len(set(diffs)) != 1 or diffs[0] == 0:   # 등차 아니거나 평평하면 신호 아님
        return {'seq': heights, 'exp': None, 'cur': cur_len, 'pick': None}
    exp = heights[-1] + diffs[0]
    if exp < 1 or exp > HSEQ_MAX:
        return {'seq': heights, 'exp': exp, 'cur': cur_len, 'pick': None}
    # 지금 줄이 예상보다 짧으면 더 간다(따라가기), 도달·초과면 끊긴다(꺾기)
    pick = last if cur_len < exp else OPP.get(last)
    return {'seq': heights, 'exp': exp, 'cur': cur_len, 'pick': pick}
