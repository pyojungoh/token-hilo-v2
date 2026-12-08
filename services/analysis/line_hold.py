"""줄이 이어지는 국면에서 진행 중 줄이 이미 길면 지금 색.

끝난 줄이 줄 위주인데 지금 줄도 어느 정도 붙었으면, 꺾는 픽을 지금 색으로 덮는다.
cards 는 대상 회차 직전, 오래된 → 최신.
"""
from config import LINE_HOLD_LOOK, LINE_HOLD_MIN_DONE, LINE_HOLD_NEED, LINE_HOLD_RUN
from services.analysis.flows import color_flow
from services.analysis.segments import runs

KO = {'RED': '빨강', 'BLACK': '검정'}
_PLAIN = {'pick': None, 'why': ''}


def read(cards):
    """줄 국면 + 진행 중 줄이 LINE_HOLD_RUN 이상이면 지금 색. 아니면 pick 은 None."""
    rs = runs(color_flow(cards or []))
    if len(rs) < 2:
        return dict(_PLAIN)
    done, cur = rs[:-1], rs[-1]
    if cur['length'] < LINE_HOLD_RUN or cur['value'] not in ('RED', 'BLACK'):
        return dict(_PLAIN)
    lengths = [r['length'] for r in done[-LINE_HOLD_LOOK:]]
    if len(done) < LINE_HOLD_MIN_DONE:
        return dict(_PLAIN)
    lined = sum(1 for n in lengths if n >= 2)
    if lined < LINE_HOLD_NEED:
        return dict(_PLAIN)
    color = cur['value']
    why = (f"줄이 이어지는 날이라 지금 {KO[color]} {cur['length']}개째를 "
           f"꺾지 않고 따라감")
    return {'pick': color, 'why': why, 'run': cur['length'], 'lined': lined}
