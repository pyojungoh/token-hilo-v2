"""퐁당이 긴 줄로 막 바뀌면 진행 중인 줄은 지금 색.

끝난 줄만 본다. 바로 앞 6줄은 한 장이 많고, 방금 끝난 줄 하나를 빼면 두 창이 같은 흐름이었다.
그 줄이 들어간 최근 6줄은 긴 줄이 한 장보다 많다.
cards 는 대상 회차 직전, 오래된 → 최신.
"""
from config import FLOW_EXIT_CHOP_NEED, FLOW_EXIT_LONG, FLOW_EXIT_LONG_NEED, FLOW_EXIT_WINDOW
from services.analysis.flows import color_flow
from services.analysis.segments import runs

KO = {'RED': '빨강', 'BLACK': '검정'}
_PLAIN = {'pick': None, 'why': ''}


def _regime(lengths):
    long = sum(1 for n in lengths if n >= FLOW_EXIT_LONG)
    one = sum(1 for n in lengths if n == 1)
    if long >= FLOW_EXIT_LONG_NEED and long > one:
        return 'line'
    if one >= FLOW_EXIT_CHOP_NEED and one > long:
        return 'chop'
    return 'mix'


def read(cards):
    """막 긴 줄로 바뀐 진행 중 색. 아니면 pick 은 None."""
    rs = runs(color_flow(cards or []))
    if len(rs) < FLOW_EXIT_WINDOW * 2 + 2:
        return dict(_PLAIN)
    done = [r['length'] for r in rs[:-1]]
    if len(done) < FLOW_EXIT_WINDOW * 2 + 1:
        return dict(_PLAIN)
    new = _regime(done[-FLOW_EXIT_WINDOW:])
    old = _regime(done[-FLOW_EXIT_WINDOW * 2:-FLOW_EXIT_WINDOW])
    prev = done[:-1]
    prev_new = _regime(prev[-FLOW_EXIT_WINDOW:])
    prev_old = _regime(prev[-FLOW_EXIT_WINDOW * 2:-FLOW_EXIT_WINDOW])
    if not (prev_new == prev_old and new == 'line' and old == 'chop'):
        return dict(_PLAIN)
    color = rs[-1]['value']
    why = f"퐁당이 긴 줄로 막 바뀌어 지금 {KO[color]}을 따라감"
    return {'pick': color, 'why': why}
