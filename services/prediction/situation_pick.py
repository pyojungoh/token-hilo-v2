"""상황 픽. 앞 구간에서 양쪽 다 유지된 칸만 메인 픽을 바꾼다.
퐁당이고 줄 높이 국면과 색 줄→정/꺽 영향이 같은 색이면 그 색.
줄 3개 이상이면 흐름 로테이션(색). 그 표가 없으면 덩어리·퐁당 모양.
줄 2개째면 정/꺽 줄 이어짐.
그 외, 표가 없는 판, 늦게 들어온 표는 메인 픽을 그대로 둔다.
votes: [{'name', 'color', 'late'?}, ...]  state: pong|line_2|line_3p|line_end|None  fallback: 메인 픽 색."""

_WHY = {
    'agree': '퐁당, 줄 높이 국면과 색 줄→정/꺽 영향이 같은 색',
    'rotation_color': '줄 3개 이상, 흐름 로테이션(색)',
    'chunk_shape': '줄 3개 이상, 덩어리·퐁당 모양',
    'match_run': '줄 2개째, 정/꺽 줄 이어짐',
}


def _on_time(votes):
    colors = {}
    for v in votes or []:
        if v.get('late') or v.get('color') not in ('RED', 'BLACK'):
            continue
        colors[v['name']] = v['color']
    return colors


def _from_rule(colors, state):
    if state == 'pong':
        a, b = colors.get('height_phase'), colors.get('run_impact')
        if a and a == b:
            return a, 'agree'
        return None, None
    if state == 'line_3p':
        for name in ('rotation_color', 'chunk_shape'):
            if colors.get(name):
                return colors[name], name
        return None, None
    if state == 'line_2':
        if colors.get('match_run'):
            return colors['match_run'], 'match_run'
        return None, None
    return None, None


def vote(ctx):
    """분석기 투표. 규칙이 없으면 보류한다. 종합 픽은 다른 분석기와 같이 최근 성적이 유리할 때만 이 표를 반영한다."""
    from services.prediction.analyzers import (
        chunk_shape, height_phase, match_run, rotation_color, run_impact_vote,
    )
    from services.prediction.situation import state_of

    state = state_of(ctx.color_flow)
    if state not in ('pong', 'line_2', 'line_3p'):
        return None, '이 상황에서는 보류'
    calls = {
        'pong': (('height_phase', height_phase), ('run_impact', run_impact_vote)),
        'line_2': (('match_run', match_run),),
        'line_3p': (('rotation_color', rotation_color), ('chunk_shape', chunk_shape)),
    }
    colors = {}
    for name, fn in calls[state]:
        color, _why = fn(ctx)
        if color in ('RED', 'BLACK'):
            colors[name] = color
        if state == 'line_3p' and colors.get('rotation_color'):
            break
    color, key = _from_rule(colors, state)
    if not color:
        return None, '이 상황에서는 보류'
    return color, _WHY[key]


def situation_pick(votes, state, fallback):
    color, key = _from_rule(_on_time(votes), state)
    pick = color or fallback
    return {
        'pick': pick,
        'replaced': color is not None,
        'same': pick == fallback,
        'why': _WHY.get(key, '메인 픽 유지'),
        'rule': key,
    }
