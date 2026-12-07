"""그림 반복: 레드·블랙이 만든 모양(색 구분 없이 줄 길이 순서)이 최근에 되풀이됐는지 보고 다음 카드를 판단.
그림 = 직전에 끝난 구간 k개의 길이(cap 이상은 'cap+'로 묶어 비슷한 모양을 같게 봄) + 지금 진행 중인 구간.
예: (옛날 → 최근) 블블 레 블블 레 → [2,1,2,1], 블블 레레레 블블 → [2,3,2] (색이 반대여도 같은 그림).
과거에 같은 그림 뒤 구간이 지금 길이 L 을 넘었으면 '이어짐', 딱 L 에서 끝났으면 '꺾임'으로 센다.
긴 그림부터 찾아서, 표본이 충분한 가장 긴 그림 하나로만 판단한다 (한쪽으로 충분히 쏠렸을 때만 픽)."""
from collections import Counter

from services.analysis.segments import runs


def _text(lens, cap):
    return '-'.join(f'{cap}+' if x >= cap else str(x) for x in lens)


def _draw(rs):
    """구간 목록 → [{value, length}] (옛날 → 최근)."""
    return [{'value': r['value'], 'length': r['length']} for r in rs]


def find(flow, k_max, k_min, cap, min_n):
    """가장 긴, 표본 min_n 이상인 그림 → {k, key, text, cur, longer, stop, hits} 또는 None.
    hits = 같은 그림이 나왔던 곳 [(그림 시작 구간 번호, 다음 구간 번호)] (오름차순)."""
    rs = runs(flow)
    if len(rs) < k_min + 2:
        return None
    done, cur = rs[:-1], rs[-1]
    L = cur['length']
    lens = [min(r['length'], cap) for r in done]
    for k in range(min(k_max, len(lens) - 1), k_min - 1, -1):
        key = lens[-k:]
        hits = [(j - k, j) for j in range(k, len(lens)) if lens[j - k:j] == key and done[j]['length'] >= L]
        if len(hits) >= min_n:
            longer = sum(1 for _, j in hits if done[j]['length'] > L)
            return {'k': k, 'key': key, 'text': _text(key, cap), 'cur': cur, 'longer': longer,
                    'stop': len(hits) - longer, 'hits': hits, '_done': done}
    return None


def predict(flow, k_max, k_min, cap, min_n, min_rate):
    """→ {pick: 'same'|'flip'|None, why, match}."""
    m = find(flow, k_max, k_min, cap, min_n)
    if not m:
        return {'pick': None, 'why': '최근에 되풀이된 같은 그림 없음', 'match': None}
    n = m['longer'] + m['stop']
    L = m['cur']['length']
    head = f"그림 [{m['text']}] 뒤 지금 {L}개째: 이어짐 {m['longer']} vs 꺾임 {m['stop']}"
    if max(m['longer'], m['stop']) / n < min_rate:
        return {'pick': None, 'why': f'{head} → 쏠림 부족 보류', 'match': m}
    return {'pick': 'same' if m['longer'] > m['stop'] else 'flip', 'why': head, 'match': m}


def library(flow, k, cap, top):
    """최근 자주 나온 그림 (끝난 구간 k개 단위) → [{text, count, last, draw}] (draw = 가장 최근 것의 실제 색)."""
    rs = runs(flow)[:-1]
    lens = [min(r['length'], cap) for r in rs]
    cnt, last = Counter(), {}
    for j in range(k, len(lens) + 1):
        key = tuple(lens[j - k:j])
        cnt[key] += 1
        last[key] = j
    return [{'text': _text(key, cap), 'count': n, 'last': rs[last[key] - 1]['end'],
             'draw': _draw(rs[last[key] - k:last[key]])}
            for key, n in cnt.most_common(top) if n >= 2]


def detail(flow, k_max, k_min, cap, min_n, min_rate, examples):
    """화면용: 판단 + 지금 그림 + 같은 그림 예시(최신 먼저, 다음 구간 길이 포함)."""
    p = predict(flow, k_max, k_min, cap, min_n, min_rate)
    rs = runs(flow)
    m = p['match']
    out = {'pick': p['pick'], 'why': p['why'], 'current': rs[-1] if rs else None, 'match': None,
           'now': _draw(rs[-(k_max + 1):])}
    if m:
        done = m['_done']
        out['now'] = _draw(rs[-(m['k'] + 1):])
        out['match'] = {
            'k': m['k'], 'text': m['text'], 'longer': m['longer'], 'stop': m['stop'],
            'examples': [{'start': done[i]['start'], 'end': done[j]['end'], 'draw': _draw(done[i:j]),
                          'next': done[j]['length']} for i, j in reversed(m['hits'][-examples:])],
        }
    return out
