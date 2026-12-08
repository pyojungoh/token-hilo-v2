"""15장에서 늘어나는 색 줄이 이어지면 그 색으로 덮는다.

가운데(밸런스 유지)는 덮지 않는다. 모양·그림 쪽에 맡긴다.
긴 전체 기록을 매번 훑으면 결과 수집이 밀려 시계가 어긋나니, 최근 구간만 본다.
"""
from config import BALANCE_GROW_HISTORY
from services.analysis.balance import state_at

KO = {'RED': '빨강', 'BLACK': '검정'}


def decide(colors):
    """colors = 대상 회차 직전 카드 색 (오래된 → 최신). → {pick, why, mode} 또는 None."""
    colors = (colors or [])[-BALANCE_GROW_HISTORY:]
    st = state_at(colors, len(colors))
    if not st:
        return None
    if st.get('mode') != 'keep':
        return None
    pick = st.get('pick')
    grow = st.get('grow')
    run = st.get('run_color')
    if pick not in ('RED', 'BLACK') or grow not in ('RED', 'BLACK'):
        return None
    if run != grow or pick != grow:
        return None
    n = st.get('run_len') or 0
    return {
        'pick': pick,
        'mode': 'keep',
        'grow': grow,
        'run_len': n,
        'why': (f'15장에서 {KO[grow]}이 늘어나는 중이고 '
                f'지금 {KO[grow]} 줄 {n}장째라 그 색을 따라감'),
    }
