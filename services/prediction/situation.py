"""지금 상황 구분 (카드 색 흐름 기준). 분석기마다 잘 맞는 상황이 달라서 상황별 승률을 따로 본다."""
from services.analysis.segments import runs

STATES = {
    'pong': '퐁당 중',
    'line_end': '줄 끝난 뒤 1개째',
    'line_2': '줄 2개째',
    'line_3p': '줄 3개 이상',
}


def state_of(color_flow):
    rs = runs(color_flow)
    if not rs:
        return None
    cur = rs[-1]
    if cur['length'] >= 3:
        return 'line_3p'
    if cur['length'] == 2:
        return 'line_2'
    if len(rs) >= 2 and rs[-2]['length'] >= 2:
        return 'line_end'
    return 'pong'
