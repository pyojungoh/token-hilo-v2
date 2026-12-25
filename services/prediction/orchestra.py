"""지휘. 자리마다 분석기 하나를 앉히고, 그 색을 모아 메인 픽을 정한다.
자리: 색 줄, 정/꺽, 15장, 모양, 연구.
각 자리의 성적은 최근 50회를 최근 100회보다 크게 본다.
AI 가 앉힌 이름이 있고 최근 승률이 바닥 이상이면 그 분석기, 아니면 그 자리에서 최근 성적이 가장 좋은 분석기.
두 자리 이상이 색을 내고 한쪽으로 모이면 그 색이 픽이다."""
import json
import os

from config import (
    ORCHESTRA_AI_FLOOR, ORCHESTRA_ASK_RATE, ORCHESTRA_FILE, ORCHESTRA_GAP, ORCHESTRA_MID, ORCHESTRA_MIN_N,
    ORCHESTRA_BURST_EPISODES, ORCHESTRA_BURST_GAP, ORCHESTRA_BURST_WATCH, ORCHESTRA_MIN_RATE, ORCHESTRA_NEAR,
    ORCHESTRA_W_MID, ORCHESTRA_W_NEAR, SUPERVISOR_ASK,
)

SEATS = (
    ('color', '색 줄', ('color_run', 'color_pattern', 'chunk_shape', 'line_momentum', 'height_phase')),
    ('match', '정/꺽', ('match_run', 'match_pattern', 'run_impact', 'post_pong_match', 'rotation_match')),
    ('balance', '15장', ('balance_color',)),
    ('shape', '모양', ('picture_color', 'shape_both', 'shape_color', 'shape_match',
                     'group_color', 'group_match', 'post_pong_color', 'rotation_color', 'turn_picture')),
    ('research', '연구', ('ai_research',)),
)
KO = {'RED': '빨강', 'BLACK': '검정'}


