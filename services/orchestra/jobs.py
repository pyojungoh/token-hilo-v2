"""이번 판의 명령 하나.
자리재배치가 연구보다 먼저다. 둘 다 아니면 쉼, 아니면 연주.
LLM 은 자리재배치·연구일 때만 부른다."""
from config import CYCLE_NEED, SKIP_MAX_RATE
from services.prediction.orchestra import should_ask


def _research_why(weak, retired):
    bits = []
    for seat in weak or []:
        bits.append(f"{seat['title']} {seat['name']} 최근 {round(seat['rate'] * 100)}%")
    for why in (retired or {}).values():
        bits.append(str(why))
    return ' · '.join(bits)


def choose(skip, ask, weak, retired, research_ready, busy=False, brief='', regime=None, seek=False):
    """→ {'name', 'why'}. ask 는 자리재배치 조건(낮은 승률, 3연패, 또는 최근 30판의 연패 반복).
    seek 는 연패 다음 한 번 승이 CYCLE_NEED 번 반복된 때."""
    if seek:
        return {'name': '자리재배치', 'why': f'연패 다음 한 번 승이 {CYCLE_NEED}번 반복되어 방법을 찾음'}
    if ask:
        return {'name': '자리재배치', 'why': '최근 승률이 낮거나 3연패, 또는 연패가 반복됨'}
    if busy and brief:
        return {'name': '연구', 'why': brief}
    sensed = regime or {}
    if research_ready and sensed.get('name') == '규칙':
        return {'name': '연구', 'why': sensed.get('why') or '반복되는 그림'}
    if research_ready and (weak or retired):
        return {'name': '연구', 'why': _research_why(weak, retired) or '약한 자리'}
    if skip:
        return {'name': '쉼', 'why': f'비슷한 과거 판의 적중률이 {round(SKIP_MAX_RATE * 100)}% 미만'}
    return {'name': '연주', 'why': '자리 표가 모인 색으로 친다'}


def from_context(ctx, retired, research_ready, busy=False, brief=''):
    """tracker.command_context() 와 연구 쪽 상태로 명령을 고른다."""
    ctx = ctx or {}
    seek = (ctx.get('cycles') or 0) >= CYCLE_NEED
    ask = should_ask(ctx.get('rate'), ctx.get('since') or 0, ctx.get('streak') or 0,
                     bool(ctx.get('streak_asked')), ctx.get('bursts') or 0)
    return choose(bool(ctx.get('skip')), ask, ctx.get('weak') or [], retired or {},
                  research_ready, busy, brief, ctx.get('regime'), seek)
