"""늘어나는 색이 있을 때, 반대색이 줄 버릇이면 막 바뀐 그 줄을 탄다.

낱개로만 끼는 버릇은 앞에서 덜 맞아 넣지 않는다.
최근 구간만 본다 (시계가 밀리지 않게).
"""
from config import BALANCE_GROW_HISTORY, BALANCE_OPP_LINE_EDGE, BALANCE_OPP_LOOK
from services.analysis.balance import state_at
from services.analysis.segments import runs

KO = {'RED': '빨강', 'BLACK': '검정'}


def _opp_lengths(colors, grow, look):
    rs = runs([(i, c) for i, c in enumerate(colors) if c in ('RED', 'BLACK')])
    if len(rs) < 2:
        return []
    done = rs[:-1]
    return [r['length'] for r in done if r['value'] != grow][-look:]


def decide(colors):
    """colors = 대상 회차 직전 카드 색 (오래된 → 최신). → {pick, why, ...} 또는 None."""
    colors = (colors or [])[-BALANCE_GROW_HISTORY:]
    st = state_at(colors, len(colors))
    if not st:
        return None
    grow = st.get('grow')
    run = st.get('run_color')
    n = st.get('run_len') or 0
    if grow not in ('RED', 'BLACK') or run not in ('RED', 'BLACK'):
        return None
    if run == grow or n != 1:
        return None
    lenses = _opp_lengths(colors, grow, BALANCE_OPP_LOOK)
    if len(lenses) < 3:
        return None
    singles = sum(1 for x in lenses if x == 1)
    lines = sum(1 for x in lenses if x >= 2)
    if lines < singles + BALANCE_OPP_LINE_EDGE:
        return None
    return {
        'pick': run,
        'grow': grow,
        'run_len': n,
        'opp_lines': lines,
        'opp_singles': singles,
        'why': (f'15장에서 {KO[grow]}이 늘어나는 중이지만 '
                f'반대 {KO[run]}은 줄 버릇({lines}줄·{singles}낱개)이라 '
                f'막 바뀐 {KO[run]} 줄을 따라감'),
    }
