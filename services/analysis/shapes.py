"""줄 높이 모양 분석.
모양 = 퐁당(1개짜리) 사이에 이어진 줄(2개 이상) 높이들. 1개짜리가 나오면 모양이 끝나고 새로 시작한다.
예: (오래된 → 최신) 레2 블2 레3 블2 → 모양 [2,2,3,2].
지금 만들고 있는 모양(완료된 줄 높이 + 진행 중 줄 길이 L)과 같은 과거 모양들에서
다음 줄이 몇 개였는지(X)를 모아, X > L 이면 같은 값 이어짐 / X == L 이면 여기서 꺾임으로 센다.
모양이 끝난 경우(다음이 1개짜리 = 퐁당 리셋)는 X = 1."""
from collections import Counter

from config import SHAPE_EXAMPLES, SHAPE_LIBRARY_TOP
from services.analysis.segments import runs


def _x_key(x):
    return '퐁당' if x == 1 else ('4+' if x >= 4 else str(x))


def split_shapes(flow):
    """→ (끝난 모양 목록, 지금 모양의 완료된 줄 높이, 진행 중 구간, 진행 중 모양의 시작 회차)."""
    rs = runs(flow)
    if not rs:
        return [], [], None, None
    done, cur = rs[:-1], rs[-1]
    closed, heights, start, first = [], [], None, True
    skip_first = bool(done) and done[0]['length'] >= 2    # 분석 범위 시작에서 잘린 모양은 뺀다
    for r in done:
        if r['length'] >= 2:
            if not heights:
                start = r['start']
            heights.append(r['length'])
            continue
        if heights:
            if not (first and skip_first):
                closed.append({'heights': heights, 'start': start, 'end': r['start'] - 1})
            first = False
        heights = []
    return closed, heights, cur, start


def _examples(closed, key, aligned):
    """key 다음 줄 높이 X 목록 [(X, 모양)]. aligned=True 면 모양 처음부터 같은 것만, False 면 모양 안 어디든 key 로 끝나는 곳."""
    m = len(key)
    out = []
    for c in closed:
        h = c['heights']
        positions = [m] if aligned else range(m, len(h) + 1)
        for j in positions:
            if j <= len(h) and h[j - m:j] == key:
                out.append((h[j] if j < len(h) else 1, c))
    return out


def _decide(examples, length, min_samples):
    valid = [(x, c) for x, c in examples if x >= length]
    longer = sum(1 for x, _ in valid if x > length)
    stop = sum(1 for x, _ in valid if x == length)
    if longer + stop < min_samples:
        return None
    return {'valid': valid, 'longer': longer, 'stop': stop}


def shape_predict(flow, min_samples):
    closed, heights, cur, start = split_shapes(flow)
    if cur is None:
        return None
    L = cur['length']
    in_shape = bool(heights) or L >= 2
    base = {
        'current': {'value': cur['value'], 'length': L, 'heights': heights, 'in_shape': in_shape,
                    'start': start if heights else (cur['start'] if L >= 2 else None)},
        'closed_count': len(closed),
        'library': [{'heights': list(k), 'count': n}
                    for k, n in Counter(tuple(c['heights']) for c in closed).most_common(SHAPE_LIBRARY_TOP)],
    }
    if not in_shape:
        return {**base, 'pick': None, 'why': '퐁당 중 (모양 밖)', 'match': None}

    found, mode, key = None, None, heights
    found = _decide(_examples(closed, heights, True), L, min_samples)
    if found:
        mode = 'prefix'
    else:
        for m in range(len(heights), 0, -1):
            key = heights[-m:]
            found = _decide(_examples(closed, key, False), L, min_samples)
            if found:
                mode = 'suffix'
                break
    if not found:
        return {**base, 'pick': None, 'why': '같은 모양 표본 부족', 'match': None}

    longer, stop = found['longer'], found['stop']
    pick = None if longer == stop else ('same' if longer > stop else 'flip')
    dist = Counter(_x_key(x) for x, _ in found['valid'])
    finals = Counter(tuple(c['heights']) for x, c in found['valid'] if mode == 'prefix')
    shape_text = '[' + ','.join(map(str, key)) + ']' if key else '[]'
    why = (f"{'처음부터 같은 모양' if mode == 'prefix' else '최근 줄 높이가 같은 곳'} {shape_text} → "
           f"지금 {L}개: 더 길어짐 {longer} vs 여기서 꺾임 {stop}")
    recent = [{'heights': c['heights'], 'start': c['start'], 'end': c['end'], 'next': x}
              for x, c in reversed(found['valid'][-SHAPE_EXAMPLES:])]
    return {
        **base,
        'pick': pick,
        'why': why if pick else why + ' → 반반 보류',
        'match': {
            'mode': mode, 'key': key, 'samples': len(found['valid']), 'longer': longer, 'stop': stop,
            'next_dist': [{'key': k, 'count': n} for k, n in sorted(dist.items(), key=lambda kv: kv[0])],
            'final_shapes': [{'heights': list(k), 'count': n} for k, n in finals.most_common(5)],
            'examples': recent,
        },
    }
