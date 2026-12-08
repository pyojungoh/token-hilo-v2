"""15장을 먼저 보고 30장까지 넓혀 흐름을 본다.

뒤쪽(더 예전 15장)이 긴 줄 흐름이었는데 앞 15장이 짧은 줄이나 짧은 퐁당으로
바뀌면, 그 구간은 지금 색을 탄다.
cards 는 대상 회차 직전, 오래된 → 최신.
"""
from config import WIDE_FLOW_FAR, WIDE_FLOW_LONG, WIDE_FLOW_LOOK, WIDE_FLOW_LOW, WIDE_FLOW_NEAR
from services.analysis.flows import color_flow
from services.analysis.segments import runs

KO = {'RED': '빨강', 'BLACK': '검정'}
REGIME_KO = {'long': '긴 줄', 'short': '짧은 줄', 'pong': '짧은 퐁당', 'mix': '섞임', 'empty': '없음'}
_PLAIN = {'pick': None, 'why': '', 'near': None, 'far': None}


def _finished_lens(colors):
    rs = runs([(i, c) for i, c in enumerate(colors)])
    if len(rs) < 2:
        return [], rs[-1] if rs else None
    return [r['length'] for r in rs[:-1]], rs[-1]


def _regime(lens):
    if not lens:
        return 'empty'
    long_n = sum(1 for n in lens if n >= WIDE_FLOW_LONG)
    one_n = sum(1 for n in lens if n == 1)
    low_n = sum(1 for n in lens if n <= WIDE_FLOW_LOW)
    need = max(2, (len(lens) + 1) // 2)
    if long_n >= need and long_n > one_n:
        return 'long'
    if one_n >= need and one_n >= long_n:
        return 'pong'
    if low_n >= need:
        return 'short'
    return 'mix'


def read(cards):
    """긴 줄 → 짧은 줄·퐁당이면 지금 색. 아니면 pick 은 None."""
    colors = [c for _gid, c in color_flow(cards or [])]
    if len(colors) < WIDE_FLOW_FAR:
        return dict(_PLAIN)
    near = colors[-WIDE_FLOW_NEAR:]
    older = colors[-WIDE_FLOW_FAR:-WIDE_FLOW_NEAR]
    f_near, cur = _finished_lens(near)
    f_old, _ = _finished_lens(older)
    if not cur:
        return dict(_PLAIN)
    r_near = _regime(f_near[-WIDE_FLOW_LOOK:])
    r_old = _regime(f_old[-WIDE_FLOW_LOOK:])
    if r_old != 'long' or r_near not in ('short', 'pong'):
        return {
            'pick': None,
            'why': f"30장 흐름 예전 {REGIME_KO[r_old]} · 최근 {REGIME_KO[r_near]}",
            'near': r_near,
            'far': r_old,
        }
    color = cur['value']
    why = (f"30장으로 넓혀 봄. 예전 15장은 {REGIME_KO[r_old]}인데 "
           f"최근 15장은 {REGIME_KO[r_near]}라 지금 {KO[color]}을 따라감")
    return {'pick': color, 'why': why, 'near': r_near, 'far': r_old}
