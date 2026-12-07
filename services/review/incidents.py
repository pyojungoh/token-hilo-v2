"""연패 구간 찾기: 메인 픽(참여 회차, 쉰 회차는 건너뜀)이 REVIEW_ANALYZE_STREAK 번 이상 연속으로 틀린 구간.
구간마다 틀린 회차의 모양·예측 방향·실제 방향·틀린 유형을 모은다. records_asc = 회차 오름차순 예측 기록."""
from collections import Counter

from config import REVIEW_ANALYZE_STREAK
from services.prediction.situation import STATES
from services.review.memory import DIR_TEXT
from services.review.shape import direction, label

PICK_TEXT = {'same': '유지', 'flip': '꺾음'}


def _round(r):
    shape = r.get('shape') or {}
    pd, ad = direction(r.get('pick'), r.get('last_color')), direction(r.get('actual'), r.get('last_color'))
    kind = (f"{STATES.get(shape.get('state'), '-')}에서 {PICK_TEXT.get(pd, '-')} 예측 → 실제 {DIR_TEXT.get(ad, '-')}"
            if shape else '모양 정보 없음')
    return {'gameID': r['gameID'], 'pick': r.get('pick'), 'actual': r.get('actual'),
            'method': 'intervene' if r.get('method') == 'intervene' else (r.get('final') or {}).get('method'),
            'pick_dir': pd, 'act_dir': ad, 'shape': shape or None, 'label': label(shape), 'kind': kind}


def _incident(group, ongoing):
    rounds = [_round(r) for r in group]
    kinds = Counter(x['kind'] for x in rounds).most_common()
    return {'id': str(group[0]['gameID']), 'from': group[0]['gameID'], 'to': group[-1]['gameID'],
            'length': len(group), 'ongoing': ongoing, 'rounds': rounds,
            'kinds': [{'kind': k, 'n': n} for k, n in kinds]}


def build(records_asc):
    played = [r for r in records_asc if r.get('hit') is not None and not r.get('skip')]
    out, cur = [], []
    for r in played:
        if r['hit']:
            if len(cur) >= REVIEW_ANALYZE_STREAK:
                out.append(_incident(cur, False))
            cur = []
        else:
            cur.append(r)
    if len(cur) >= REVIEW_ANALYZE_STREAK:
        out.append(_incident(cur, True))
    return out


def nearby_rounds(records_asc, start_gid, n=8):
    """연패가 시작되기 직전 n판의 모양. 갑자기 반복된 줄·퐁당·정/꺽을 본다."""
    before = [r for r in records_asc if r.get('gameID', 0) < start_gid and r.get('shape')]
    return [_round(r) for r in before[-n:]]


def key_stats(records_asc, keys, before):
    """incident 시작 전 기록에서 모양(key)별 다음이 이어짐/꺾임 횟수."""
    stats = {k: [0, 0] for k in keys}
    for r in records_asc:
        if r['gameID'] >= before:
            break
        k = (r.get('shape') or {}).get('key')
        d = direction(r.get('actual'), r.get('last_color'))
        if k in stats and d:
            stats[k][0 if d == 'same' else 1] += 1
    return stats


def _runs(values):
    out = []
    for v in values:
        if out and out[-1][0] == v:
            out[-1][1] += 1
        else:
            out.append([v, 1])
    return out


def flow_text(cards_asc, upto_gid, n=80):
    """incident 끝 회차까지 최근 n장: 색 구간 길이 흐름, 정/꺽 그래프 열 (둘 다 왼쪽 = 최신)."""
    cards = [c for c in cards_asc if c['gameID'] <= upto_gid][-n:]
    colors = [c['color'] for c in cards if c.get('color') in ('RED', 'BLACK')]
    matches = [c['match'] for c in cards if c.get('match') in (True, False)]
    color_runs = ' '.join(str(k) for _, k in reversed(_runs(colors)))
    match_cols = ' '.join(f"{'정' if m else '꺽'}{k}" for m, k in reversed(_runs(matches)))
    return color_runs, match_cols
