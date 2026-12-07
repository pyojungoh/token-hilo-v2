"""15장 그림을 매 판 본다.
지금 줄이 긴 줄을 붙이는지, 긴 줄을 떨어뜨린 직후인지,
퐁당과 줄이 번갈아 나오는지, 낮은 줄이 이어지는지 고른다.
앞뒤 성적이 같이 나은 흐름만 그 분석기 색을 메인 픽으로 쓴다.
cards 또는 색 목록은 오래된 → 최신. 화면의 15장만 쓴다."""
from config import BALANCE_WINDOW, FLOW_ASSIGN, RHYTHM_LONG, RHYTHM_LOW_MAX

KINDS = {
    'long_attach': '긴 줄 붙임',
    'long_drop': '긴 줄 떨어짐',
    'pong_line': '퐁당 줄 퐁당 줄',
    'low_chain': '낮은 줄 연속',
    'plain': '보통',
}
HELD = ('long_attach', 'pong_line', 'low_chain')
KO = {'RED': '빨강', 'BLACK': '검정'}


def _colors(cards):
    if not cards:
        return []
    if isinstance(cards[0], str):
        return [c for c in cards if c in ('RED', 'BLACK')]
    return [c.get('color') for c in cards if c.get('color') in ('RED', 'BLACK')]


def _runs(colors):
    out = []
    for color in colors:
        if out and out[-1]['color'] == color:
            out[-1]['length'] += 1
        else:
            out.append({'color': color, 'length': 1})
    return out


def _pong_line(runs):
    if len(runs) < 4:
        return False
    kinds = ['pong' if run['length'] == 1 else 'line' for run in runs[-4:]]
    return kinds in (['pong', 'line', 'pong', 'line'], ['line', 'pong', 'line', 'pong'])


def _picture(runs):
    """왼쪽이 최신. 긴 줄은 4 이상으로 적는다."""
    bits = []
    for run in reversed(runs):
        length = f"{run['length']}+" if run['length'] >= RHYTHM_LONG else str(run['length'])
        name = '빨' if run['color'] == 'RED' else '검'
        bits.append(f"{name}{length}")
    return '-'.join(bits)


def watch(cards):
    """→ {kind, label, why, picture, runs}. 15장이 안 되면 보통."""
    colors = _colors(cards)[-BALANCE_WINDOW:]
    if len(colors) < BALANCE_WINDOW:
        return {'kind': 'plain', 'label': KINDS['plain'], 'why': '15장이 아직 없음',
                'picture': '', 'runs': []}
    runs = _runs(colors)
    current = runs[-1]
    previous = runs[-2] if len(runs) > 1 else None
    if current['length'] >= RHYTHM_LONG:
        kind = 'long_attach'
    elif previous and previous['length'] >= RHYTHM_LONG and current['length'] == 1:
        kind = 'long_drop'
    elif _pong_line(runs):
        kind = 'pong_line'
    elif len(runs) >= 3 and all(run['length'] <= RHYTHM_LOW_MAX for run in runs[-3:]):
        kind = 'low_chain'
    else:
        kind = 'plain'
    picture = _picture(runs)
    why = f"15장 {picture} → {KINDS[kind]}"
    return {'kind': kind, 'label': KINDS[kind], 'why': why, 'picture': picture,
            'runs': [{'color': run['color'], 'length': run['length']} for run in runs]}


def _vote_color(votes, name):
    if isinstance(votes, dict):
        return votes.get(name)
    for vote in votes or []:
        if vote.get('name') == name:
            return vote.get('color')
    return None


def decide(info, votes, labels=None):
    """흐름에 앉힐 분석기가 색을 냈으면 그 색을 쓴다. 말이 없거나 성적이 갈리면 지금 픽을 유지한다."""
    labels = labels or {}
    info = dict(info or {})
    name = FLOW_ASSIGN.get(info.get('kind'))
    if not name:
        note = ' 앞뒤 성적이 갈려 지금 픽을 유지' if info.get('kind') in HELD else ''
        return {**info, 'use': False, 'analyzer': None, 'pick': None, 'why': (info.get('why') or '') + note}
    label = labels.get(name, name)
    color = _vote_color(votes, name)
    if color not in ('RED', 'BLACK'):
        return {**info, 'use': False, 'analyzer': name, 'pick': None,
                'why': f"{info.get('why')}. {label}이 말을 아껴 지금 픽을 유지"}
    return {**info, 'use': True, 'analyzer': name, 'pick': color,
            'why': f"{info.get('why')}. {label} {KO[color]}을 메인 픽으로 쓴다"}