def played_rate(past, n):
    """참여한 회차만. 표본이 반이 안 되면 None."""
    played = [p for p in past if p.get('hit') in (True, False) and not p.get('skip')]
    window = played[-n:]
    if len(window) < max(10, n // 2):
        return None
    return sum(1 for p in window if p['hit']) / len(window)


def loss_bursts(past, n=ORCHESTRA_BURST_WATCH, length=SUPERVISOR_ASK):
    """최근 참여 n판 안에서, 연패가 length 에 닿은 횟수. 한 번 길게 진 것은 한 번으로 센다."""
    played = [p for p in past if p.get('hit') in (True, False) and not p.get('skip')][-n:]
    episodes = cur = 0
    for p in played:
        if p.get('hit'):
            cur = 0
        else:
            cur += 1
            if cur == length:
                episodes += 1
    return episodes


def should_ask(rate, rounds_since_roster, lose_streak, streak_asked=False, bursts=0):
    """최근 승률이 낮거나, 3연패 이상인데 이번 연패에서는 아직 안 물었거나,
    최근 30판에 3연패가 반복되면 더 짧은 간격으로 자리를 다시 묻는다."""
    gap = ORCHESTRA_BURST_GAP if bursts >= ORCHESTRA_BURST_EPISODES else ORCHESTRA_GAP
    bad = rate is not None and rate < ORCHESTRA_ASK_RATE and rounds_since_roster >= gap
    repeating = bursts >= ORCHESTRA_BURST_EPISODES and rounds_since_roster >= gap and not streak_asked
    return bad or repeating or (lose_streak >= SUPERVISOR_ASK and not streak_asked)


def _vote_map(votes):
    if isinstance(votes, dict):
        return votes
    return {v['name']: v.get('color') for v in (votes or []) if v.get('name')}


def _rates(past, name):
    """(최근 50 가중 승률, 표본 수). 표본이 적으면 None."""
    hits = []
    for p in past:
        color = _vote_map(p.get('votes')).get(name)
        actual = p.get('actual')
        if color in ('RED', 'BLACK') and actual in ('RED', 'BLACK'):
            hits.append(color == actual)
    if not hits:
        return None
    def lean(rows):
        return sum(rows) / len(rows) if rows else None
    near, mid = hits[-ORCHESTRA_NEAR:], hits[-ORCHESTRA_MID:]
    parts = []
    if len(near) >= ORCHESTRA_MIN_N and lean(near) is not None:
        parts.append((ORCHESTRA_W_NEAR, lean(near), len(near)))
    if len(mid) >= ORCHESTRA_MIN_N and lean(mid) is not None:
        parts.append((ORCHESTRA_W_MID, lean(mid), len(mid)))
    if not parts:
        return None
    weight = sum(w for w, _, _ in parts)
    return sum(w * r for w, r, _ in parts) / weight, max(n for _, _, n in parts)


def _best(past, pool):
    ranked = []
    for name in pool:
        stat = _rates(past, name)
        if not stat or stat[0] < ORCHESTRA_MIN_RATE:
            continue
        ranked.append((stat[0], stat[1], name))
    if not ranked:
        return None
    ranked.sort(reverse=True)
    rate, n, name = ranked[0]
    return name, rate, n


def _assigned(past, pool, roster_name, votes):
    """AI 배치가 아직 쓸 만하면 그 이름. 최근 승률이 바닥 아래면 None."""
    if roster_name not in pool or votes.get(roster_name) not in ('RED', 'BLACK'):
        return None
    stat = _rates(past, roster_name)
    if stat and stat[0] < ORCHESTRA_AI_FLOOR:
        return None
    if not stat:
        return roster_name, None, 0
    return roster_name, stat[0], stat[1]


def weak_roster(past, roster):
    """배치된 이름 중 최근 성적이 바닥 아래인 자리. 통계로 갈아탄 자리는 여기 안 나온다."""
    chosen = (roster or {}).get('seats') or {}
    titles = {key: title for key, title, _ in SEATS}
    pools = {key: pool for key, _, pool in SEATS}
    out = []
    for key, name in chosen.items():
        if name not in pools.get(key, ()):
            continue
        stat = _rates(past, name)
        if not stat or stat[0] >= ORCHESTRA_AI_FLOOR:
            continue
        out.append({'seat': key, 'title': titles.get(key, key), 'name': name,
                    'rate': round(stat[0], 4), 'n': stat[1]})
    return out


def play(votes, past, roster=None, labels=None):
    """→ {pick, seats, why} 또는 색이 안 모이면 pick 은 None."""
    labels = labels or {}
    wanted = _vote_map(votes)
    chosen = (roster or {}).get('seats') or {}
    seats = []
    for key, title, pool in SEATS:
        picked = _assigned(past, pool, chosen.get(key), wanted) or _best(past, pool)
        if not picked:
            continue
        name, rate, n = picked
        color = wanted.get(name)
        if color not in ('RED', 'BLACK'):
            continue
        seats.append({'seat': key, 'title': title, 'name': name, 'label': labels.get(name, name),
                      'color': color, 'rate': None if rate is None else round(rate, 4), 'n': n,
                      'source': 'ai' if chosen.get(key) == name else 'live'})
    colors = [s['color'] for s in seats]
    if len(colors) < 2 or colors.count('RED') == colors.count('BLACK'):
        pick = None
    else:
        pick = 'RED' if colors.count('RED') > colors.count('BLACK') else 'BLACK'
    bits = [f"{s['title']} {s['label']} {KO[s['color']]}" for s in seats]
    why = '지휘: ' + ' · '.join(bits) if bits else '지휘: 앉힐 분석기가 없음'
    if pick:
        why += f" → {KO[pick]}"
    else:
        why += '. 색이 갈리거나 자리가 부족해 다른 방식을 유지'
    return {'pick': pick, 'seats': seats, 'why': why}


def load_roster(path=ORCHESTRA_FILE):
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    seats = data.get('seats') if isinstance(data, dict) else None
    if not isinstance(seats, dict):
        return None
    return {'seats': {str(k): str(v) for k, v in seats.items()},
            'reason': data.get('reason') or '', 'gameID': data.get('gameID') or 0}


def save_roster(roster, path=ORCHESTRA_FILE):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(roster, f, ensure_ascii=False)
