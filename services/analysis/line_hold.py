"""줄이 이어지는 국면에서 진행 중 줄이 이미 길면 지금 색.

최근 끝난 칸의 줄·퐁당 개수를 세고, 줄이 우세한데 지금 줄도 이미 길면
꺾는 픽을 지금 색으로 덮는다. 개수는 픽이 없어도 화면에 보여 준다.
cards 는 대상 회차 직전, 오래된 → 최신.
"""
from config import LINE_HOLD_LOOK, LINE_HOLD_MIN_DONE, LINE_HOLD_NEED, LINE_HOLD_RUN
from services.analysis.flows import color_flow
from services.analysis.segments import runs

KO = {'RED': '빨강', 'BLACK': '검정'}


def _counts(done):
    lengths = [r['length'] for r in done[-LINE_HOLD_LOOK:]]
    line_n = sum(1 for n in lengths if n >= 2)
    pong_n = sum(1 for n in lengths if n == 1)
    return line_n, pong_n, len(lengths)


def read(cards):
    """→ {pick, why, line_n, pong_n, look, run}. pick 은 줄 우세·긴 줄일 때만."""
    rs = runs(color_flow(cards or []))
    if len(rs) < 2:
        return {'pick': None, 'why': '', 'line_n': 0, 'pong_n': 0, 'look': 0, 'run': 0}
    done, cur = rs[:-1], rs[-1]
    line_n, pong_n, look = _counts(done)
    run = cur['length'] if cur.get('value') in ('RED', 'BLACK') else 0
    base = {'pick': None, 'why': '', 'line_n': line_n, 'pong_n': pong_n, 'look': look, 'run': run}
    if cur['value'] not in ('RED', 'BLACK'):
        return base
    if run < LINE_HOLD_RUN or len(done) < LINE_HOLD_MIN_DONE or line_n < LINE_HOLD_NEED:
        base['why'] = f"최근 끝난 칸 줄 {line_n} · 퐁당 {pong_n}"
        return base
    color = cur['value']
    why = (f"최근 끝난 칸 줄 {line_n} · 퐁당 {pong_n}. "
           f"줄이 이어지는 날이라 지금 {KO[color]} {run}개째를 꺾지 않고 따라감")
    return {'pick': color, 'why': why, 'line_n': line_n, 'pong_n': pong_n, 'look': look, 'run': run}
